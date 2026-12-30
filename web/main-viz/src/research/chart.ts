/**
 * One chart style for every figure on the research page, small in a tile and large in the sheet.
 * Lines are SVG, bars are HTML. Every point comes from core/research.ts and is also written on its
 * mark as data-x / data-y, so a test can compare what is drawn with the file.
 */
import { axisLabel, type Axis, type Figure, type Series } from '../core/research'
import { drawLine, growBar } from '../motion/micro'
import { ride, settle } from './dots'
import { h, s } from './dom'

/** A drawn figure. `marks` are the x values something was measured at; empty for bars. */
export interface Chart {
  el: HTMLElement
  marks: number[]
  /** show every series' value at one measured x, or (null) at the end of its line */
  setMark(x: number | null): void
  /** the values at the current mark in words, for a live region */
  say(): string
  /** play the entrance once, after an optional wait in ms: dots drop onto the recorded values and the lines draw
   * through them (pass `dots` false where the dots arrive some other way) */
  enter(delayMs?: number, dots?: boolean): void
  /** lay the plot out again now, for when its box has just changed width and a frame's wait would show */
  redraw(): void
}

const HANDS = 'hands per seat'

/**
 * In: a figure. Out: whether it is a line chart over hands per seat.
 * Those charts share one crosshair on the wall, because the same x means the same training budget.
 */
export const sharesHands = (f: Figure): boolean => f.kind === 'line' && f.x.label === HANDS

/**
 * In: a measured value. Out: it as the research text writes it: 0.0685, 0.624, 3.05, 31.3, 7,807.
 * Three figures or so, enough to match every number the experiments quote.
 */
export function valueText(v: number): string {
  const a = Math.abs(v)
  if (a >= 1000) return Math.round(v).toLocaleString('en-US')
  if (v === 0 || (Number.isInteger(v) && a >= 1)) return String(v)
  return v.toFixed(a < 0.1 ? 4 : a < 1 ? 3 : a < 10 ? 2 : 1).replace('-', '−')
}

/**
 * In: an x or tick value. Out: a short label: 100k, 20M, 17.5k, 0.05.
 * Used on axes and beside the crosshair, where there is room for four or five characters.
 */
export function shortText(v: number): string {
  if (v >= 1e6) return `${+(v / 1e6).toFixed(1)}M`
  if (v >= 1e3) return `${+(v / 1e3).toFixed(1)}k`
  return String(+v.toPrecision(3)).replace('-', '−')
}

/** In: an axis. Out: its title, with the better direction said once and the word "log" on a log axis. */
export const titleOf = (axis: Axis): string => axisLabel(axis) + (axis.scale === 'log' ? ' ·\u00a0log' : '')

/** The data's axis names cut to one line of a tile. The sheet always prints the full name; an unlisted name is printed whole. */
const TILE_NAMES: Record<string, string> = {
  'exploitability, chips per hand': 'exploitability, chips/hand',
  "current strategy's exploitability ÷ its μ = 0 control": 'exploitability ÷ μ = 0 control',
  "regret-target variance, % of the plain run's": 'target variance, % of plain',
  "variance left below the information set, % of the plain walk's": 'variance left, % of plain',
  'advantage-network parameters': 'network parameters',
  'what the extra play-outs are ranked by': 'play-outs ranked by',
  'stage of the hand whose regret is sampled': 'stage of the hand',
}

/**
 * In: an axis and whether the chart is a tile's. Out: its title as children for one paragraph.
 * A tile's y title is two set lines, the measure with its unit and then which way is better, so it never wraps by accident.
 */
