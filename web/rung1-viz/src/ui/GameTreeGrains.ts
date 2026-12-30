import { DEALS, DECISION_NODES, EDGES, NODE_H, TERMINAL_NODES, actor, type Act, type BetProbability, type Decision } from '../kuhn'

/**
 * The branches of the drawn Kuhn tree as strands of grains: where each branch runs, how many
 * grains it carries, and where each grain is at a moment. No canvas and no React here, so the
 * arithmetic can be tested. Nothing is solved: the only numbers are the exported strategy's
 * P(bet) at each information set, multiplied along one line of play.
 */

/** Grains on a branch that every hand takes; a branch a tenth of hands take carries a tenth of these. */
export const GRAINS_PER_HAND = 300
/** px a second along a branch for the slowest and the fastest grain, at the tree's design size. */
export const SLOW = 18
export const FAST = 26
/** The share of a branch over which a grain fades in as it leaves a node and out as it arrives. */
export const FADE = 0.08
/** Samples kept along a branch; between two a grain is placed by a straight blend. */
const SAMPLES = 64

/**
 * In: a decision (`''`, `'p'`, `'b'`, `'pb'`), an action there, and the strategy as P(bet) by card
 * and history. Out: the share of all hands, 0 to 1, that reach the decision and take the action.
 * It is the export's edge frequency (`actionFrequency`) times how often the node is reached, so the
 * two branches out of the root sum to one and a branch out of a rarely reached node is thin. This
 * sets how many grains a branch carries; a flat share per node would draw every fork as full as the root.
 */
export function edgeShare(history: Decision, act: Act, bet: BetProbability): number {
  let share = 0
  for (const cards of DEALS) {
    let weight = 1
    const line = history + act
    for (let i = 0; i < line.length; i++) {
      const prefix = line.slice(0, i)
      const p = bet(cards[actor(prefix)], prefix)
      weight *= line[i] === 'b' ? p : 1 - p
    }
    share += weight / DEALS.length
  }
  return share
}

/** One branch on the page: its cubic's four points, flat, in the tree's 1040 × 500 box. */
export interface Branch {
  from: Decision
  act: Act
  to: string
  curve: [number, number, number, number, number, number, number, number]
}

/**
 * Out: the eight branches of the drawn tree, in `EDGES` order.
 * A branch leaves the middle of a box's right side and arrives level at the next box or leaf. The
 * last decision sits at the top right with no room beside it, so its two branches leave its
 * underside and turn right into their leaves.
 */
export function branches(): Branch[] {
  return EDGES.map((edge) => {
    const from = DECISION_NODES.find((n) => n.key === edge.from)!
    const node = DECISION_NODES.find((n) => n.key === edge.to)
    const leaf = TERMINAL_NODES.find((n) => n.key === edge.to)
    const x1 = node ? node.cx - node.w / 2 : leaf!.x
    const y1 = node ? node.cy : leaf!.y
    if (edge.from === 'pb') {
      const x0 = from.cx - from.w / 2 + 158, y0 = from.cy + NODE_H / 2
      return { ...edge, curve: [x0, y0, x0, y1, x0 + 30, y1, x1, y1] }
    }
    const x0 = from.cx + from.w / 2, y0 = from.cy, mid = (x0 + x1) / 2
    return { ...edge, curve: [x0, y0, mid, y0, mid, y1, x1, y1] }
  })
}

/** In: a branch. Out: its curve as the `d` of an SVG path. */
export function pathOf({ curve: c }: Branch): string {
  return `M${c[0]} ${c[1]}C${c[2]} ${c[3]} ${c[4]} ${c[5]} ${c[6]} ${c[7]}`
}

/** A branch measured by distance: its length in px and evenly spaced points along it. */
export interface Measured {
  length: number
  xs: Float32Array
  ys: Float32Array
}

/**
 * In: a branch. Out: the branch resampled at equal distances.
 * A grain moves a fixed number of pixels a frame; placed by the cubic's own parameter it would
 * rush the straight middle and crawl the bends at either end.
 */
