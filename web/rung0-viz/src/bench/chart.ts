/** The arithmetic of the benchmark pages' line charts: scales, paths, labels that keep off each other. */

export interface Axis {
  min: number
  max: number
  log?: boolean
}

/** A point; `null` where the sample has no place on the axis, and the line breaks. */
export type Point = readonly [x: number, y: number | null]

/** Maps an axis onto pixels `from`..`to`; a value past an end stops there. */
export function scaleOf({ min, max, log }: Axis, from: number, to: number): (v: number) => number {
  const f = log ? Math.log10 : (v: number) => v
  const lo = f(min)
  const span = f(max) - lo
  return (v) => from + ((f(Math.min(Math.max(v, min), max)) - lo) / span) * (to - from)
}

/** The value a share of the way along the axis: the inverse of `scaleOf`, for a pointer. */
export function valueAt({ min, max, log }: Axis, share: number): number {
  const s = Math.min(Math.max(share, 0), 1)
  return log ? min * (max / min) ** s : min + s * (max - min)
}

/** An SVG path through the points, lifted at every `null`. */
export function linePath(pts: readonly Point[], sx: (v: number) => number, sy: (v: number) => number): string {
  let pen = 'M'
  let d = ''
  for (const [x, y] of pts) {
    if (y === null) {
      pen = 'M'
      continue
    }
    d += `${pen}${+sx(x).toFixed(1)} ${+sy(y).toFixed(1)}`
    pen = 'L'
  }
  return d
}

/** Label heights at least `gap` apart, each as near its line as that allows, inside [lo, hi]. */
export function spread(ys: readonly number[], gap: number, lo: number, hi: number): number[] {
  const order = ys.map((y, i) => ({ y, i })).sort((a, b) => a.y - b.y)
  order.forEach((o, k) => (o.y = Math.max(o.y, k ? order[k - 1].y + gap : lo)))
  for (let k = order.length - 1; k >= 0; k--) {
    order[k].y = Math.min(order[k].y, k === order.length - 1 ? hi : order[k + 1].y - gap)
  }
  const out = new Array<number>(ys.length)
  for (const o of order) out[o.i] = o.y
  return out
}

/** The index of the sample nearest `x`; `xs` rises. On a log axis nearness is a ratio. */
export function nearest(xs: readonly number[], x: number, log = false): number {
  const f = log ? Math.log10 : (v: number) => v
  let best = 0
  for (let i = 1; i < xs.length; i++) if (Math.abs(f(xs[i]) - f(x)) < Math.abs(f(xs[best]) - f(x))) best = i
  return best
}

/** 10⁻ⁿ as an axis writes it: 1, 0.1, 0.01, 0.001, then 1e−4, 1e−5. */
export const decade = (n: number): string => (n <= 3 ? String(10 ** -n) : `1e−${n}`)

/** 100, 10k, 1M: a count as an axis writes it. */
export const short = (n: number): string => (n >= 1e6 ? `${n / 1e6}M` : n >= 1000 ? `${n / 1000}k` : String(n))
