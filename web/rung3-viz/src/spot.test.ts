import { describe, expect, it } from 'vitest'

import type { RangeTable } from '../../solver-viz/src/engine/table'
import { parseMini } from '../../solver-viz/src/mini/cards'
import type { MiniLine } from '../../solver-viz/src/ui/MiniScore'
import { actionsAt, asDrawTable, handsIn, liftBars, mixPct, sharePct, spotWords, tilesOf } from './spot'

const START: MiniLine = { board1: parseMini('6h'), r1: '', draws: [], board2: null, r2: '' }
const cards = (...labels: string[]) => labels.map(parseMini)

/** A table of the given holdings, all in cell (0, 0), each with its weight and its chance of betting. */
function table(hands: { cards: string[]; weight: number; p: number }[]): RangeTable {
  const n = hands.length
  const zero = new Float32Array(n)
  return {
    n,
    rows: 6,
    cols: 5,
    handSize: 3,
    deckSize: 15,
    cards: Uint8Array.from(hands.flatMap((h) => cards(...h.cards))),
    weight: Float32Array.from(hands.map((h) => h.weight)),
    row: new Uint8Array(n),
    col: new Uint8Array(n),
    f: zero,
    c: Float32Array.from(hands.map((h) => 1 - h.p)),
    p: Float32Array.from(hands.map((h) => h.p)),
    eq: new Float32Array(n).fill(0.5),
    eqI: new Float32Array(n).fill(0.25),
    eqO: null,
  }
}

describe('actionsAt', () => {
  it('names the opening bet with its price, the push first', () => {
    expect(actionsAt(START).map((a) => [a.name, a.chips, a.hue])).toEqual([
      ['Bet pot', 2, 'bet'],
      ['Check', 0, 'check'],
    ])
  })
  it('puts fold last when facing a bet, and prices the call and the raise', () => {
    expect(actionsAt({ ...START, r1: 'p' }).map((a) => [a.name, a.chips, a.slot])).toEqual([
      ['Raise pot', 8, 'p'],
      ['Call', 2, 'c'],
      ['Fold', 0, 'f'],
    ])
  })
  it('calls the bet that empties the stack all-in', () => {
    expect(actionsAt({ ...START, r1: 'pp' })[0].name).toBe('All-in')
  })
  it('offers a card or none at the draw, in the draw colours', () => {
    expect(actionsAt({ ...START, r1: 'xx' }).map((a) => [a.key, a.name, a.hue])).toEqual([
      ['1', 'Draw one', 'draw'],
      ['0', 'Stand pat', 'pat'],
    ])
  })
  it('offers nothing when the hand is over or a board card is owed', () => {
    expect(actionsAt({ ...START, r1: 'pf' })).toEqual([])
    expect(actionsAt({ ...START, r1: 'xx', draws: [0, 1] })).toEqual([])
  })
})

describe('spotWords', () => {
  it('says who acts, as P0 or P1, the names Play and the write-up use', () => {
    expect(spotWords(START)).toEqual({ who: 'P0 to act', detail: 'first to bet' })
    expect(spotWords({ ...START, r1: 'x' })).toEqual({ who: 'P1 to act', detail: 'checked to' })
    expect(spotWords({ ...START, r1: 'p' })).toEqual({ who: 'P1 to act', detail: 'facing a bet' })
    expect(spotWords({ ...START, r1: 'pp' })).toEqual({ who: 'P0 to act', detail: 'facing a raise' })
    expect(spotWords({ ...START, r1: 'xx' })).toEqual({ who: 'P0 to draw', detail: 'one card, or none' })
  })
  it('says how a hand ended', () => {
    expect(spotWords({ ...START, r1: 'pf' })).toEqual({ who: 'Hand over', detail: 'P1 folded, P0 takes 4' })
    expect(spotWords({ ...START, r1: 'xx', draws: [0, 0], board2: parseMini('5c'), r2: 'xx' }).detail).toBe('showdown for 2')
  })
})

