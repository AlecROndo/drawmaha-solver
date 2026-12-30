/**
 * Micro-motion, the parts CSS cannot do alone. Classes and timings live in micro.css and
 * tokens.css; import this from any page. No dependency.
 */

const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches

/**
 * In: a control. Out: a function that removes the listeners.
 * Shows the pressed state on pointer-down instead of on release, so an action block or a cell
 * answers within a frame even when the click's own work takes longer.
 */
export function press(el: HTMLElement): () => void {
  const down = () => el.setAttribute('data-pressed', '')
  const up = () => el.removeAttribute('data-pressed')
  el.addEventListener('pointerdown', down)
  for (const type of ['pointerup', 'pointerleave', 'pointercancel', 'blur']) el.addEventListener(type, up)
  return () => { el.removeEventListener('pointerdown', down); for (const type of ['pointerup', 'pointerleave', 'pointercancel', 'blur']) el.removeEventListener(type, up) }
}

/**
 * Call once per page, before anything can leave it. Where the browser animates page-to-page itself (micro.css),
 * this does nothing; elsewhere it fades the page out for 140 ms before following a link to another page of the site.
 */
export function pageLinks(): void {
  if ('CSSViewTransitionRule' in window || reduced()) return
  addEventListener('click', (e) => {
    const a = (e.target as HTMLElement).closest?.('a[href]') as HTMLAnchorElement | null
    if (!a || e.defaultPrevented || e.metaKey || e.ctrlKey || e.shiftKey || a.target || a.origin !== location.origin || a.pathname === location.pathname) return
    e.preventDefault()
    document.body.classList.add('m-leaving')
    setTimeout(() => { location.href = a.href }, 140)
  })
  addEventListener('pageshow', () => document.body.classList.remove('m-leaving'))
}

const swaps: { el: HTMLElement; text: string }[] = []

/**
 * In: an element showing a number, and the new text. Out: nothing. For the solver, where a number must
 * never pass through a value that is not true: the old text fades out in 50 ms, every number changed in
 * the same tick swaps in one go (so totals always add up), and the new text fades in over 70 ms.
 * Reduced motion: a plain swap.
 */
export function swapNumber(el: HTMLElement, text: string): void {
  if (el.textContent === text && !swaps.some((s) => s.el === el)) return
  if (reduced() || !el.animate) { el.textContent = text; return }
  if (swaps.length === 0) {
    setTimeout(() => {
      for (const s of swaps.splice(0)) {
        s.el.textContent = s.text
        s.el.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 70, easing: 'ease-out' })
      }
    }, 50)
  }
  const waiting = swaps.find((s) => s.el === el)
  if (waiting) { waiting.text = text; return }
  swaps.push({ el, text })
  el.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 50, easing: 'ease-in', fill: 'forwards' }).finished.then((a) => a.cancel(), () => {})
}

/**
 * In: a `.m-bar` holding one `.m-seg` per action (in the page's fixed order) and one `.m-gap` per
 * boundary; the mix (shares summing to 1); the fill (0 to 1, how tall the coloured area is); a delay in ms.
 * Out: nothing. Slides each segment to its new share with transforms only. Use the delay for the
 * strategy switch (row × 18 ms), so the change sweeps down the grid, and 0 everywhere else.
 */
export function paintCell(bar: HTMLElement, cell: { mix: readonly number[]; fill: number }, delayMs = 0): void {
  const segs = bar.querySelectorAll<HTMLElement>('.m-seg'), gaps = bar.querySelectorAll<HTMLElement>('.m-gap')
  bar.style.setProperty('--fill', cell.fill.toFixed(4))
  let at = 0
  segs.forEach((seg, k) => {
    const w = cell.mix[k] ?? 0
    seg.style.setProperty('--at', at.toFixed(4))
    seg.style.setProperty('--w', w.toFixed(4))
    seg.style.setProperty('--delay', `${delayMs}ms`)
    at += w
    const gap = gaps[k]
    if (gap) {
      gap.style.setProperty('--at', at.toFixed(4))
      gap.style.setProperty('--delay', `${delayMs}ms`)
      // a boundary shows only when there is colour on both sides of it
      gap.style.setProperty('--show', w > 0.004 && at < 0.996 ? '1' : '0')
    }
  })
}

/**
 * In: a cell element and how far its leading action's share moved (0 to 1) when the strategy changed.
 * Out: nothing. Rings the cell in the accent once if it moved by 10 points or more: after switching
 * from the table to the network, the ringed cells are where the network is wrong.
 */
