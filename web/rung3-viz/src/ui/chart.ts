/**
 * The arithmetic behind the write-up's one chart language (`Plot.tsx` draws
 * it): how wide a label is in the mono, which ticks fit, how long bars may be
 * and what an arrow key does. No component here, so fast refresh and the
 * tests can both read it.
 */

/** A glyph of the 12 px mono every chart label is set in. */
export const CHAR = 7.2

/** Room a label needs beside a mark: its longest line, and 14 px of air. */
export const labelPad = (labels: readonly string[]): number => Math.max(0, ...labels.map((l) => l.length)) * CHAR + 14

/** The four inks a chart may use, a guide that is no series, and a faint reference line. */
export type Ink = 'subject' | 'control' | 'control-solid' | 'second' | 'third' | 'faint'

export interface Tick {
  x: number
  text: string
}

/**
 * The ticks that can be printed on one line. In: ticks centred on their `x`,
 * left to right, and the axis' end label, right-aligned at `right`. Out: the
 * ticks that clear the end label and each other by 8 px.
 */
export function keepTicks(ticks: readonly Tick[], right: number, end: string): Tick[] {
  const limit = end ? right - end.length * CHAR - 8 : Infinity
  const kept: Tick[] = []
  let edge = -Infinity
  for (const tick of ticks) {
    const half = (tick.text.length * CHAR) / 2
    if (tick.x + half > limit || tick.x - half < edge + 8) continue
    kept.push(tick)
    edge = tick.x + half
  }
  return kept
}

/** The mark an arrow, Home or End key moves to from mark `at` of `n`; null for a key that is not ours. */
export function step(key: string, at: number, n: number): number | null {
  if (key === 'ArrowLeft') return Math.max(0, at - 1)
  if (key === 'ArrowRight') return Math.min(n - 1, at + 1)
  if (key === 'Home') return 0
  if (key === 'End') return n - 1
  return null
}

/** The stretch of the plot that answers for each mark: halfway to its neighbours, out to both edges. */
export const columnEdges = (xs: readonly number[], left: number, right: number): [number, number][] =>
  xs.map((x, i) => [i === 0 ? left : (xs[i - 1] + x) / 2, i === xs.length - 1 ? right : (x + xs[i + 1]) / 2])

/** The longest scale at which every bar still has its text written after it inside `room`; `f` is a bar's length, 0 to 1. */
export const barScale = (rows: readonly { f: number; text: string }[], room: number): number =>
  Math.max(0, Math.min(...rows.filter((r) => r.f > 0).map((r) => (room - labelPad([r.text])) / r.f)))
