import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

import { dealHand, holeOf, phaseOf, playAct, spotOf, freshSession, type Deal, type Hand, type Session } from './play'
import { THROWS } from './minidraw'
import { didOf, drewOf, endWords, glyphs, rollWords, seatCards, turnOf, verdictLines } from './table'

const deals = JSON.parse(readFileSync(new URL('../public/deals/pack-00.json', import.meta.url), 'utf8')) as Deal[]

/** A repeatable stream of uniform draws. */
function seeded(seed: number): () => number {
  let s = seed
  return () => (s = (s * 16807) % 2147483647) / 2147483647
}

/** Plays whole hands from both seats, taking a random legal action each time, and calls `see` at every stop. */
function playMany(hands: number, see: (h: Hand) => void): void {
  const uniform = seeded(7)
  for (let k = 0; k < hands; k++) {
    let s: Session = { ...freshSession([]), hand: dealHand(deals[k % deals.length], (k % 2) as 0 | 1, uniform) }
    see(s.hand!)
    while (phaseOf(s.hand!) !== 'over') {
      const { legal } = spotOf(s.hand!)
      s = playAct(s, legal[Math.floor(uniform() * legal.length)], uniform)
      see(s.hand!)
    }
  }
}

describe('seatCards', () => {
  it('holds the same cards as the rules say, for every throw', () => {
    for (const deal of deals.slice(0, 20)) for (const a of THROWS) for (const b of THROWS) for (const seat of [0, 1] as const) {
      expect([...seatCards(deal, seat, [a, b])].sort((x, y) => x - y)).toEqual(holeOf(deal, seat, [a, b]))
    }
  })
  it('changes only the thrown card, so the other two stay where they are', () => {
    const deal = deals[0]
    const before = seatCards(deal, 0, [null, null])
    const after = seatCards(deal, 0, ['m', null])
    expect([after[0], after[2]]).toEqual([before[0], before[2]])
    expect(after[1]).not.toBe(before[1])
  })
})

describe('turnOf', () => {
  it('always names the turn and what it answers, over whole hands from both seats', () => {
    const seen = new Set<string>()
    playMany(200, (h) => {
      const { who, say } = turnOf(h)
      expect(who).not.toBe('')
      expect(say).not.toBe('')
      seen.add(say.replace(/ [\d.]+$/, ''))
    })
    for (const say of ['first to act', 'the solver bets', 'the solver checks', 'throw one, or stand pat', 'the solver folded', 'you folded', 'showdown']) expect(seen).toContain(say)
  })
  it('says who won and how much', () => {
    playMany(60, (h) => {
      if (h.result === null) return
      expect(turnOf(h).who).toMatch(h.result > 0 ? /^You win / : h.result < 0 ? /^The solver wins / : /^A push$/)
    })
  })
})

describe('what stands beside a seat', () => {
  it('drops the last round\'s bet when the next round opens, and keeps the draw', () => {
    playMany(120, (h) => {
      if (phaseOf(h) !== 'round2') return
      expect(drewOf(h.rows, 0)).toMatch(/drew one|stood pat/)
      expect(drewOf(h.rows, 1)).toMatch(/drew one|stood pat/)
      if (h.l2 === '') expect([didOf(h, 0), didOf(h, 1)]).toEqual(['', ''])
    })
  })
  it('speaks of the solver in the present and of you in the past', () => {
    const say = new Set<string>()
    playMany(120, (h) => say.add(didOf(h, h.humanSeat)).add(didOf(h, (1 - h.humanSeat) as 0 | 1)))
    expect(say).toContain('checked')
    expect(say).toContain('checks')
    expect(say).toContain('bets 2')
  })
})

describe('the settled hand', () => {
  it('splits into the cards held, the halves and the verdict', () => {
    playMany(60, (h) => {
      const last = h.rows.at(-1)
      if (last?.kind !== 'result') return
      const { verdict, lines } = verdictLines(last.text)
      expect(verdict).toMatch(/win|push/)
      expect(lines).toHaveLength(h.l2 === null || h.l2.endsWith('f') ? 2 : 4)
    })
  })
})

describe('the line under the table', () => {
  it('says which rolls take which action, for every kind of spot', () => {
    const seen = new Set<string>()
    playMany(200, (h) => { if (h.result === null) seen.add(rollWords(h)) })
    expect([...seen].sort()).toEqual([
      'low rolls bet, high rolls check',
      'low rolls call, high rolls fold',
      'low rolls raise, high rolls fold',
      'low rolls stand pat, high rolls throw a card',
    ])
  })
  it('says who took each half at a showdown, and whose chips a fold gave up', () => {
    playMany(120, (h) => {
      if (h.result === null) return
      const folded = turnOf(h).say.endsWith('folded')
      if (folded) expect(endWords(h)).toBe(h.result > 0 ? 'No showdown: you win what the solver had put in.' : 'No showdown: the solver wins what you had put in.')
      else expect(endWords(h)).toMatch(/^Inner half \(three in hand\): (you|the solver|split), .+\. Outer half \(two in hand, two on the board\): (you|the solver|split), .+\.$/)
    })
  })
})

it('glyphs writes the suits of cards and nothing else', () => {
  expect(glyphs('throw 6c, drew 5h')).toBe('throw 6♣, drew 5♥')
  expect(glyphs('raise 3 chips')).toBe('raise 3 chips')
})

