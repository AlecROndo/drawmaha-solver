import { readFileSync } from 'node:fs'
import { beforeAll, describe, expect, it } from 'vitest'
import { analyse, handsIn, type Analysis, type HandRow } from './analyse'
import { play, spotOf, startHand, type Hand } from './hand'
import { explainMissing, lookup, parseHand } from './lookup'
import { STRATEGIES } from '../../../solver-viz/src/mini/strategies'
import { loadStrategy, type Strategy } from './strategy'
import { REPO, disk, strategy } from './disk'

const walk = (board: string, keys: string): Hand => (keys === '' ? [] : keys.split(' ')).reduce(play, startHand(board))
const sum = (a: readonly number[]) => a.reduce((s, v) => s + v, 0)
let s: Strategy
const at = async (board: string, keys: string, from = s): Promise<Analysis> => (await analyse(from, walk(board, keys)))!
const found = (a: Analysis, text: string): HandRow => {
  const r = lookup(a, text)
  if (!r.ok) throw new Error(r.message)
  return r.hand
}
beforeAll(async () => { s = await strategy() })

describe('loading a strategy', () => {
  it('carries the three grades the repo records: 0.0613, 0.108, 0.136', async () => {
    const got = Object.fromEntries(await Promise.all(STRATEGIES.map(async (c) => [c.id, (await strategy(c.id)).grade])))
    expect(got).toEqual({ tabular: '0.0613', 'deep-exact': '0.108', 'deep-pi': '0.136' })
  })
  it('says what is wrong when a server has already unzipped the files', async () => {
    const unzipped = async (u: string) => (u.endsWith('.gz') ? new Response(new Uint8Array(1940).fill(125)) : disk(u))
    await expect(loadStrategy('tabular', { fetcher: unzipped })).rejects.toThrow(/Content-Encoding/)
  })
})

describe('the bucket grid', () => {
  const spots: [string, string, number][] = [
    ['4h', '', 5], ['2c', 'p', 5], ['4h', 'c p', 5], ['4h', 'c c', 5], ['6d', 'p c 1', 5],
    ['4h', 'c c 0 0 2c', 7], ['4h', 'p c 1 0 2c', 7], ['4h', 'c c 1 1 4c p', 7],
  ]
  it.each(spots)('on %s after "%s": weights sum to 1, mixes sum to 1, and buckets rebuild the overall', async (board, keys, cols) => {
    const a = await at(board, keys)
    expect(a.grid.rows).toHaveLength(6)
    expect(a.grid.cols).toHaveLength(cols)
    expect(a.grid.cells).toHaveLength(6 * cols)
    expect(sum(a.grid.cells.map((c) => c.weight))).toBeCloseTo(1, 5)
    expect(sum(a.actions.map((x) => x.freq))).toBeCloseTo(1, 5)
    for (const c of a.grid.cells) {
      if (c.weight === 0) expect(c.mix).toBeNull()
      else expect(sum(c.mix!)).toBeCloseTo(1, 5)
      if (c.hands === 0) expect(c.weight).toBe(0)
    }
    a.actions.forEach((x, k) => {
      const rebuilt = sum(a.grid.cells.map((c) => c.weight * (c.mix?.[k] ?? 0)))
      expect(rebuilt).toBeCloseTo(x.freq, 5)
    })
    expect(sum(a.grid.rows.map((r) => r.weight))).toBeCloseTo(1, 5)
    expect(sum(a.grid.cols.map((c) => c.weight))).toBeCloseTo(1, 5)
  })
  it('counts all 364 hands at the opening and names the buckets', async () => {
    const a = await at('4h', '')
    expect(sum(a.grid.cells.map((c) => c.hands))).toBe(364)
    expect(a.grid.rows.map((r) => r.label)).toEqual(['High card', 'Pair', 'Straight', 'Flush', 'Straight flush', 'Three of a kind'])
  })
  it('weights a reply by the hands that really get there, not by all hands', async () => {
    const open = await at('4h', '')
    const later = await at('4h', 'c p')
    const check = open.actions.findIndex((x) => x.key === 'c')
    for (let i = 0; i < open.grid.cells.length; i++) {
      const c = open.grid.cells[i]
      const want = c.mix ? (c.weight * c.mix[check]) / open.actions[check].freq : 0
      expect(later.grid.cells[i].weight).toBeCloseTo(want, 4)
    }
  })
  it('opens as the committed answer sheet says, row by row, over all 15 board cards', async () => {
    const sheet = JSON.parse(readFileSync(`${REPO}figures/rung3/answer_sheet.json`, 'utf8')).round_one.p0_open as Record<string, [number, number]>
    const bet = [0, 0, 0, 0, 0, 0], held = [0, 0, 0, 0, 0, 0]
    for (let c = 0; c < 15; c++) {
      const a = (await analyse(s, startHand(c)))!
      const push = a.actions.findIndex((x) => x.key === 'p')
      a.grid.rows.forEach((r, k) => { held[k] += r.weight; bet[k] += r.weight * r.mix![push] })
    }
    ;['high_card', 'pair', 'straight', 'flush', 'straight_flush', 'trips'].forEach((row, k) => expect(bet[k] / held[k], row).toBeCloseTo(sheet[row][1], 2))
  })
  it('gives no analysis where nobody decides', async () => {
    expect(await analyse(s, walk('4h', 'p f'))).toBeNull()
    expect(await analyse(s, walk('4h', 'c c 0 0'))).toBeNull()
  })
  it('answers every decision point in all three strategies without throwing', async () => {
    const lines = new Set<string>()
    for (const c of STRATEGIES) {
      const from = await strategy(c.id)
      const go = async (h: Hand): Promise<void> => {
        const spot = spotOf(h)
        if (spot.kind === 'over') return
        if (spot.kind === 'board2') return go(play(h, '2c'))
        const a = (await analyse(from, h))!
        lines.add(h.moves.join(''))
        if (a.reached) expect(sum(a.actions.map((x) => x.freq))).toBeCloseTo(1, 4)
        else expect(a.actions.every((x) => x.freq === 0)).toBe(true)
        for (const o of spot.options) await go(play(h, o.key))
      }
      await go(startHand('4h'))
    }
    expect(lines.size).toBe(141)
  }, 60_000)
})

