/**
 * One hand of mini-drawmaha as the public record: the first board card, then every move in
 * order. No strategy and no private cards here, so it is instant and works before any data loads.
 *
 * A move is a short key, the same string a button passes to `play` and the URL stores:
 *   f fold · c check or call · p bet, raise or all-in · 0 stand pat · 1 draw one · "2c" the second board card
 *
 * A Hand never changes; each call returns a new one. Undone moves stay in `moves` after `cursor`,
 * so going back and then on again loses nothing.
 */
import { card, deck, type Card } from './cards'
import { actorOf, betWord, costOf, replay, type Bet } from '../../../solver-viz/src/mini/grammar'
import { advance, decisionOf, linesOf, nextOptions, type MiniLine } from '../../../solver-viz/src/ui/MiniScore'
import type { MiniSpot } from '../../../solver-viz/src/mini/points'

export type Seat = 0 | 1
export type Street = 'First bet' | 'Draw' | 'Second card' | 'Second bet' | 'End'
/** What a move does, for coloring: gives up, goes along, or pushes (chips in, or a card thrown). */
export type Tone = 'fold' | 'passive' | 'push'

export interface Hand {
  readonly board1: Card
  /** every move, including ones stepped back over */
  readonly moves: readonly string[]
  /** how many of `moves` have been played; the hand stands just after them */
  readonly cursor: number
}

export interface Option {
  /** pass this to `play` */
  key: string
  verb: 'fold' | 'check' | 'call' | 'bet' | 'raise' | 'stand pat' | 'draw one'
  /** "Check", "Bet pot", "Call", "Raise pot", "All-in", "Fold", "Stand pat", "Draw one" */
  name: string
  /** the name with its price, ready for a button: "Raise pot · 8" */
  words: string
  /** how a past step reads: "Raised 8", "Drew one" */
  past: string
  /** chips it takes from the player's stack now */
  chips: number
  /** the player's total for this betting round afterwards; what "raise to" counts */
  to: number
  allIn: boolean
  tone: Tone
}

export interface Spot {
  kind: 'bet' | 'draw' | 'board2' | 'over'
  street: Street
  board: Card[]
  pot: number
  /** chips each player still has */
  stacks: [number, number]
  /** chips each player has put in, ante included */
  committed: [number, number]
  toCall: number
  /** who decides here; null when a card is due or the hand is over */
  actor: Seat | null
  /** always bet or raise first, then check or call, then fold; at a draw, draw one then stand pat */
  options: Option[]
  /** the cards that may come as the second board card; empty unless one is due */
  openCards: Card[]
  /** cards each player threw, for players who have drawn */
  thrown: (0 | 1)[]
  endedBy: 'fold' | 'showdown' | null
  /** the player who did not fold; null at a showdown, which only private cards could settle */
  winner: Seat | null
  /** who the page is about: "Player 1 to act", "Player 0's draw", "Hand over" */
  headline: string
  /** the rest of the sentence: "facing a bet, 2 to call", "facing an all-in, 17 to call", "swap one card or keep all three" */
  detail: string
}

export interface Step {
  key: string
  /** "Bet 2", "Drew one", "Dealt 2♣" */
  words: string
  actor: Seat | null
  street: Street
  tone: Tone | 'deal'
  /** pass to `goTo` to stand at the decision itself */
  before: number
  /** pass to `goTo` to stand just after it */
  after: number
  potAfter: number
  /** false for moves stepped back over */
  played: boolean
  /** the spot it was played from, with every option that was on offer */
  spot: Spot
}

const isCardKey = (key: string): boolean => key.length === 2

/**
 * In: the first board card ("4h" or a Card's id). Out: a hand with no moves yet, Player 0 to act.
 * Where every session begins; three private cards each are already dealt and stay unknown.
 */
export const startHand = (board1: string | number): Hand => ({ board1: card(board1), moves: [], cursor: 0 })

/** In: a hand. Out: its played moves as the copied site code's line record, which the rules read. */
export function lineOf(hand: Hand): MiniLine {
  let line: MiniLine = { board1: hand.board1.id, r1: '', draws: [], board2: null, r2: '' }
  for (const key of hand.moves.slice(0, hand.cursor)) line = isCardKey(key) ? { ...line, board2: card(key).id } : advance(line, key)
  return line
}

