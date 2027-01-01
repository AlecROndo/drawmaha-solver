/**
 * The words on the grid: one plain name per row and
 * column, in the solver's own order (weakest first), beside the longer reading for tooltips.
 */
import { MINI_INNER_ROWS, MINI_R1_COLS, MINI_R2_COLS } from '../../../solver-viz/src/mini/regions'

export interface Label { label: string; /** a full reading, for a tooltip */ long: string }

const HANDS = ['High card', 'Pair', 'Straight', 'Flush', 'Straight flush', 'Three of a kind']
const FIRST = ['No help', 'Straight draw', 'Flush draw', 'Pairs the board', 'Trips with the board']
const SECOND = ['High card', 'Pair', 'Straight', 'Two pair', 'Three of a kind', 'Flush', 'Straight flush']

/** In: plain names and the solver's regions in the same order. Out: each name with its long reading. */
const named = (names: string[], regions: readonly { long: string }[]): readonly Label[] => names.map((label, i) => ({ label, long: regions[i].long }))

export const ROW_TITLE = 'Your three cards'
export const ROWS = named(HANDS, MINI_INNER_ROWS)

/** In: how many board cards are out. Out: the column names and their title for that betting round. */
export const columns = (boardCards: number): { title: string; cols: readonly Label[] } =>
  boardCards === 1 ? { title: 'With the board card', cols: named(FIRST, MINI_R1_COLS) } : { title: 'Best two cards + the board', cols: named(SECOND, MINI_R2_COLS) }

/**
 * In: shares that sum to 1. Out: whole percentages that sum to 100, the leftover points going to
 * the largest remainders. Plain rounding can print 33+33+33, which readers notice.
 */
export function percents(shares: readonly number[]): number[] {
  const exact = shares.map((s) => s * 100)
  const out = exact.map(Math.floor)
  const order = exact.map((v, i) => [v - out[i], i]).sort((a, b) => b[0] - a[0])
  const short = Math.round(exact.reduce((a, b) => a + b, 0)) - out.reduce((a, b) => a + b, 0)
  for (let k = 0; k < short; k++) out[order[k][1]]++
  return out
}