describe('the hands in a bucket', () => {
  it.each([['4h', ''], ['4h', 'c c'], ['4h', 'p c 1 0 2c']])('on %s after "%s" they add back up to the bucket', async (board, keys) => {
    const a = await at(board, keys)
    for (const c of a.grid.cells) {
      const hands = handsIn(a, c)
      expect(hands).toHaveLength(c.hands)
      expect(sum(hands.map((h) => h.weight))).toBeCloseTo(c.weight, 5)
      if (c.mix === null) continue
      expect(sum(hands.map((h) => h.share))).toBeCloseTo(1, 4)
      c.mix.forEach((m, k) => expect(sum(hands.map((h) => h.share * (h.mix?.[k] ?? 0)))).toBeCloseTo(m, 4))
    }
  })
  it('folds suit twins into one row without losing weight', async () => {
    const a = await at('4h', '')
    const bucket = a.grid.cells.find((c) => c.hands > 10)!
    const all = handsIn(a, bucket)
    const merged = handsIn(a, bucket, { mergeSuits: true })
    expect(merged.length).toBeLessThan(all.length)
    expect(sum(merged.map((h) => 1 + h.twins.length))).toBe(all.length)
    expect(sum(merged.map((h) => h.weight))).toBeCloseTo(bucket.weight, 5)
    expect(merged[0].mix).toEqual(found(a, merged[0].label).mix)
  })
  it('keeps a merged bucket’s mix true after a draw, when twins can differ', async () => {
    const a = await at('4h', 'p c 1 0 2h')
    for (const c of a.grid.cells) {
      if (!c.mix) continue
      const merged = handsIn(a, c, { mergeSuits: true })
      c.mix.forEach((m, k) => expect(sum(merged.map((h) => h.share * (h.mix?.[k] ?? 0)))).toBeCloseTo(m, 4))
    }
  })
  it('opens a whole row, most betting first', async () => {
    const a = await at('6h', '')
    const flushes = handsIn(a, { row: 3 })
    expect(flushes).toHaveLength(16)
    expect(sum(flushes.map((h) => h.share))).toBeCloseTo(1, 5)
    for (let i = 1; i < flushes.length; i++) expect(flushes[i].mix![0]).toBeLessThanOrEqual(flushes[i - 1].mix![0])
  })
  it('names the real cards at a draw', async () => {
    const a = await at('4h', 'c c')
    const h = found(a, '6c5c3d')
    expect(h.throws!.cards.map((t) => t.card.label).sort()).toEqual(['3d', '5c', '6c'])
    expect(h.throws!.standPat + sum(h.throws!.cards.map((t) => t.freq))).toBeCloseTo(1, 6)
    expect(h.mix![1]).toBeCloseTo(h.throws!.standPat, 6)
  })
  it('after a throw, one row per hand held, with what was thrown kept underneath', async () => {
    const a = await at('4h', 'p c 1 0 2c')
    const h = found(a, '6c5c3d')
    expect(h.byThrown).toHaveLength(10)
    expect(sum(h.byThrown!.map((v) => v.weight))).toBeCloseTo(h.weight, 6)
    const one = lookup(a, '6c5c3d threw 3h')
    expect(one.ok && one.hand.byThrown!.map((v) => v.card.label)).toEqual(['3h'])
  })
})