/**
 * In: a line standing at a decision. Out: every action on offer, worded and priced for a button,
 * in the one display order that buttons, bars and mixes all share (push, go along, fold).
 */
function optionsOf(line: MiniLine): Option[] {
  const d = decisionOf(line)
  if (d.kind === 'draw') {
    return [
      { key: '1', verb: 'draw one', name: 'Draw one', words: 'Draw one', past: 'Drew one', chips: 0, to: 0, allIn: false, tone: 'push' },
      { key: '0', verb: 'stand pat', name: 'Stand pat', words: 'Stand pat', past: 'Stood pat', chips: 0, to: 0, allIn: false, tone: 'passive' },
    ]
  }
  if (d.kind !== 'bet') return []
  const lines = linesOf(line)
  const current = lines[lines.length - 1]
  const { inRound, behind } = replay(lines)
  return nextOptions(line).reverse().map(({ key }) => {
    const verb = betWord(key as Bet, current) as 'fold' | 'check' | 'call' | 'bet' | 'raise'
    const chips = costOf(lines, key as Bet)
    const allIn = chips > 0 && chips === behind[d.player]
    const shove = key === 'p' && allIn
    const name = shove ? 'All-in' : { fold: 'Fold', check: 'Check', call: 'Call', bet: 'Bet pot', raise: 'Raise pot' }[verb]
    const past = shove ? 'All-in' : { fold: 'Folded', check: 'Checked', call: 'Called', bet: 'Bet', raise: 'Raised' }[verb]
    return {
      key, verb, name, words: chips > 0 ? `${name} · ${chips}` : name, past: chips > 0 ? `${past} ${chips}` : past,
      chips, to: inRound[d.player] + chips, allIn, tone: key === 'f' ? 'fold' : key === 'c' ? 'passive' : 'push',
    }
  })
}

/** In: a line. Out: everything public about where it stands. The one place words and chips are worked out. */
function spotOfLine(line: MiniLine): Spot {
  const d = decisionOf(line)
  const lines = linesOf(line)
  const { pot, committed, behind } = replay(lines)
  const board = line.board2 === null ? [card(line.board1)] : [card(line.board1), card(line.board2)]
  const actor = d.kind === 'bet' || d.kind === 'draw' ? d.player : null
  const toCall = d.kind === 'bet' ? Math.min(committed[1 - d.player] - committed[d.player], behind[d.player]) : 0
  let winner: Seat | null = null
  if (d.kind === 'over' && d.why === 'fold') winner = (1 - actorOf(lines[lines.length - 1].slice(0, -1))) as Seat
  // seats count from zero, as in Play, the write-up, Kuhn, Leduc and the wiki: P0 acts first
  const who = (p: number): string => `Player ${p}`
  const last = lines[lines.length - 1]
  // a push that left its player nothing behind is an all-in, whatever it raised
  const facing = !last.endsWith('p') || d.kind !== 'bet' ? null : behind[1 - d.player] === 0 ? 'all-in' : last.at(-2) === 'p' ? 'raise' : 'bet'
  const [headline, detail] =
    d.kind === 'bet' ? [`${who(d.player)} to act`, facing ? `facing ${facing === 'all-in' ? 'an' : 'a'} ${facing}, ${toCall} to call` : last === '' ? 'first to bet' : 'checked to']
    : d.kind === 'draw' ? [`${who(d.player)}'s draw`, 'swap one card or keep all three']
    : d.kind === 'board2' ? ['Second board card', 'deal one to go on']
    : ['Hand over', winner !== null ? `${who(1 - winner)} folded` : 'showdown']
  return {
    kind: d.kind,
    street: d.kind === 'bet' ? (d.round === 1 ? 'First bet' : 'Second bet') : d.kind === 'draw' ? 'Draw' : d.kind === 'board2' ? 'Second card' : 'End',
    board, pot, stacks: behind, committed, toCall, actor,
    options: optionsOf(line),
    openCards: d.kind === 'board2' ? deck().filter((c) => c.id !== line.board1) : [],
    thrown: line.draws,
    endedBy: d.kind === 'over' ? d.why : null,
    winner, headline, detail,
  }
}

/**
 * In: a hand. Out: the public facts where it stands (board, pot, stacks, whose turn, options).
 * Everything a page shows around the grid comes from this one call.
 */
