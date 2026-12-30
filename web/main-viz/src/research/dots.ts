/**
 * The home figure's dots at work on the research page. When an experiment's chart arrives, one dot per
 * recorded value travels to that value's mark and stops exactly on it: from the chart that was there before
 * (so the reader sees one result give way to the next), or from just above when nothing was there.
 * The dots are a fixed layer over the page that removes itself; a settled chart holds only its own marks.
 */
const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches

/** A place on screen (viewport pixels) and the colour of the mark that sits there. */
export interface Spot { x: number; y: number; color: string }

const MARKS = '.c-plot circle[data-y], .b-bar[data-y]'
/** ms a dot takes between two charts, and the longest wait before the last one leaves: slow enough to follow, and spread so they arrive as a stream and not as one clump */
const TRAVEL = 1050, SPREAD = 420

/** In: one data mark, a line chart's point or a bar. Out: where its value sits on screen: the point's centre, or the bar's end. */
function spotOf(mark: Element): Spot {
  const r = mark.getBoundingClientRect(), bar = mark.matches('.b-bar'), look = getComputedStyle(mark)
  return { x: bar ? r.right : r.left + r.width / 2, y: r.top + r.height / 2, color: bar ? look.backgroundColor : look.fill }
}

/** In: an element holding a chart. Out: the screen places of every recorded value in its first chart, in drawing order. */
export function spots(root: ParentNode | null): Spot[] {
  const chart = root?.querySelector('.chart')
  return chart ? [...chart.querySelectorAll(MARKS)].map(spotOf) : []
}

/**
 * In: a chart that has just been drawn, and the places dots should leave from (may be empty).
 * Out: nothing. One dot per mark travels to it along a curve in about a second and a half and is removed on arrival; a line
 * chart's own point shows only once its dot has landed. Under reduced motion nothing moves.
 */
export function gather(chart: HTMLElement, from: Spot[]): void {
  const marks = [...chart.querySelectorAll<HTMLElement | SVGElement>(MARKS)]
  if (reduced() || !marks.length || !chart.animate) return
  // one flight at a time: a chart chosen while dots are still in the air takes over from them
  document.querySelector('.dots')?.remove()
  const layer = document.createElement('div')
  layer.className = 'dots'
  layer.setAttribute('aria-hidden', 'true')
  const wait = SPREAD / marks.length
  let left = marks.length
  marks.forEach((mark, i) => {
    const to = spotOf(mark)
    const start = from.length ? from[Math.floor(i * from.length / marks.length)] : { x: to.x, y: to.y - 26, color: to.color }
    const dot = document.createElement('i')
    dot.style.background = to.color
    layer.append(dot)
    const point = mark instanceof SVGElement
    if (point) mark.style.opacity = '0'
    // a curve, not a line: the path bows to one side by a fifth of its length, a little more for each later dot
    const dx = to.x - start.x, dy = to.y - start.y, bow = from.length ? Math.min(150, Math.hypot(dx, dy) * (0.2 + 0.1 * i / marks.length)) : 0
    const far = Math.hypot(dx, dy) || 1, mx = (start.x + to.x) / 2 + dy / far * bow, my = (start.y + to.y) / 2 - Math.abs(dx) / far * bow
    const frames = Array.from({ length: 17 }, (_, k) => {
      const t = k / 16, u = 1 - t
      return { transform: `translate(${(u * u * start.x + 2 * u * t * mx + t * t * to.x).toFixed(1)}px, ${(u * u * start.y + 2 * u * t * my + t * t * to.y).toFixed(1)}px) scale(${(0.8 + Math.sin(Math.PI * t) * 0.2).toFixed(2)})`, opacity: from.length || k ? 1 : 0 }
    })
    dot.animate(frames, { duration: from.length ? TRAVEL : 360, delay: i * wait, easing: 'cubic-bezier(0.4, 0, 0.3, 1)', fill: 'both' }).finished.finally(() => {
      if (point) mark.style.opacity = ''
      if (--left === 0) layer.remove()
    })
  })
  document.body.append(layer)
}

/**
 * In: a line chart's plot that has just been drawn, and a delay in ms. Out: nothing.
 * The chart's own entrance, once: a dot drops onto every recorded value, left to right, all landed within
 * about 0.8 s, while the lines draw through them. The dots on values that carry no mark of their own then
 * fade; the mark at the end of each line stays. Under reduced motion nothing moves.
 */
export function settle(plot: Element, delayMs = 0): void {
  const points = [...plot.querySelectorAll<SVGCircleElement>('circle[data-y]')]
  if (reduced() || !points.length || !plot.animate) return
  const xs = points.map((p) => Number(p.getAttribute('cx'))), lo = Math.min(...xs), wide = Math.max(...xs) - lo || 1
  points.forEach((p, i) => {
    const wait = delayMs + (xs[i] - lo) / wide * 460
    const kept = Number(p.getAttribute('r')) >= 2.5
    const dot = kept ? p : p.cloneNode() as SVGCircleElement
    if (!kept) { dot.setAttribute('r', '2.2'); dot.removeAttribute('data-y'); dot.removeAttribute('data-x'); p.after(dot) }
    const drop = dot.animate([{ transform: 'translateY(-14px)', opacity: 0 }, { transform: 'none', opacity: 1 }], { duration: 300, delay: wait, easing: 'cubic-bezier(0.3, 0, 0.2, 1)', fill: 'backwards' })
    if (!kept) drop.finished.then(() => dot.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 260, delay: 120, fill: 'forwards' }).finished).finally(() => dot.remove())
  })
}

/**
 * In: a bar that is about to grow to its value, and a delay in ms. Out: nothing.
 * The bar chart's entrance: a dot leads the growing end of the bar to its recorded value in the same 700 ms,
 * then fades, leaving the bar. Under reduced motion nothing moves.
 */
export function ride(bar: HTMLElement, delayMs = 0): void {
  if (reduced() || !bar.animate || !bar.parentElement) return
  const dot = document.createElement('i')
  dot.className = 'b-dot'
  dot.style.background = getComputedStyle(bar).backgroundColor
  bar.after(dot)
  dot.animate([{ transform: 'translateX(0)', opacity: 0 }, { opacity: 1, offset: 0.12 }, { transform: `translateX(${bar.offsetWidth}px)`, opacity: 1 }], { duration: 700, delay: delayMs, easing: 'cubic-bezier(0.23, 1, 0.32, 1)', fill: 'both' })
    .finished.then(() => dot.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 240, fill: 'forwards' }).finished).finally(() => dot.remove())
}
