/**
 * What the strategy does at a spot: the overall split, the bucket grid, and the hands inside a
 * bucket. A bucket is a hand type (row) crossed with how the hand fits the board (column).
 *
 * Every percentage is weighted by the hands that really get here: a hand counts by how often the
 * player's own earlier choices would bring it to this spot. A hand the player always folds
 * earlier counts for nothing. The other player's cards are not taken into account, which matches
 * the live site.
 */
import { card, deck, highFirst, type Card } from './cards'
import { pointSpot, spotOf, type Hand, type Option, type Seat, type Spot } from './hand'
import { ROWS, ROW_TITLE, columns } from './labels'
import { canonicalPicture, drawOrder, keyString } from '../../../solver-viz/src/mini/canonical'
import { NO_DISCARD, ZeroReachError, reachRange, type MiniRange } from '../../../solver-viz/src/mini/range'
import { innerCategory, innerScore, outerCategory, outerScore } from '../../../solver-viz/src/mini/ranking'
import { r1Col, r2Col } from '../../../solver-viz/src/mini/regions'
import type { StrategyId } from '../../../solver-viz/src/mini/strategies'
import type { Strategy } from './strategy'

export interface ActionShare extends Option {
  /** 0 to 1: how often the range that is here takes it */
  freq: number
}

export interface Cell {
  /** 0 to 5, weakest hand type first */
  row: number
  /** 0 to 4 with one board card, 0 to 6 with two; weakest first */
  col: number
  /** how many three-card hands belong here on this board; 0 means the bucket cannot happen */
  hands: number
  /** 0 to 1: this bucket's part of the range that gets here */
  weight: number
  /** one share per entry of `actions`, summing to 1; null when no hand here ever arrives */
  mix: number[] | null
}
export interface Axis { index: number; label: string; long: string; weight: number; mix: number[] | null }
export interface Grid { rowTitle: string; colTitle: string; rows: Axis[]; cols: Axis[]; /** row by row: cells[row * cols.length + col] */ cells: Cell[] }

export interface Analysis {
  strategyId: StrategyId
  spot: Spot
  actor: Seat
  /** false when this strategy never plays into the spot; every weight is then 0 */
  reached: boolean
  actions: ActionShare[]
  grid: Grid
  /** the raw per-hand arrays, for drawing thousands of marks; null when not reached */
  range: MiniRange | null
}

export interface HandRow {
  /** high card first */
  cards: Card[]
  /** "6c5c3d": pass to `lookup` or the URL */
  label: string
  row: number
  col: number
  weight: number
  /** its part of its bucket (or of the row asked for), 0 to 1 */
  share: number
  reached: boolean
  /** one share per entry of the analysis's `actions`; null when the hand never gets here */
  mix: number[] | null
  /**
   * what the file holds for a hand that never gets here, or null if it does. Mostly an untrained even
   * split: show it greyed as "not trained here" or not at all, never as advice
   */
  stored: number[] | null
  /** at a draw: how often it keeps all three, and how often each real card goes */
  throws: { standPat: number; cards: { card: Card; freq: number }[] } | null
  /** once the player has thrown a card: the same hand split by which card that was */
  byThrown: { card: Card; weight: number; mix: number[] | null }[] | null
  /** hands that differ from this one only by a suit swap; filled by `mergeSuits` */
  twins: Card[][]
}

const cache = new WeakMap<Strategy, Map<string, Promise<Analysis>>>()

/**
 * In: a loaded strategy and a hand. Out: the strategy's answer where the hand stands, or null when
 * nobody is deciding (a card is due, or the hand is over). Repeats are free, so call it for every
 * past step as well to show the percentages on a timeline.
 */
export async function analyse(strategy: Strategy, hand: Hand): Promise<Analysis | null> {
  if (pointSpot(hand) === null) return null
  if (!cache.has(strategy)) cache.set(strategy, new Map())
  const known = cache.get(strategy)!
  const key = `${hand.board1.label} ${hand.moves.slice(0, hand.cursor).join('')}`
  let answer = known.get(key)
  if (!answer) {
    answer = compute(strategy, hand)
    answer.catch(() => known.delete(key)) // a dropped connection must not stick
    known.set(key, answer)
  }
  return answer
}

