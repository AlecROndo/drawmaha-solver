/**
 * What the Play page says about a hand and where each card lies, as pure
 * functions of the hand `play.ts` drives. The rules, the mixes and the grades
 * are that file's; this one only turns them into words and positions.
 */

import { SUIT_GLYPH, SUITS, isFold, isThrow, throwIndex, type Act, type CardIndex, type Throw } from './minidraw'
import { AGGRESSION, fmt, linesOf, phaseOf, replacementOf, spotOf, wordFor, type Deal, type Hand, type PlayRow } from './play'

type ActionRow = Extract<PlayRow, { kind: 'action' }>

/**
 * In: a deal, a seat and the throws so far. Out: the seat's three cards in the
 * draw's order (low, mid, top), the new card lying where the thrown one was.
 * Keeping the places fixed means a draw changes one card and moves none.
 */
export function seatCards(deal: Deal, seat: 0 | 1, throws: [Throw | null, Throw | null]): CardIndex[] {
  const cards = [...deal.order[seat]]
  const t = throws[seat]
  const got = replacementOf(deal, seat, throws)
  if (t !== null && got !== null) cards[throwIndex(t)] = got
  return cards
}

/** In: the hand's rows. Out: the rows of the betting round in progress, or of the last one once the hand is over. */
function roundRows(rows: PlayRow[]): ActionRow[] {
  const from = rows.findLastIndex((r) => r.kind === 'board' || (r.kind === 'action' && isThrow(r.act)))
  return rows.slice(from + 1).filter((r): r is ActionRow => r.kind === 'action')
}

const PAST: Record<string, string> = { check: 'checked', call: 'called', bet: 'bet', raise: 'raised', fold: 'folded' }

/** In: a row of betting. Out: "bets 2" for the solver, "bet 2" for you, whose move is already made. */
const said = (r: ActionRow): string => `${r.human ? PAST[r.label] : `${r.label}s`}${r.cost ? ` ${r.cost}` : ''}`

/** In: a hand and a seat. Out: what the seat last did in this betting round, "bets 2", or '' if it has not acted in it. */
export function didOf(h: Hand, seat: 0 | 1): string {
  const last = roundRows(h.rows).findLast((r) => r.seat === seat)
  return last ? said(last) : ''
}

/** In: the hand's rows and a seat. Out: "drew one", "stood pat", or '' before its draw. It stays beside the seat to the end. */
export function drewOf(rows: PlayRow[], seat: 0 | 1): string {
  const row = rows.find((r): r is ActionRow => r.kind === 'action' && r.seat === seat && isThrow(r.act))
  return row ? (row.act === 'n' ? 'stood pat' : 'drew one') : ''
}

/**
 * In: a hand at your decision or over. Out: the line over the table in two
 * parts: whose turn it is or who won, and what it answers or how it ended.
 */
export function turnOf(h: Hand): { who: string; say: string } {
  const phase = phaseOf(h)
  if (phase === 'over') {
    const result = h.result ?? 0
    const last = linesOf(h).at(-1)!
    const folder = roundRows(h.rows).at(-1)
    return {
      who: result === 0 ? 'A push' : result > 0 ? `You win ${fmt(result)}` : `The solver wins ${fmt(-result)}`,
      say: isFold(last) ? (folder?.human ? 'you folded' : 'the solver folded') : 'showdown',
    }
  }
  if (phase === 'draw') return { who: 'You to draw', say: 'throw one, or stand pat' }
  const did = didOf(h, (1 - h.humanSeat) as 0 | 1)
  return { who: 'You to act', say: did ? `the solver ${did}` : 'first to act' }
}

/** In: the text `verdictOf` writes. Out: its verdict, and the parts before it, the cards held and, at a showdown, each half. */
export function verdictLines(text: string): { verdict: string; lines: string[] } {
  const parts = text.split(/ · | — /)
  return { verdict: parts.at(-1)!, lines: parts.slice(0, -1) }
}

/**
 * In: a hand at your decision. Out: how the roll chooses there, "low rolls bet,
 * high rolls check": the mix is laid over 0 to 99 in `AGGRESSION` order.
 * Every decision has at least two actions. A throw is named without its card, because which card depends on the mix;
 * `n` is a throw of nothing, standing pat, and keeps its own word.
 */
export function rollWords(h: Hand): string {
  const { legal } = spotOf(h)
  const acts = AGGRESSION.filter((a) => legal.includes(a))
  const word = (a: Act) => (isThrow(a) && a !== 'n' ? 'throw a card' : wordFor(h, a, true))
  return `low rolls ${word(acts[0])}, high rolls ${word(acts.at(-1)!)}`
}

/** What each half of the pot compares, for a reader who has not met the game. */
const HALF: Record<string, string> = { 'inner half': 'three in hand', 'outer half': 'two in hand, two on the board' }

/** In: a hand that is over. Out: why it paid as it did: each half with what it compares and who took it, or whose chips a fold gave up. */
export function endWords(h: Hand): string {
  const last = h.rows.at(-1)
  const halves = last?.kind === 'result' ? verdictLines(last.text).lines.slice(2) : []
  if (halves.length === 0) return `No showdown: ${(h.result ?? 0) > 0 ? 'you win what the solver had put in' : 'the solver wins what you had put in'}.`
  return halves
    .map((line) => {
      const [half, how] = line.split(': ')
      return `${half[0].toUpperCase()}${half.slice(1)} (${HALF[half]}): ${how}.`
    })
    .join(' ')
}

/** In: a line that names cards as the pack does, "throw 6c". Out: the same with the suits drawn, "throw 6♣". */
export const glyphs = (text: string): string => text.replace(/\b([2-6])([cdh])\b/g, (_, rank: string, suit: string) => rank + SUIT_GLYPH[SUITS.indexOf(suit)])
