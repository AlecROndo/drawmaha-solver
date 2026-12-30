/** The numbers a reader sees at the solver page's main spots, worked out from the exports in separate Python. A page showing anything else is wrong. */
import { beforeAll, describe, expect, it } from 'vitest'
import { analyse, handsIn, type Analysis } from './analyse'
import { play, spotOf, startHand } from './hand'
import { percents } from './labels'
import { explainMissing, lookup } from './lookup'
import { strategyMenu, type Strategy } from './strategy'
import { disk, strategy } from './disk'

let s: Strategy
beforeAll(async () => { s = await strategy() })
const hand = (keys: string) => keys.split(' ').filter(Boolean).reduce(play, startHand('6h'))
const at = async (keys: string): Promise<Analysis> => (await analyse(s, hand(keys)))!
const overall = (a: Analysis) => percents(a.actions.map((x) => x.freq))
const row = (a: Analysis, r: number) => percents(a.grid.rows[r].mix!)
const find = (a: Analysis, text: string) => { const r = lookup(a, text); if (!r.ok) throw new Error(r.message); return r.hand }

describe('first screen, 6♥', () => {
  it('Bet pot 27%, Check 73%, pot 2', async () => {
    const a = await at('')
    expect(a.actions.map((x) => x.name)).toEqual(['Bet pot', 'Check'])
    expect(overall(a)).toEqual([27, 73])
    expect(a.spot.pot).toBe(2)
  })
  it('row bets: high card 37, pair 20, straight 21, flush 36, straight flush 30, three of a kind 14', async () => {
    const a = await at('')
    expect([0, 1, 2, 3, 4, 5].map((r) => row(a, r)[0])).toEqual([37, 20, 21, 36, 30, 14])
  })
  it('row shares and hand counts', async () => {
    const a = await at('')
    const hands = [0, 1, 2, 3, 4, 5].map((r) => a.grid.cells.filter((c) => c.row === r).reduce((n, c) => n + c.hands, 0))
    expect(hands.slice(3)).toEqual([16, 8, 4])
    ;[35, 40, 18, 4.4, 2.2, 1.1].forEach((v, r) => expect(Math.abs(a.grid.rows[r].weight * 100 - v)).toBeLessThan(0.6))
  })
  it('18 of 30 buckets possible, 11 holding 3% or more, the largest high card × pairs the board with 80 hands', async () => {
    const { cells } = (await at('')).grid
    expect(cells.filter((c) => c.hands > 0)).toHaveLength(18)
    expect(cells.filter((c) => c.weight >= 0.03)).toHaveLength(11)
    const top = [...cells].sort((x, y) => y.weight - x.weight)[0]
    expect([top.row, top.col, top.hands, Math.round(top.weight * 100)]).toEqual([0, 3, 80, 22])
    expect(Math.min(...cells.filter((c) => c.hands > 0).map((c) => c.hands))).toBe(2)
  })
  it('hands with a 6 bet 43 to 62% by bucket; without one 0 to 17%, but for one two-hand bucket at 34%', async () => {
    const live = (await at('')).grid.cells.filter((c) => c.hands > 0)
    const bets = (own: boolean) => live.filter((c) => c.col >= 3 === own).map((c) => ({ bet: Math.round(c.mix![0] * 100), hands: c.hands }))
    for (const c of bets(true)) { expect(c.bet).toBeGreaterThanOrEqual(43); expect(c.bet).toBeLessThanOrEqual(62) }
    const over = bets(false).filter((c) => c.bet > 17)
    expect(over).toEqual([{ bet: 34, hands: 2 }])
  })
})

describe('check, then bet', () => {
  it('Player 1 after a check: Bet pot 47%, Check 53%', async () => {
    const a = await at('c')
    expect(a.spot.headline).toBe('Player 1 to act')
    expect(overall(a)).toEqual([47, 53])
  })
  it('Player 0 facing the bet: raise 14.5, call 28.7, fold 56.8, pot 4', async () => {
    const a = await at('c p')
    expect(a.spot).toMatchObject({ headline: 'Player 0 to act', pot: 4, toCall: 2 })
    expect(a.actions.map((x) => (x.freq * 100).toFixed(1))).toEqual(['14.5', '28.7', '56.8'])
    expect(overall(a)).toEqual([14, 29, 57])
  })
  it('the flush row there: raise 56, call 25, fold 20 when each is rounded alone', async () => {
    expect((await at('c p')).grid.rows[3].mix!.map((m) => Math.round(m * 100))).toEqual([56, 25, 20])
    expect(row(await at('c p'), 3)).toEqual([56, 25, 19])
  })
})