export const spotOf = (hand: Hand): Spot => spotOfLine(lineOf(hand))

/**
 * In: a hand and an option key, or a card such as "2c" when the second board card is due.
 * Out: the hand after it. Playing the move that was already next keeps the later moves; a
 * different one drops them. Throws, naming what is on offer, if the move is not legal here.
 */
export function play(hand: Hand, key: string): Hand {
  const spot = spotOf(hand)
  if (spot.kind === 'over') throw new Error(`the hand is over (${spot.detail}); step back to play something else`)
  if (spot.kind === 'board2') {
    const c = card(key)
    if (c.id === hand.board1.id) throw new Error(`${c.label} is already on the board`)
    key = c.label
  } else if (!spot.options.some((o) => o.key === key)) {
    throw new Error(`"${key}" is not on offer here; want one of ${spot.options.map((o) => o.key).join(', ')}`)
  }
  const same = hand.moves[hand.cursor] === key
  return { ...hand, moves: same ? hand.moves : [...hand.moves.slice(0, hand.cursor), key], cursor: hand.cursor + 1 }
}

/** In: a hand. Out: it one move earlier, or itself at the start. The undone move stays in `moves`. */
export const back = (hand: Hand): Hand => (hand.cursor === 0 ? hand : { ...hand, cursor: hand.cursor - 1 })

/**
 * In: a hand and how many moves should be played (0 is the start; a timeline step's `before` or
 * `after`). Out: the hand there, with later moves kept. This is what clicking a past step calls.
 */
export function goTo(hand: Hand, cursor: number): Hand {
  if (!Number.isInteger(cursor) || cursor < 0 || cursor > hand.moves.length) throw new Error(`cannot go to move ${cursor}; this hand has moves 0 to ${hand.moves.length}`)
  return { ...hand, cursor }
}

/**
 * In: a hand and a new first board card. Out: the same betting on the new board. If that card was
 * the second board card, the hand is cut back to where a second card is due.
 */
export function setBoard1(hand: Hand, board1: string | number): Hand {
  const c = card(board1)
  const clash = hand.moves.indexOf(c.label)
  const moves = clash < 0 ? hand.moves : hand.moves.slice(0, clash)
  return { board1: c, moves, cursor: Math.min(hand.cursor, moves.length) }
}

/**
 * In: a hand and a second board card. Out: the hand with it, whether the card is due now or was
 * dealt earlier (later betting is kept). Throws if it is not due yet or is the first card.
 */
export function setBoard2(hand: Hand, board2: string | number): Hand {
  const c = card(board2)
  const at = hand.moves.findIndex(isCardKey)
  if (at < 0) {
    if (spotOf(hand).kind !== 'board2') throw new Error('the second board card is not due yet')
    return play(hand, c.label)
  }
  if (c.id === hand.board1.id) throw new Error(`${c.label} is already on the board`)
  return { ...hand, moves: hand.moves.map((m, i) => (i === at ? c.label : m)), cursor: Math.max(hand.cursor, at + 1) }
}

/**
 * In: a hand. Out: one entry per move, undone ones included, each with its words, the pot after
 * it, where to jump, and the options that were there. Draws the "hand so far" strip.
 */
export function timeline(hand: Hand): Step[] {
  return hand.moves.map((key, i) => {
    const spot = spotOf({ ...hand, cursor: i })
    const option = spot.options.find((o) => o.key === key)
    return {
      key,
      words: option ? option.past : `Dealt ${card(key).glyph}`,
      actor: spot.actor, street: spot.street, tone: option ? option.tone : 'deal',
      before: i, after: i + 1,
      potAfter: spotOf({ ...hand, cursor: i + 1 }).pot,
      played: i < hand.cursor,
      spot,
    }
  })
}

/** In: a hand at a decision. Out: the record the strategy files are indexed by, or null where nobody decides. */
export function pointSpot(hand: Hand): MiniSpot | null {
  const line = lineOf(hand)
  const d = decisionOf(line)
  if (d.kind !== 'bet' && d.kind !== 'draw') return null
  return {
    board: line.board2 === null ? [line.board1] : [line.board1, line.board2],
    lines: linesOf(line), draws: [...line.draws], player: d.player,
  }
}
