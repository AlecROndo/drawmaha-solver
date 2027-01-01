/**
 * What the Learn page says about a spot, as pure functions of the line and of
 * the range table `useMiniRange` read from the export: the actions on offer
 * and their colours, the path's tiles, the hands inside a region, and how
 * shares and mixes are printed. Players are P0 and P1, as on Play
 * and in the write-up.
 */

import { percents } from '../../main-viz/src/core/labels'
import type { Mix } from '../../solver-viz/src/engine/aggregate'
import { type RangeTable, weightOf } from '../../solver-viz/src/engine/table'
import { canonicalPicture, keyString } from '../../solver-viz/src/mini/canonical'
import { type MiniCard, miniGlyph } from '../../solver-viz/src/mini/cards'
import { type Bet, costOf, replay } from '../../solver-viz/src/mini/grammar'
import { type MiniLine, decisionOf, linesOf } from '../../solver-viz/src/ui/MiniScore'
import { type Hue, headOf, hueOf, stepsOf } from '../../solver-viz/src/ui/sofar/steps'

/** Which of a mix's three numbers an action is: `p` pushes (a bet, a raise, a card thrown), `c` goes along, `f` folds. */
export type Slot = 'p' | 'c' | 'f'

export interface Action {
  /** what `advance` takes */
  key: string
  slot: Slot
  /** on the action block: "Bet pot", "All-in", "Draw one" */
  name: string
  /** in a list or under a bar: "bet", "all-in", "draw" */
  short: string
  /** chips it puts in, 0 when none */
  chips: number
  hue: Hue
}

const PUSH: Record<string, [string, string]> = { bet: ['Bet pot', 'bet'], raise: ['Raise pot', 'raise'] }

/** In: a line. Out: the actions at its decision, the push first and fold last, as the solver page lists them; none when no decision stands. */
export function actionsAt(line: MiniLine): Action[] {
  const decision = decisionOf(line)
  if (decision.kind === 'draw') {
    return [
      { key: '1', slot: 'p', name: 'Draw one', short: 'draw', chips: 0, hue: 'draw' },
      { key: '0', slot: 'c', name: 'Stand pat', short: 'pat', chips: 0, hue: 'pat' },
    ]
  }
  if (decision.kind !== 'bet') return []
  const lines = linesOf(line)
  const behind = replay(lines).behind[decision.player]
  const actions = headOf(line).options.map(({ key, word, tone }): Action => {
    const chips = costOf(lines, key as Bet)
    const allIn = key === 'p' && chips === behind
    const [name, short] = allIn ? ['All-in', 'all-in'] : (PUSH[word] ?? [word[0].toUpperCase() + word.slice(1), word])
    return { key, slot: key as Slot, name, short, chips, hue: hueOf(tone, word) }
  })
  return actions.sort((a, b) => 'pcf'.indexOf(a.slot) - 'pcf'.indexOf(b.slot))
}

/** In: a line. Out: the spot's title in two parts, "P1 to act" and "facing a bet"; at the end, how the hand ended. */
export function spotWords(line: MiniLine): { who: string; detail: string } {
  const d = decisionOf(line)
  if (d.kind === 'draw') return { who: `P${d.player} to draw`, detail: 'one card, or none' }
  if (d.kind === 'board2') return { who: 'Second board card', detail: 'pick one to open the last round' }
  if (d.kind === 'over') {
    const end = stepsOf(line).at(-1)!
    if (end.kind === 'end' && end.why === 'fold') return { who: 'Hand over', detail: `P${1 - end.winner} folded, P${end.winner} takes ${end.pot}` }
    return { who: 'Hand over', detail: `showdown for ${end.pot}` }
  }
  const letters = linesOf(line).at(-1)!
  const detail = letters === '' ? 'first to bet' : letters.endsWith('pp') ? 'facing a raise' : letters.endsWith('p') ? 'facing a bet' : 'checked to'
  return { who: `P${d.player} to act`, detail }
}

export interface Tile {
  id: string
  who?: string
  what: string
  hue?: Hue
  /** the line to go back to: the hand just before this step */
  back?: MiniLine
  /** opens the picker for this board card */
  pick?: 1 | 2
  /** the place the hand stands at, which is not a control */
  now?: true
}

const DID: Record<string, string> = { 'threw one': 'Drew one', 'stood pat': 'Stood pat' }

/** In: a line. Out: the path: the board, each step played with the line before it, and the place the hand stands at. */
export function tilesOf(line: MiniLine): Tile[] {
  const tiles: Tile[] = []
  for (const step of stepsOf(line)) {
    if (step.kind === 'board' && step.card !== null) {
      tiles.push(step.which === 1 ? { id: 'b1', what: `Board ${miniGlyph(step.card)}`, pick: 1 } : { id: 'b2', who: '2nd card', what: miniGlyph(step.card), pick: 2 })
    } else if (step.kind === 'act') {
      const cost = step.key === 'x' || step.key === 'f' ? 0 : costOf(linesOf(step.back), step.key as Bet)
      const word = step.word[0].toUpperCase() + step.word.slice(1)
      tiles.push({ id: `r${step.round}${tiles.length}`, who: `P${step.seat}`, what: cost ? `${word} ${cost}` : word, hue: hueOf(step.tone, step.word), back: step.back })
    } else if (step.kind === 'draw') {
      tiles.push({ id: `d${step.seat}`, who: `P${step.seat}`, what: DID[step.word], hue: step.key === '1' ? 'draw' : 'pat', back: step.back })
    }
  }
  const d = decisionOf(line)
  const now = d.kind === 'over' ? (d.why === 'fold' ? 'Hand over' : 'Showdown') : d.kind === 'board2' ? '2nd board card' : `P${d.player} to ${d.kind === 'draw' ? 'draw' : 'act'}`
  return [...tiles, { id: 'now', what: now, now: true }]
}

