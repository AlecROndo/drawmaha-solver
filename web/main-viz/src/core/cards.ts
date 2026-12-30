/**
 * A card the way a page wants it: one object carrying its number for the solver and its
 * spellings for the screen. Everything in core hands out these, never bare numbers.
 */
import { MINI_RANKS, MINI_SUITS, MINI_SUIT_GLYPH, assertMiniCard, parseMini, rankOf, suitOf, type MiniCard } from '../../../solver-viz/src/mini/cards'

export interface Card {
  /** 0..14, the solver's number for the card */
  id: MiniCard
  /** typed form: "4h" */
  label: string
  /** shown form: "4♥" */
  glyph: string
  rank: string
  suit: 'c' | 'd' | 'h'
  suitGlyph: string
}

const DECK: readonly Card[] = Array.from({ length: 15 }, (_, id) => {
  const rank = MINI_RANKS[rankOf(id)]
  const s = suitOf(id)
  const suit = MINI_SUITS[s] as Card['suit']
  return { id, rank, suit, suitGlyph: MINI_SUIT_GLYPH[s], label: rank + suit, glyph: rank + MINI_SUIT_GLYPH[s] }
})

/** All 15 cards, 2♣ first and 6♥ last. For card pickers and for drawing the deck. */
export const deck = (): readonly Card[] => DECK

/**
 * In: a card as "4h", "4♥" or its number. Out: the Card. Throws, naming the text, on anything
 * the 15-card deck does not hold, so a typo in a page's code fails at once.
 */
export function card(c: string | number): Card {
  const id = typeof c === 'string' ? parseMini(c) : c
  assertMiniCard(id)
  return DECK[id]
}

/** In: some cards. Out: them high card first, the way players write a hand (6♣ 5♣ 3♦). */
export const highFirst = (cards: readonly Card[]): Card[] =>
  [...cards].sort((a, b) => rankOf(b.id) - rankOf(a.id) || suitOf(a.id) - suitOf(b.id))