export function markChanged(cell: HTMLElement, moved: number): void {
  cell.classList.remove('m-changed')
  if (Math.abs(moved) < 0.1) return
  void cell.offsetWidth // restart the animation if it was already running
  cell.classList.add('m-changed')
  cell.addEventListener('animationend', () => cell.classList.remove('m-changed'), { once: true })
}

/**
 * In: an element and a function that changes its contents. Out: a promise that settles when the new
 * contents are fully shown. Fades out for 90 ms, swaps, fades in for 140 ms: for the detail panel
 * and the experiment view, so text never jumps while the eye is on it.
 */
export async function crossfade(el: HTMLElement, swap: () => void): Promise<void> {
  if (reduced() || !el.animate) { swap(); return }
  await el.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 90, easing: 'ease-out', fill: 'forwards' }).finished
  swap()
  await el.animate([{ opacity: 0, transform: 'translateY(4px)' }, { opacity: 1, transform: 'none' }], { duration: 140, easing: 'cubic-bezier(0.23, 1, 0.32, 1)', fill: 'forwards' }).finished
}

/**
 * In: an SVG path (a chart line) and an optional delay in ms. Out: nothing.
 * Draws the line from its first point to its last in 700 ms, once: the research charts' only entrance.
 * Dashed lines keep their dashes; they fade in instead.
 */
export function drawLine(path: SVGPathElement | SVGPolylineElement, delayMs = 0): void {
  if (reduced() || !path.animate) return
  if (getComputedStyle(path).strokeDasharray !== 'none') {
    path.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 400, delay: delayMs, easing: 'ease-out', fill: 'backwards' })
    return
  }
  const length = path.getTotalLength()
  path.animate([{ strokeDasharray: `${length}`, strokeDashoffset: `${length}` }, { strokeDasharray: `${length}`, strokeDashoffset: '0' }], { duration: 700, delay: delayMs, easing: 'cubic-bezier(0.23, 1, 0.32, 1)', fill: 'backwards' })
}

/**
 * In: a path tile that was just added to the solver's path, and an optional delay in ms. Out: nothing.
 * It slides in 12 px from the left and fades up in 220 ms, so the path visibly grows by one step.
 * Reduced motion: a 120 ms fade with no movement. Ends at the element's own state.
 */
export function arriveTile(el: HTMLElement, delayMs = 0): void {
  if (!el.animate) return
  if (reduced()) { el.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 120, delay: delayMs, easing: 'ease-out', fill: 'backwards' }); return }
  el.animate([{ opacity: 0, transform: 'translateX(-12px)' }, { opacity: 1, transform: 'none' }], { duration: 220, delay: delayMs, easing: 'cubic-bezier(0.23, 1, 0.32, 1)', fill: 'backwards' })
}

/**
 * In: a board card that was just dealt, and an optional delay in ms. Out: nothing.
 * The card drops 14 px onto the table from a 4 degree tilt and settles in 320 ms: a deal, not a pop.
 * Reduced motion: a 120 ms fade with no movement. Ends at the element's own state.
 */
export function dealCard(el: HTMLElement, delayMs = 0): void {
  if (!el.animate) return
  if (reduced()) { el.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 120, delay: delayMs, easing: 'ease-out', fill: 'backwards' }); return }
  el.animate([{ opacity: 0, transform: 'translateY(-14px) rotate(-4deg)' }, { opacity: 1, offset: 0.4 }, { opacity: 1, transform: 'none' }], { duration: 320, delay: delayMs, easing: 'cubic-bezier(0.32, 0.72, 0, 1)', fill: 'backwards' })
}

/**
 * In: a bar (any element whose width is its value) and an optional delay in ms. Out: nothing.
 * Grows it from its left edge to its own width in 700 ms, once: the research bars' only entrance.
 * It ends at the element's own state, so nothing is left behind; under reduced motion it does nothing.
 */
export function growBar(el: HTMLElement, delayMs = 0): void {
  if (reduced() || !el.animate) return
  el.animate([{ transform: 'scaleX(0)', transformOrigin: 'left center' }, { transform: 'scaleX(1)', transformOrigin: 'left center' }], { duration: 700, delay: delayMs, easing: 'cubic-bezier(0.23, 1, 0.32, 1)', fill: 'backwards' })
}