/**
 * In: the table at a draw, whose mix is empty, and the export's rows there,
 * four numbers a holding (stand pat, then the throw of its low, mid and top
 * card). Out: the same table with drawing as the push and standing pat as the
 * calm action, so every view of the page reads a draw as it reads a bet.
 */
export function asDrawTable(table: RangeTable, throws: Float32Array): RangeTable {
  const c = new Float32Array(table.n)
  const p = new Float32Array(table.n)
  for (let i = 0; i < table.n; i++) {
    c[i] = throws[i * 4]
    p[i] = 1 - throws[i * 4]
  }
  return { ...table, c, p }
}

export interface HandLine {
  key: string
  /** the first of the twins, high card first */
  cards: MiniCard[]
  /** every hand on this line: the same hand in other suits, played the same */
  twins: MiniCard[][]
  /** the row of the table the first twin sits at */
  at: number
  share: number
  /** null when the strategy never brings the hand here */
  mix: Mix | null
  inner: number
  outer: number | null
}

/**
 * In: the table, the filter, a region (or null for all of them; a column of -1 is the whole
 * row), the board and an order. Out: the hands there, one line for a hand and its suit twins,
 * each with their share of the whole range and their weighted mix and equities. A hand that
 * threw different cards to get here is one hand.
 */
export function handsIn(t: RangeTable, mask: Uint8Array | null, region: { row: number; col: number } | null, board: readonly MiniCard[], sort: 'push' | 'share'): HandLine[] {
  const lines = new Map<string, HandLine & { sums: number[] }>()
  for (let i = 0; i < t.n; i++) {
    if (mask !== null && mask[i] === 0) continue
    if (region !== null && (t.row[i] !== region.row || (region.col >= 0 && t.col[i] !== region.col))) continue
    const cards = [...t.cards.subarray(i * 3, i * 3 + 3)].sort((a, b) => b - a)
    const key = keyString(canonicalPicture({ hole: cards, thrown: [], board: [...board] }).key)
    let line = lines.get(key)
    if (!line) lines.set(key, (line = { key, cards, twins: [], at: i, share: 0, mix: null, inner: 0, outer: null, sums: [0, 0, 0, 0, 0] }))
    if (!line.twins.some((x) => x.join() === cards.join())) line.twins.push(cards)
    const w = weightOf(t, i)
    line.share += w
    ;[t.p[i], t.c[i], t.f[i], t.eqI[i], t.eqO?.[i] ?? 0].forEach((v, k) => { line.sums[k] += w * v })
  }
  const out = [...lines.values()].map(({ sums, ...line }): HandLine => {
    if (line.share === 0) return line
    const [p, c, f, inner, outer] = sums.map((v) => v / line.share)
    return { ...line, mix: { p, c, f }, inner, outer: t.eqO ? outer : null }
  })
  return out.sort((a, b) => (sort === 'push' ? (b.mix?.p ?? -1) - (a.mix?.p ?? -1) : 0) || b.share - a.share || (a.key < b.key ? -1 : 1))
}

/** In: a share, 0 to 1. Out: "22%", "2.7%" or "<0.1%": one decimal under ten, because most regions are small. */
export function sharePct(share: number): string {
  const p = share * 100
  if (p > 0 && p < 0.05) return '<0.1%'
  return p >= 9.95 || p === 0 ? `${Math.round(p)}%` : `${p.toFixed(1).replace(/\.0$/, '')}%`
}

/** In: a mix. Out: a percentage for each action: whole numbers that add up to 100, except that an action which would print a false 0 prints "<1%" ("bet <1%, check 100%"). */
export const mixPct = (mix: readonly number[]): string[] => percents(mix).map((p, k) => (p === 0 && mix[k] > 0 ? '<1%' : `${p}%`))

/** In: a mix and the actions on offer. Out: "bet 36%, check 64%", for a tooltip or a screen reader. */
export const mixWords = (actions: readonly Action[], mix: Mix): string => {
  const text = mixPct(actions.map((a) => mix[a.slot]))
  return actions.map((a, k) => `${a.short} ${text[k]}`).join(', ')
}

/** In: each card's lean towards the push, from `deckStats`, and the board. Out: a bar 0 to 1 a card, the most over-represented card full. */
export function liftBars(lift: Float32Array, board: readonly MiniCard[]): number[] {
  const live = [...lift].filter((v, c) => v > 0 && !board.includes(c))
  const lo = Math.min(...live)
  const hi = Math.max(...live)
  return [...lift].map((v, c) => (hi > lo && v > 0 && !board.includes(c) ? (v - lo) / (hi - lo) : 0))
}

/** The deck as it is always laid out: clubs, diamonds, hearts, each low to high. */
export const DECK: readonly MiniCard[] = [0, 1, 2].flatMap((suit) => [0, 1, 2, 3, 4].map((rank) => rank * 3 + suit))