export function measure({ curve: c }: Branch): Measured {
  const fine = 240, px = new Float32Array(fine + 1), py = new Float32Array(fine + 1), run = new Float32Array(fine + 1)
  for (let i = 0; i <= fine; i++) {
    const t = i / fine, m = 1 - t
    px[i] = m * m * m * c[0] + 3 * m * m * t * c[2] + 3 * m * t * t * c[4] + t * t * t * c[6]
    py[i] = m * m * m * c[1] + 3 * m * m * t * c[3] + 3 * m * t * t * c[5] + t * t * t * c[7]
    if (i > 0) run[i] = run[i - 1] + Math.hypot(px[i] - px[i - 1], py[i] - py[i - 1])
  }
  const length = run[fine], xs = new Float32Array(SAMPLES + 1), ys = new Float32Array(SAMPLES + 1)
  for (let k = 0, i = 1; k <= SAMPLES; k++) {
    const s = (k / SAMPLES) * length
    while (i < fine && run[i] < s) i++
    const f = Math.min(1, Math.max(0, (s - run[i - 1]) / (run[i] - run[i - 1] || 1)))
    xs[k] = px[i - 1] + (px[i] - px[i - 1]) * f
    ys[k] = py[i - 1] + (py[i] - py[i - 1]) * f
  }
  return { length, xs, ys }
}

/**
 * In: a measured branch, a place along it 0 to 1, a distance across it in px, and a 2-slot array.
 * Out: nothing; `out` holds the point, set off sideways from the branch by that distance.
 */
export function pointOn(m: Measured, f: number, across: number, out: Float32Array): void {
  const k = Math.min(1, Math.max(0, f)) * SAMPLES, i = Math.min(SAMPLES - 1, Math.floor(k)), g = k - i
  const dx = m.xs[i + 1] - m.xs[i], dy = m.ys[i + 1] - m.ys[i], d = Math.hypot(dx, dy) || 1
  out[0] = m.xs[i] + dx * g - (dy / d) * across
  out[1] = m.ys[i] + dy * g + (dx / d) * across
}

const frac = (x: number) => x - Math.floor(x)

/**
 * In: a whole number. Out: a function giving the same stream of numbers in [0, 1) for it every
 * time (mulberry32), so the tree is the same on every load with no pattern between grains.
 */
function scatter(seed: number): () => number {
  let s = Math.imul(seed, 0x9e3779b1) >>> 0
  return () => {
    s = (s + 0x6d2b79f5) >>> 0
    let t = s
    t = Math.imul(t ^ (t >>> 15), t | 1)
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61)
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

/**
 * In: a grain's index on its branch and the branch's index. Out: what never changes about it:
 * `rest` (0 to 1, where it stands when the tree is paused), `across` (px from the branch, a soft
 * bell 3.6 px wide), `r` (radius, 0.55 to 1.22 px), `ink` (its own opacity) and `pace` (0 to 1,
 * between the slowest and the fastest speed).
 * `rest` fills a branch evenly for any count, so showing the first `n` grains of a branch always
 * shows `n` grains spread along all of it; the rest is scattered, or grains would line up in rows.
 */
export function grain(i: number, branch: number): { rest: number; across: number; r: number; ink: number; pace: number } {
  const k = i + 1 + branch * 977, next = scatter(k)
  return {
    rest: frac(k * 0.6180339887),
    across: ((next() + next() + next() - 1.5) / 0.5) * 3.6,
    r: 0.55 + 0.67 * next(),
    ink: 0.45 + 0.55 * next(),
    pace: next(),
  }
}

/**
 * In: where a grain rests (0 to 1), its pace (0 to 1), the branch's length in px, the seconds the
 * tree has played, and the scale of the drawing. Out: where the grain is along the branch, 0 to 1.
 * Each grain keeps one even speed and starts again at the node when it arrives, so with the clock
 * stopped it stands exactly where the paused tree shows it.
 */
export function drift(rest: number, pace: number, length: number, seconds: number, scale = 1): number {
  return frac(rest + ((SLOW + (FAST - SLOW) * pace) * scale * seconds) / length)
}

/** In: a place along a branch, 0 to 1. Out: 0 to 1, how visible a grain is there: it fades in over the first 8% and out over the last. */
export function fade(f: number): number {
  const up = Math.min(1, f / FADE), down = Math.min(1, (1 - f) / FADE)
  return up * up * (3 - 2 * up) * (down * down * (3 - 2 * down))
}