describe('looking up one hand', () => {
  it('gives the same answer under every relabelling of the suits', async () => {
    const swaps: Record<string, string>[] = [{ c: 'd', d: 'c', h: 'h' }, { c: 'h', d: 'd', h: 'c' }, { c: 'd', d: 'h', h: 'c' }]
    for (const m of swaps) {
      const card = (t: string) => t[0] + m[t[1]]
      for (const [keys, swapped] of [['c c', 'c c'], ['p c 0 0 2c', `p c 0 0 ${card('2c')}`], ['p c 1 0 2c c p', `p c 1 0 ${card('2c')} c p`]]) {
        const a = await at('4h', keys)
        const b = await at(card('4h'), swapped)
        const reached = a.grid.cells.flatMap((c) => handsIn(a, c)).filter((h) => h.reached)
        expect(reached.length).toBeGreaterThan(100)
        // After a throw only the stored rows (hand plus thrown card) must match. The weights need not: the
        // files break the tie between two equal cards (2♣ 2♦ on 4♥) by suit, so one of them goes more often.
        const drew = keys.startsWith('p c 1')
        for (const h of reached) {
          const twin = found(b, h.cards.map((c) => card(c.label)).join(''))
          if (!drew) {
            expect(twin.weight).toBeCloseTo(h.weight, 6)
            twin.mix!.forEach((v, k) => expect(v).toBeCloseTo(h.mix![k], 6))
          }
          expect(h.byThrown?.length ?? 0).toBe(drew ? 10 : 0)
          for (const v of h.byThrown ?? []) {
            const same = twin.byThrown!.find((u) => u.card.label === card(v.card.label))!
            if (v.mix && same.mix) same.mix.forEach((m, k) => expect(m).toBeCloseTo(v.mix![k], 6))
          }
          // Two cards of one rank that a suit swap exchanges are the same throw, so compare by rank.
          const byRank = (r: HandRow, name: (t: string) => string) => r.throws?.cards.map((t) => `${name(t.card.label)[0]} ${t.freq.toFixed(4)}`).sort()
          expect(byRank(twin, (t) => t)).toEqual(byRank(h, card))
        }
      }
    }
  }, 30_000)
  it('reads the usual ways of typing a hand', () => {
    for (const t of ['6c5c3d', '6c 5c 3d', '3D,5C,6C', '6♣5♣3♦', ' 5c-6c-3d ']) {
      const r = parseHand(t)
      expect(r.ok && r.cards.map((c) => c.label), t).toEqual(['6c', '5c', '3d'])
    }
  })
  it('says what is wrong in words a player can act on', async () => {
    const say = (t: string) => { const r = parseHand(t); return r.ok ? 'ok' : r.message }
    expect(say('')).toMatch(/three cards/)
    expect(say('6c5c')).toMatch(/one more card/)
    expect(say('6c')).toMatch(/2 more cards/)
    expect(say('6c5c3d2h')).toMatch(/4 cards/)
    expect(say('Ac5c3d')).toMatch(/A is not in this deck/)
    expect(say('6s5c3d')).toMatch(/diamonds and hearts only/)
    expect(say('6c5x3d')).toMatch(/x is not a suit/)
    expect(say('6c5')).toMatch(/5 needs a suit/)
    expect(say('6c6c3d')).toMatch(/6♣ is in there twice/)
    const r = lookup(await at('4h', ''), '4h5c6c')
    expect(r.ok).toBe(false)
    expect(!r.ok && r.message).toMatch(/4♥ is on the board/)
    const t = lookup(await at('4h', ''), '3h5c6c threw 2c')
    expect(!t.ok && t.message).toMatch(/nothing has been thrown/i)
  })
  it('explains a hand that never gets here by the decision that ruled it out', async () => {
    const open = await at('4h', '')
    const never = open.grid.cells.flatMap((c) => handsIn(open, c)).find((h) => h.mix![1] === 0)!
    const spot = walk('4h', 'c p')
    const h = found(await at('4h', 'c p'), never.label)
    expect(h.reached).toBe(false)
    expect(h.mix).toBeNull()
    expect(await explainMissing(s, spot, never.cards)).toMatchObject({ step: 0, words: expect.stringMatching(/never checks/) })
  })
})