function titleParts(axis: Axis, small: boolean): (Node | string)[] {
  if (!small) return [titleOf(axis)]
  const [name, better] = axisLabel(axis).split(/ \((?=(?:lower|higher) is better)/)
  const log = axis.scale === 'log' ? ' ·\u00a0log' : ''
  const words = TILE_NAMES[name] ?? name
  return better ? [h('span', {}, words), ' ', h('span', {}, better.replace(')', '') + log)] : [words + log]
}

/**
 * In: the figure and one of its series. Out: that series' role, which picks colour and dash.
 * The data's tone 2 is the thing tested and tone 1 what it is compared with; a figure with one series is all subject.
 */
function role(f: Figure, q: Series): string {
  if (f.series.length === 1 || q.tone === 2) return 'subject'
  return q.tone === 1 ? 'control' : q.tone === 3 ? 'second' : 'third'
}

/** In: a figure and a series. Out: a small sample of its line or bar, to stand beside its name. */
const sample = (f: Figure, q: Series): SVGSVGElement => {
  const r = role(f, q)
  return s('svg', { class: 'c-sample', width: 18, height: 8, viewBox: '0 0 18 8', 'aria-hidden': 'true' },
    f.kind === 'bars' ? s('rect', { class: `c-fill r-${r}`, x: 0, y: 1, width: 12, height: 6 }) : s('path', { class: `c-line r-${r}`, d: 'M0 4H18' }))
}

/** In: the ends of a log axis. Out: at most four round ticks inside them; decades first, then 1-2-5 steps. */
function logTicks(lo: number, hi: number): number[] {
  const make = (steps: number[]) => {
    const out: number[] = []
    for (let e = Math.floor(Math.log10(lo)); e <= Math.ceil(Math.log10(hi)); e++) for (const k of steps) {
      const v = +(k * 10 ** e).toPrecision(3)
      if (v >= lo && v <= hi) out.push(v)
    }
    return out
  }
  const decades = make([1])
  const ticks = decades.length > 1 ? decades : make([1, 2, 5])
  return ticks.length > 4 ? ticks.filter((_, k) => k % 2 === 0).slice(0, 4) : ticks
}

/**
 * In: the smallest and largest value. Out: round ticks that contain them, three or four of them.
 * Starts at zero unless the values sit close together, where zero would flatten every difference.
 */
function linearTicks(min: number, max: number): number[] {
  const from = min >= 0 && min < max * 0.4 ? 0 : min
  const unit = 10 ** Math.floor(Math.log10((max - from || 1) / 3))
  for (const k of [1, 2, 2.5, 5, 10, 20]) {
    const step = k * unit
    const a = Math.floor(from / step + 1e-9), b = Math.ceil(max / step - 1e-9)
    if (b - a <= 3) return Array.from({ length: b - a + 1 }, (_, i) => +((a + i) * step).toPrecision(6))
  }
  return [from, max]
}

/** In: a scale kind, the data's ends, the pixels they map to. Out: value → pixel, plus its ticks. */
function scaleOf(kind: Axis['scale'], min: number, max: number, a: number, b: number, pad: number) {
  if (kind === 'log') {
    const span = Math.log(max / min) * pad, lo = Math.log(min) - span, hi = Math.log(max) + span
    return { at: (v: number) => a + (Math.log(v) - lo) / (hi - lo) * (b - a), ticks: logTicks(Math.exp(lo), Math.exp(hi)) }
  }
  const ticks = linearTicks(min, max), lo = ticks[0], hi = ticks.at(-1)!
  return { at: (v: number) => a + (v - lo) / (hi - lo) * (b - a), ticks }
}

/**
 * In: label heights in pixels and where each wants its middle. Out: tops that do not overlap, inside 0 to `room`.
 * Keeps the labels in the order of the line ends they name.
 */
function spread(want: number[], tall: number[], room: number): number[] {
  const order = want.map((_, i) => i).sort((i, j) => want[i] - want[j])
  const top = want.map((y, i) => y - tall[i] / 2)
  let edge = 0
  for (const i of order) { top[i] = Math.max(top[i], edge); edge = top[i] + tall[i] + 4 }
  edge = room
  for (const i of [...order].reverse()) { top[i] = Math.min(top[i], edge - tall[i]); edge = top[i] - 4 }
  return top
}

/**
 * In: a line figure and the size to draw. Out: its Chart.
 * Redraws when its box changes width. Values shown are always measured ones: a series with no point at
 * the marked x prints a dash, nothing is interpolated.
 */
function lineChart(f: Figure, small: boolean): Chart {
  const marks = [...new Set(f.series.flatMap((q) => q.points.map((p) => Number(p[0]))))].sort((a, b) => a - b)
  const ys = f.series.flatMap((q) => [...q.points.map((p) => p[1]), ...q.band.flatMap((b) => [b[1], b[2]])])
  const plot = h('div', { class: 'c-plot' })
  const values = f.series.map(() => h('b', { class: 'c-val m-num' }))
  const names = f.series.map((q, i) => h('li', { class: 'c-name', 'data-series': q.name }, sample(f, q), h('span', {}, q.name), values[i]))
  const list = h('ul', { class: 'c-names' }, ...names)
  const at = h('span', { class: 'c-at' })
  const el = h('div', { class: `chart ${small ? 'is-small' : 'is-full'}` },
    h('p', { class: 'c-title' }, ...titleParts(f.y, small)), plot, h('p', { class: 'c-title c-x' }, at, ...titleParts(f.x, small)), list)

  let mark: number | null = null
  let cross: SVGGElement | null = null
  let place: ((x: number) => number) | null = null
  let height: ((y: number) => number) | null = null
  let box = { top: 0, bottom: 0 }
  let entered = false

  const valueAt = (q: Series): number | undefined => mark === null ? q.points.at(-1)![1] : q.points.find((p) => p[0] === mark)?.[1]

  /** Prints the values for the current mark and moves the crosshair there at once, with no easing. */
  const show = () => {
    f.series.forEach((q, i) => { const v = valueAt(q); values[i].textContent = v === undefined ? '–' : valueText(v) })
    at.textContent = mark === null ? '' : `at ${shortText(mark)} `
    if (!cross || !place || !height) return
    cross.replaceChildren()
    if (mark === null) return
    const x = place(mark)
    cross.append(s('line', { class: 'c-cross', x1: x, x2: x, y1: box.top, y2: box.bottom }))
    f.series.forEach((q) => { const v = valueAt(q); if (v !== undefined) cross!.append(s('circle', { class: `c-dot r-${role(f, q)}`, cx: x, cy: height!(v), r: 3.5 })) })
  }

  /** Lays the whole plot out for the box's present width. */
  const draw = () => {
    const width = plot.clientWidth
    if (!width) return
    const beside = !small && width >= 640
    const H = small ? (width > 300 ? 160 : 120) : width < 640 ? 240 : 320
    const L = small ? 34 : 48, R = beside ? 232 : 8, T = 8, B = H - 22
    const x = scaleOf(f.x.scale, marks[0], marks.at(-1)!, L, width - R, 0.03)
    const y = scaleOf(f.y.scale, Math.min(...ys), Math.max(...ys), B, T, 0.06)
    place = x.at; height = y.at; box = { top: T, bottom: B }
    el.classList.toggle('is-beside', beside)

    const yTicks = small ? [y.ticks[0], y.ticks.at(-1)!].filter((v, k, a) => a.indexOf(v) === k) : y.ticks
    const xTicks = small ? [marks[0], marks.at(-1)!] : x.ticks
    const right = width - R
    const svg = s('svg', { width, height: H, viewBox: `0 0 ${width} ${H}`, 'aria-hidden': 'true' },
      s('path', { class: 'c-axis', d: `M${L} ${T}V${B}H${right}` }),
      ...yTicks.map((v) => s('text', { class: 'c-tick', x: L - 7, y: y.at(v) + 4, 'text-anchor': 'end' }, shortText(v))),
      ...(small ? [] : [...yTicks.map((v) => s('path', { class: 'c-axis', d: `M${L - 4} ${y.at(v)}h4` })), ...xTicks.map((v) => s('path', { class: 'c-axis', d: `M${x.at(v)} ${B}v4` }))]),
      ...xTicks.map((v, k) => s('text', { class: 'c-tick', x: x.at(v), y: H - 4, 'text-anchor': small ? (k ? 'end' : 'start') : 'middle' }, shortText(v))),
      ...[[L, T], [right, T], [L, B], [right, B]].map(([cx, cy]) => s('path', { class: 'c-reg', d: `M${cx - 5} ${cy}h10M${cx} ${cy - 5}v10` })))

    const lines: SVGPathElement[] = []
    for (const q of f.series) if (q.band.length) {
      const up = q.band.map((b) => `${x.at(b[0])} ${y.at(b[2])}`), down = q.band.map((b) => `${x.at(b[0])} ${y.at(b[1])}`).reverse()
      svg.append(s('path', { class: `c-band r-${role(f, q)}`, d: `M${up.join('L')}L${down.join('L')}Z` }))
    }
    f.series.forEach((q) => {
      const r = role(f, q)
      const line = s('path', { class: `c-line r-${r}`, d: 'M' + q.points.map((p) => `${x.at(Number(p[0])).toFixed(2)} ${y.at(p[1]).toFixed(2)}`).join('L') })
      lines.push(line)
      svg.append(line, ...q.points.map((p, k) => s('circle', {
        class: `c-dot r-${r}`, cx: x.at(Number(p[0])).toFixed(2), cy: y.at(p[1]).toFixed(2), r: k === q.points.length - 1 ? 3 : small ? 0 : 1.75,
        'data-series': q.name, 'data-x': p[0], 'data-y': p[1],
      })))
    })
    cross = s('g', {})
    svg.append(cross)
    plot.replaceChildren(svg)

    names.forEach((n) => { n.style.top = '' })
    if (beside) {
      const tops = spread(f.series.map((q) => y.at(q.points.at(-1)![1])), names.map((n) => n.offsetHeight), H)
      names.forEach((n, i) => { n.style.top = `${plot.offsetTop + tops[i]}px` })
    }
    show()
    if (entered) return
    enterLines = (wait, dots) => { lines.forEach((line, i) => drawLine(line, wait + i * 80)); if (dots) settle(svg, wait) }
  }
  let enterLines = (_wait: number, _dots: boolean) => {}

  let drawn = 0
  // One frame later, because drawing changes the box's height, which the observer would report again.
  new ResizeObserver(() => { if (plot.clientWidth !== drawn) { drawn = plot.clientWidth; requestAnimationFrame(draw) } }).observe(plot)
  show()
  return {
    el, marks,
    setMark(x) {
      if (x !== null && (x < marks[0] || x > marks.at(-1)!)) x = null
      if (x !== mark) { mark = x; show() }
    },
    say: () => `${mark === null ? 'At the end' : `At ${shortText(mark)}`}: ${f.series.map((q) => `${q.name} ${valueAt(q) === undefined ? 'not measured' : valueText(valueAt(q)!)}`).join(', ')}.`,
    // `drawn` is set so that the observer's first report does not redraw the plot and cut the entrance short
    enter(delayMs = 0, dots = true) { if (!entered) { draw(); drawn = plot.clientWidth; enterLines(delayMs, dots); entered = true } },
    redraw() { drawn = plot.clientWidth; draw() },
  }
}

/**
 * In: a bar figure and the size to draw. Out: its Chart, with no marks.
 * Horizontal bars from zero (from 1 on a log ratio), grouped by category, each with its value in numerals.
 * Where the axis is a share of a plain run, a dashed rule stands at 100.
 */
function barChart(f: Figure, small: boolean): Chart {
  const all = f.series.flatMap((q) => q.points.map((p) => p[1]))
  const log = f.y.scale === 'log'
  const top = log ? 10 ** Math.ceil(Math.log10(Math.max(...all))) : linearTicks(0, Math.max(...all)).at(-1)!
  const share = (v: number) => Math.max(0, log ? Math.log(v) / Math.log(top) : v / top)
  const plain = f.y.label.includes('% of the plain')
  const cats = [...new Set(f.series.flatMap((q) => q.points.map((p) => String(p[0]))))]
  const bars: HTMLElement[] = []
  const groups = cats.map((cat) => h('div', { class: 'b-group' },
    h('p', { class: 'b-cat' }, cat),
    h('div', { class: 'b-rows' }, ...f.series.map((q) => {
      const p = q.points.find((o) => String(o[0]) === cat)
      if (!p) return h('div', { class: 'b-row' }, h('span', { class: 'b-none' }, 'not trained'))
      const bar = h('i', { class: `b-bar r-${role(f, q)}`, style: `width:${(share(p[1]) * 100).toFixed(3)}%`, 'data-series': q.name, 'data-x': cat, 'data-y': p[1] })
      bars.push(bar)
      return h('div', { class: 'b-row' },
        h('span', { class: 'b-track' }, bar, plain && h('u', { class: 'b-ref', style: `left:${share(100) * 100}%` })), h('b', { class: 'c-val' }, valueText(p[1])))
    }))))
  const key = f.series.length > 1 && h('ul', { class: 'c-names' }, ...f.series.map((q) => h('li', { class: 'c-name', 'data-series': q.name }, sample(f, q), h('span', {}, q.name))))
  const el = h('div', { class: `chart is-bars ${small ? 'is-small' : 'is-full'}` },
    h('p', { class: 'c-title' }, ...titleParts(f.y, small)), h('div', { class: 'b-plot' }, ...groups),
    h('p', { class: 'c-title c-x' }, ...titleParts(f.x, small), plain && (small ? ' · dashed: 100%' : ' · dashed rule: plain run, 100%')), key)
  let entered = false
  return {
    el, marks: [], setMark() {}, say: () => '', redraw() {},
    enter(delayMs = 0, dots = true) {
      if (!entered) bars.forEach((bar, i) => { growBar(bar, delayMs + i * 30); if (dots) ride(bar, delayMs + i * 30) })
      entered = true
    },
  }
}

/** In: a figure and whether it is for a tile. Out: the chart, not yet entered. */
export const createChart = (f: Figure, small: boolean): Chart => f.kind === 'bars' ? barChart(f, small) : lineChart(f, small)

/**
 * In: a chart, the element that hears the pointer, and what to do with the chosen x (null: pointer left).
 * Out: nothing. Mouse and touch both pick the nearest measured x to the pointer; vertical scrolling stays the page's.
 */
export function followPointer(chart: Chart, on: HTMLElement, choose: (x: number | null) => void): void {
  if (!chart.marks.length) return
  on.addEventListener('pointermove', (e) => {
    const dots = [...chart.el.querySelectorAll<SVGCircleElement>('.c-plot [data-x]')]
    const left = chart.el.querySelector('.c-plot')!.getBoundingClientRect().left
    let best: number | null = null, gap = Infinity
    for (const dot of dots) {
      const d = Math.abs(left + Number(dot.getAttribute('cx')) - e.clientX)
      if (d < gap) { gap = d; best = Number(dot.dataset.x) }
    }
    choose(best)
  })
  for (const type of ['pointerleave', 'pointercancel']) on.addEventListener(type, () => choose(null))
}

/**
 * In: a chart, the x now marked and which arrow was pressed. Out: the next measured x that way.
 * With nothing marked yet it starts at the last point, where the printed values already are.
 */
export function stepMark(chart: Chart, x: number | null, by: -1 | 1): number {
  const i = x === null ? chart.marks.length - 1 : chart.marks.indexOf(x) + by
  return chart.marks[Math.min(chart.marks.length - 1, Math.max(0, i))]
}
