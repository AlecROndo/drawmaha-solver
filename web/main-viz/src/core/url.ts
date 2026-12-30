/**
 * The solver page's state as a short piece of text for the URL hash, so a link, a reload and the
 * browser's Back button all return to the same spot. Only choices are stored, never results.
 */
import { play, startHand, type Hand } from './hand'
import { parseHand } from './lookup'
import { DEFAULT_STRATEGY, isStrategyId, type StrategyId } from '../../../solver-viz/src/mini/strategies'

export interface Bucket { row: number; /** absent when a whole row is open */ col?: number }

export interface PageState {
  strategyId: StrategyId
  hand: Hand
  bucket: Bucket | null
  /** the hand being looked up, as typed; '' when none */
  find: string
}

/** The first screen: tabular strategy, 6♥ on the board (the clearest opening grid), nothing selected. */
export const START: PageState = { strategyId: DEFAULT_STRATEGY, hand: startHand('6h'), bucket: null, find: '' }

/**
 * In: the page state. Out: "v=1&s=tabular&b=6h&m=cp&at=2&cell=3.2&hand=6c5c3d", without a "#".
 * A half-typed hand is left out. Replace the hash while something is dragged; push it on a move.
 */
export function writeUrl(state: PageState): string {
  const parts = ['v=1', `s=${state.strategyId}`, `b=${state.hand.board1.label}`]
  if (state.hand.moves.length > 0) parts.push(`m=${state.hand.moves.join('')}`, `at=${state.hand.cursor}`)
  if (state.bucket) parts.push(`cell=${state.bucket.row}${state.bucket.col === undefined ? '' : `.${state.bucket.col}`}`)
  const p = parseHand(state.find)
  if (p.ok) parts.push(`hand=${p.cards.map((c) => c.label).join('')}${p.thrown ? `-${p.thrown.label}` : ''}`)
  return parts.join('&')
}

/**
 * In: text from the URL, with or without "#". Out: the state it names, plus a line for each part that
 * made no sense and was dropped. Never throws: an old or mistyped link still opens the page.
 */
export function readUrl(text: string): { state: PageState; problems: string[] } {
  const q = new URLSearchParams(text.replace(/^[#?]/, ''))
  const problems: string[] = []
  const state: PageState = { ...START }

  const s = q.get('s')
  if (s !== null) {
    if (isStrategyId(s)) state.strategyId = s
    else problems.push(`no strategy called ${s}`)
  }
  const b = q.get('b')
  if (b !== null) {
    try { state.hand = startHand(b) } catch { problems.push(`${b} is not a board card`) }
  }
  const moves = q.get('m')?.match(/[2-6][cdh]|./g) ?? []
  for (const [i, key] of moves.entries()) {
    try { state.hand = play(state.hand, key) } catch {
      problems.push(`move ${i + 1} (${key}) is not possible there`)
      break
    }
  }
  const at = q.get('at')
  if (at !== null) {
    const n = Number(at)
    if (Number.isInteger(n) && n >= 0 && n <= state.hand.moves.length) state.hand = { ...state.hand, cursor: n }
    else problems.push(`no move ${at} in this hand`)
  }
  const cell = q.get('cell')
  if (cell !== null) {
    const m = /^([0-5])(?:\.([0-6]))?$/.exec(cell)
    if (m) state.bucket = m[2] === undefined ? { row: Number(m[1]) } : { row: Number(m[1]), col: Number(m[2]) }
    else problems.push(`no bucket ${cell}`)
  }
  const hand = q.get('hand')
  if (hand !== null) {
    const typed = hand.replace('-', ' threw ')
    if (parseHand(typed).ok) state.find = typed
    else problems.push(`${hand} is not a hand`)
  }
  return { state, problems }
}