describe('one exact hand', () => {
  it.each([['6c4c3c', [69, 31]], ['3c 4c 6c', [69, 31]], ['6d4d3d', [69, 31]], ['5h3h2h', [0, 100]], ['6d5d4c', [59, 41]]])('%s', async (text, want) => {
    expect(percents(find(await at(''), text).mix!)).toEqual(want)
  })
  it('says why 6h5h4h and AsKsQs cannot be looked up', async () => {
    const a = await at('')
    expect(lookup(a, '6h 5h 4h')).toMatchObject({ ok: false, message: '6♥ is on the board.' })
    expect(lookup(a, 'As Ks Qs')).toMatchObject({ ok: false, message: 'A is not in this deck. Ranks run from 2 to 6.' })
  })
})

describe('the draw', () => {
  it('Draw one 83%, Stand pat 17%, two options only', async () => {
    const a = await at('c c')
    expect(a.spot.headline).toBe("Player 0's draw")
    expect(a.actions.map((x) => x.name)).toEqual(['Draw one', 'Stand pat'])
    expect(overall(a)).toEqual([83, 17])
  })
  it('6♣ 6♦ 2♥ throws the 2♥ 68% and stands pat 32%', async () => {
    const h = find(await at('c c'), '6c6d2h')
    expect(Math.round(h.throws!.cards.find((t) => t.card.label === '2h')!.freq * 100)).toBe(68)
    expect(Math.round(h.throws!.standPat * 100)).toBe(32)
  })
  it('4♣ 4♦ 2♥ after check, bet, call never gets here; its even split is kept apart from real mixes', async () => {
    const h = find(await at('c p c'), '4c4d2h')
    expect(h).toMatchObject({ reached: false, mix: null, throws: null, weight: 0 })
    expect(h.stored!.map((v) => Math.round(v * 100))).toEqual([75, 25]) // the stored 25/25/25/25
    expect(await explainMissing(s, hand('c p c'), h.cards)).not.toBeNull()
  })
  it('a bucket that can happen but is never reached is not an impossible one', async () => {
    const { cells } = (await at('p p')).grid
    expect(cells.filter((c) => c.hands === 0)).toHaveLength(12)
    for (const c of cells) if (c.hands > 0 && c.weight === 0) expect(c.mix).toBeNull()
  })
  it('the second card is picked from 14, and brings seven columns with their own title', async () => {
    expect(spotOf(hand('c c 1 1')).openCards).toHaveLength(14)
    const a = await at('c c 1 1 2c')
    expect(a.grid.cols.map((c) => c.label)).toEqual(['High card', 'Pair', 'Straight', 'Two pair', 'Three of a kind', 'Flush', 'Straight flush'])
    expect(a.grid.colTitle).toBe('Best two cards + the board')
  })
})

describe('the flush × pairs the board bucket', () => {
  it('10 hands, 2.7% of the range, betting 52%, listed as 5 lines of twins', async () => {
    const a = await at('')
    const c = a.grid.cells.find((x) => x.row === 3 && x.col === 3)!
    expect([c.hands, (c.weight * 100).toFixed(1), percents(c.mix!)[0]]).toEqual([10, '2.7', 52])
    expect(handsIn(a, c, { mergeSuits: true }).map((h) => h.twins.length)).toEqual([1, 1, 1, 1, 1])
  })
  it('the 80-hand bucket becomes about 40 lines', async () => {
    expect(handsIn(await at(''), { row: 0, col: 3 }, { mergeSuits: true })).toHaveLength(40)
  })
})

describe('numbers on screen', () => {
  it('a mix always prints as whole percentages that sum to 100', () => {
    expect(percents([1 / 3, 1 / 3, 1 / 3])).toEqual([34, 33, 33])
    expect(percents([0.145, 0.287, 0.568])).toEqual([14, 29, 57])
  })
  it('the strategy menu reads its three grades from the manifests', async () => {
    expect((await strategyMenu({ fetcher: disk })).map((m) => [m.id, m.grade])).toEqual([['tabular', '0.0613'], ['deep-exact', '0.108'], ['deep-pi', '0.136']])
  })
})