describe('tilesOf', () => {
  it('is the board card and the place now at the start', () => {
    expect(tilesOf(START).map((t) => t.what)).toEqual(['Board 6♥', 'P0 to act'])
  })
  it('carries each step played, its price and the line to go back to', () => {
    const line: MiniLine = { ...START, r1: 'xpc', draws: [1, 0], board2: parseMini('5c'), r2: 'x' }
    const tiles = tilesOf(line)
    expect(tiles.map((t) => `${t.who ?? ''} ${t.what}`.trim())).toEqual([
      'Board 6♥', 'P0 Check', 'P1 Bet 2', 'P0 Call 2', 'P0 Drew one', 'P1 Stood pat', '2nd card 5♣', 'P0 Check', 'P1 to act',
    ])
    expect(tiles[2].back).toEqual({ ...START, r1: 'x' })
    expect(tiles[6].pick).toBe(2)
    expect(tiles.at(-1)?.now).toBe(true)
  })
})

describe('asDrawTable', () => {
  it('reads drawing as the push and standing pat as the calm action', () => {
    const t = asDrawTable(table([{ cards: ['6c', '4c', '3c'], weight: 1, p: 0 }]), Float32Array.from([0.25, 0.5, 0.25, 0]))
    expect([t.p[0], t.c[0], t.f[0]]).toEqual([0.75, 0.25, 0])
  })
})

describe('handsIn', () => {
  const board = [parseMini('6h')]
  it('puts the same hand in another suit on one line and adds their weight', () => {
    // clubs and diamonds are interchangeable beside a heart
    const lines = handsIn(table([{ cards: ['5c', '4c', '2c'], weight: 0.2, p: 0.5 }, { cards: ['5d', '4d', '2d'], weight: 0.2, p: 0.5 }]), null, null, board, 'push')
    expect(lines).toHaveLength(1)
    expect(lines[0].twins).toHaveLength(2)
    expect(lines[0].share).toBeCloseTo(0.4)
    expect(lines[0].mix?.p).toBeCloseTo(0.5)
  })
  it('averages one hand over what it threw, by weight', () => {
    const lines = handsIn(table([{ cards: ['5c', '4c', '2c'], weight: 0.3, p: 1 }, { cards: ['5c', '4c', '2c'], weight: 0.1, p: 0 }]), null, null, board, 'push')
    expect(lines).toHaveLength(1)
    expect(lines[0].mix?.p).toBeCloseTo(0.75)
  })
  it('sorts by the push or by how common, and leaves out what the filter or the region does', () => {
    const t = table([{ cards: ['5c', '4c', '2c'], weight: 0.7, p: 0.1 }, { cards: ['4c', '3d', '2c'], weight: 0.3, p: 0.9 }])
    expect(handsIn(t, null, null, board, 'push').map((l) => l.share.toFixed(1))).toEqual(['0.3', '0.7'])
    expect(handsIn(t, null, null, board, 'share').map((l) => l.share.toFixed(1))).toEqual(['0.7', '0.3'])
    expect(handsIn(t, Uint8Array.from([1, 0]), null, board, 'push')).toHaveLength(1)
    expect(handsIn(t, null, { row: 2, col: 0 }, board, 'push')).toEqual([])
  })
  it('gives a hand that never gets here no mix', () => {
    expect(handsIn(table([{ cards: ['5c', '4c', '2c'], weight: 0, p: 0.5 }]), null, null, board, 'push')[0].mix).toBeNull()
  })
})

describe('the printed numbers', () => {
  it('writes shares with one decimal under ten, and never a false zero', () => {
    expect([0.349, 0.033, 0.0004, 0, 0.03].map(sharePct)).toEqual(['35%', '3.3%', '<0.1%', '0%', '3%'])
  })
  it('writes a mix that adds up to 100', () => {
    expect(mixPct([1 / 3, 1 / 3, 1 / 3])).toEqual(['34%', '33%', '33%'])
    expect(mixPct([0.998, 0.002])).toEqual(['100%', '<1%'])
  })
})

describe('liftBars', () => {
  it('scales the cards off the board between the least and the most over-represented', () => {
    const lift = new Float32Array(15).fill(1)
    lift[0] = 2
    lift[1] = 0.5
    lift[2] = 9
    const bars = liftBars(lift, [2])
    expect(bars[0]).toBe(1)
    expect(bars[1]).toBe(0)
    expect(bars[2]).toBe(0)
    expect(bars[3]).toBeCloseTo(1 / 3)
  })
  it('is flat when nothing leans', () => {
    expect(liftBars(new Float32Array(15), []).every((v) => v === 0)).toBe(true)
  })
})
