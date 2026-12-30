/**
 * Finds one exact hand: reads what somebody typed, and answers from the analysis on screen.
 * Mistakes come back as sentences to show under the input, never as exceptions.
 */
import { analyse, handRows, type Analysis, type HandRow } from './analyse'
import { card, highFirst, type Card } from './cards'
import { goTo, spotOf, timeline, type Hand } from './hand'
import type { Strategy } from './strategy'

export interface Problem {
  ok: false
  /** 'incomplete' is still being typed: show it quietly, not as an error */
  code: 'incomplete' | 'bad-card' | 'repeat' | 'too-many' | 'on-board' | 'no-throw' | 'unreached'
  message: string
}
export type Parsed = { ok: true; cards: Card[]; thrown: Card | null } | Problem
export type Lookup = { ok: true; hand: HandRow } | Problem

const SUITS = 'cdh♣♦♥'

/** In: loose text. Out: the cards in it, in typed order, or the first thing wrong with it. */
function readCards(text: string): Card[] | Problem {
  const bad = (message: string): Problem => ({ ok: false, code: 'bad-card', message })
  const chars = [...text.replace(/[\s,.\-\uFE0F]/g, '')]
  const cards: Card[] = []
  for (let i = 0; i < chars.length; i += 2) {
    const rank = chars[i]
    const suit = chars[i + 1]?.toLowerCase()
    if (!'23456'.includes(rank)) return bad(`${rank.toUpperCase()} is not in this deck. Ranks run from 2 to 6.`)
    if (suit === undefined) return { ok: false, code: 'incomplete', message: `${rank} needs a suit: c, d or h.` }
    if (suit === 's' || suit === '♠') return bad('This deck has clubs, diamonds and hearts only.')
    if (!SUITS.includes(suit)) return bad(`${suit} is not a suit. Use c, d or h.`)
    cards.push(card(rank + suit))
  }
  return cards
}

/**
 * In: text such as "6c5c3d", "6♣ 5♣ 3♦" or "6c5c3d threw 2h". Out: the three cards, high first,
 * and the thrown card if one was named; or a Problem whose message can be shown as it is.
 */
export function parseHand(text: string): Parsed {
  const [held, threw, extra] = text.split(/\s*(?:threw|\/)\s*/i)
  const cards = readCards(held)
  if (!Array.isArray(cards)) return cards
  const gone = threw ? readCards(threw) : []
  if (!Array.isArray(gone)) return gone
  const seen = new Set<number>()
  for (const c of [...cards, ...gone]) {
    if (seen.has(c.id)) return { ok: false, code: 'repeat', message: `${c.glyph} is in there twice.` }
    seen.add(c.id)
  }
  if (cards.length === 0) return { ok: false, code: 'incomplete', message: 'Type three cards, such as 6c5c3d.' }
  if (cards.length > 3) return { ok: false, code: 'too-many', message: `That is ${cards.length} cards. A hand is three.` }
  if (cards.length < 3) return { ok: false, code: 'incomplete', message: cards.length === 2 ? 'Add one more card.' : 'Add 2 more cards.' }
  if (gone.length > 1 || extra !== undefined) return { ok: false, code: 'too-many', message: 'A player throws at most one card.' }
  return { ok: true, cards: highFirst(cards), thrown: gone[0] ?? null }
}

/**
 * In: the analysis on screen and typed text. Out: that hand's row (bucket, mix, throws), or a
 * Problem to show. Real cards go in and come out; suit-swapped positions share one stored answer
 * and the swap is handled underneath. A hand that never arrives has `reached: false` and no mix.
 */
export function lookup(a: Analysis, text: string): Lookup {
  const p = parseHand(text)
  if (!p.ok) return p
  const clash = [...p.cards, ...(p.thrown ? [p.thrown] : [])].find((c) => a.spot.board.some((b) => b.id === c.id))
  if (clash) return { ok: false, code: 'on-board', message: `${clash.glyph} is on the board.` }
  if (p.thrown && a.spot.thrown[a.actor] !== 1) return { ok: false, code: 'no-throw', message: 'Nothing has been thrown by this player here. Type just the three cards.' }
  if (!a.range) return { ok: false, code: 'unreached', message: 'This strategy never plays into this spot.' }
  const want = new Set(p.cards.map((c) => c.id))
  const rows = handRows(a, (r, i) => {
    for (let k = 0; k < 3; k++) if (!want.has(r.cards[i * 4 + k])) return false
    return p.thrown === null || r.cards[i * 4 + 3] === p.thrown.id
  })
  return { ok: true, hand: rows[0] }
}

/**
 * In: a strategy, a hand and three cards that never reach its current spot. Out: the earlier
 * decision that ruled them out, worded for the screen ("3h2d2c never checks here."), with the step to
 * jump to. Null when no single decision did, which includes hands that changed at the draw.
 */
export async function explainMissing(strategy: Strategy, hand: Hand, cards: readonly Card[]): Promise<{ step: number; words: string } | null> {
  const steps = timeline(hand).filter((s) => s.played)
  const { actor } = spotOf(hand)
  for (const s of steps) {
    if (s.actor === null || s.actor !== actor) continue
    if (s.key === '1') return null // from here on the player holds a different three cards
    const a = await analyse(strategy, goTo(hand, s.before))
    if (!a) continue
    const r = lookup(a, cards.map((c) => c.label).join(''))
    const k = a.actions.findIndex((x) => x.key === s.key)
    if (r.ok && r.hand.mix && r.hand.mix[k] === 0) {
      const verb = { fold: 'folds', check: 'checks', call: 'calls', bet: 'bets', raise: 'raises', 'stand pat': 'stands pat', 'draw one': 'draws one' }[a.actions[k].verb]
      return { step: s.before, words: `${cards.map((c) => c.glyph).join(' ')} never ${verb} here.` }
    }
  }
  return null
}