/** In: a strategy and a hand at a decision. Out: the analysis, worked out from the strategy files. */
async function compute(strategy: Strategy, hand: Hand): Promise<Analysis> {
  const spot = spotOf(hand)
  const where = pointSpot(hand)!
  let range: MiniRange | null = null
  try {
    range = await reachRange(strategy.data, where, where.player, [])
  } catch (e) {
    if (!(e instanceof ZeroReachError)) throw e
  }
  const { title, cols } = columns(spot.board.length)
  const cells: Cell[] = ROWS.flatMap((_, row) => cols.map((_, col) => ({ row, col, hands: 0, weight: 0, mix: null })))
  const sums = cells.map(() => spot.options.map(() => 0))
  countHands(cells, cols.length, where.board)
  if (range) {
    for (let i = 0; i < range.n; i++) {
      const w = range.weight[i]
      if (w === 0) continue
      const at = range.row[i] * cols.length + range.col[i]
      cells[at].weight += w
      mixAt(range, i, spot.options).forEach((m, k) => { sums[at][k] += w * m })
    }
  }
  cells.forEach((c, i) => { if (c.weight > 0) c.mix = sums[i].map((s) => s / c.weight) })
  const total = (own: (c: Cell) => boolean): { weight: number; mix: number[] | null } => {
    const mine = cells.filter((c) => own(c) && c.mix !== null)
    const weight = mine.reduce((s, c) => s + c.weight, 0)
    return { weight, mix: weight > 0 ? spot.options.map((_, k) => mine.reduce((s, c) => s + c.weight * c.mix![k], 0) / weight) : null }
  }
  const all = total(() => true)
  return {
    strategyId: strategy.id, spot, actor: where.player, reached: range !== null,
    actions: spot.options.map((o, k) => ({ ...o, freq: all.mix?.[k] ?? 0 })),
    grid: {
      rowTitle: ROW_TITLE, colTitle: title,
      rows: ROWS.map((r, index) => ({ ...r, index, ...total((c) => c.row === index) })),
      cols: cols.map((r, index) => ({ ...r, index, ...total((c) => c.col === index) })),
      cells,
    },
    range,
  }
}

/**
 * In: empty cells and the board. Out: nothing; each cell's `hands` is filled by dealing every three
 * cards the board leaves. Done apart from the range so a spot nobody reaches still shows which
 * buckets are possible.
 */
function countHands(cells: Cell[], width: number, board: number[]): void {
  const live = deck().map((c) => c.id).filter((c) => !board.includes(c))
  for (let i = 0; i < live.length; i++) for (let j = i + 1; j < live.length; j++) for (let k = j + 1; k < live.length; k++) {
    const hole = [live[i], live[j], live[k]]
    const col = board.length === 1 ? r1Col(hole, board[0]) : r2Col(outerCategory(outerScore(hole, board)))
    cells[(innerCategory(innerScore(hole)) - 1) * width + col].hands++
  }
}

/** In: a range and a row of it. Out: one number naming its three held cards, whatever was thrown. */
const holeCode = (r: MiniRange, i: number): number => (r.cards[i * 4] * 15 + r.cards[i * 4 + 1]) * 15 + r.cards[i * 4 + 2]

/**
 * In: a range, a row of it and the options on offer. Out: that hand's shares in the options' order.
 * At a draw the three stored throws add up to "draw one", which is all the other player sees.
 */
function mixAt(r: MiniRange, i: number, options: readonly Option[]): number[] {
  const w = r.point.actions.length
  const share = (symbol: string): number => r.mix[i * w + r.point.actions.indexOf(symbol)]
  if (r.point.draw) return options.map((o) => (o.key === '0' ? share('n') : share('l') + share('m') + share('t')))
  return options.map((o) => share(o.key))
}

/**
 * In: an analysis and which rows of its range to keep. Out: one HandRow per three cards held, most
 * common first. Shared by the bucket list and the lookup so both always give the same numbers.
 */
export function handRows(a: Analysis, keep: (range: MiniRange, i: number) => boolean): HandRow[] {
  const r = a.range
  if (!r) return []
  const groups = new Map<number, number[]>()
  for (let i = 0; i < r.n; i++) {
    if (!keep(r, i)) continue
    const code = holeCode(r, i)
    const g = groups.get(code)
    if (g) g.push(i)
    else groups.set(code, [i])
  }
  const rows = [...groups.values()].map((ids): HandRow => {
    const first = ids[0]
    const hole = Array.from(r.cards.subarray(first * 4, first * 4 + 3))
    const weight = ids.reduce((s, i) => s + r.weight[i], 0)
    const bucket = a.grid.cells[r.row[first] * a.grid.cols.length + r.col[first]]
    const mixes = ids.map((i) => mixAt(r, i, a.actions))
    const mix = weight > 0 ? a.actions.map((_, k) => ids.reduce((s, i, j) => s + r.weight[i] * mixes[j][k], 0) / weight) : null
    const cards = highFirst(hole.map(card))
    const threw = r.cards[first * 4 + 3] !== NO_DISCARD
    return {
      cards, label: cards.map((c) => c.label).join(''), row: bucket.row, col: bucket.col,
      weight, share: bucket.weight > 0 ? weight / bucket.weight : 0, reached: weight > 0, mix,
      stored: mix ? null : a.actions.map((_, k) => mixes.reduce((s, m) => s + m[k], 0) / mixes.length),
      throws: r.point.draw && mix ? {
        standPat: r.mix[first * 4],
        cards: drawOrder({ hole, thrown: [], board: a.spot.board.map((c) => c.id) }).map((c, k) => ({ card: card(c), freq: r.mix[first * 4 + 1 + k] })),
      } : null,
      byThrown: threw ? ids.map((i, j) => ({ card: card(r.cards[i * 4 + 3]), weight: r.weight[i], mix: r.weight[i] > 0 ? mixes[j] : null })) : null,
      twins: [],
    }
  })
  return rows.sort((x, y) => y.weight - x.weight)
}

/**
 * In: an analysis and a bucket (a grid cell, or just `{ row }` for a whole row). Out: every hand in it
 * with its own mix, most betting first, hands that never get here last. `mergeSuits` folds hands
 * that differ only by a suit swap into one row and lists the others as `twins`; twins play
 * identically until their player draws and can differ after it, so the row is their average.
 * `sort: 'share'` puts the most common first. Shares are of the bucket asked for.
 */
export function handsIn(a: Analysis, bucket: { row: number; col?: number }, options: { mergeSuits?: boolean; sort?: 'push' | 'share' } = {}): HandRow[] {
  let rows = handRows(a, (r, i) => r.row[i] === bucket.row && (bucket.col === undefined || r.col[i] === bucket.col))
  if (options.mergeSuits) {
    const board = a.spot.board.map((c) => c.id)
    const merged = new Map<string, HandRow>()
    // Heaviest first, so the row that speaks for a set of twins is one that gets here if any does.
    for (const h of rows.sort((x, y) => y.weight - x.weight)) {
      const key = keyString(canonicalPicture({ hole: h.cards.map((c) => c.id), thrown: [], board }).key)
      const lead = merged.get(key)
      if (!lead) merged.set(key, h)
      else {
        const both = lead.weight + h.weight
        if (h.mix) lead.mix = lead.mix!.map((m, k) => (lead.weight * m + h.weight * h.mix![k]) / both)
        lead.weight = both
        lead.twins.push(h.cards)
      }
    }
    rows = [...merged.values()]
  }
  const total = rows.reduce((s, h) => s + h.weight, 0)
  for (const h of rows) h.share = total > 0 ? h.weight / total : 0
  const byShare = (x: HandRow, y: HandRow): number => y.weight - x.weight
  if (options.sort === 'share') return rows.sort(byShare)
  return rows.sort((x, y) => (y.mix?.[0] ?? -1) - (x.mix?.[0] ?? -1) || byShare(x, y))
}
