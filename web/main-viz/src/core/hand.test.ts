import { describe, expect, it } from 'vitest'
import { back, goTo, play, setBoard1, setBoard2, spotOf, startHand, timeline, type Hand } from './hand'

const walk = (board: string, keys: string): Hand => (keys === '' ? [] : keys.split(' ')).reduce(play, startHand(board))
const words = (h: Hand) => spotOf(h).options.map((o) => o.words)

describe('the facts at a spot', () => {
  it('opens with 2 in the pot, 25 behind, nothing to call and Player 0 to act', () => {
    const s = spotOf(startHand('4h'))
    expect(s).toMatchObject({ kind: 'bet', street: 'First bet', pot: 2, stacks: [25, 25], toCall: 0, actor: 0, winner: null })
    expect(s.board.map((c) => c.label)).toEqual(['4h'])
    expect(words(startHand('4h'))).toEqual(['Bet pot · 2', 'Check'])
  })
  it('sizes every action, pushes first: bet 2, raise 8, all-in 23, call 17', () => {
    expect(words(walk('4h', 'p'))).toEqual(['Raise pot · 8', 'Call · 2', 'Fold'])
    expect(spotOf(walk('4h', 'p'))).toMatchObject({ pot: 4, toCall: 2, actor: 1, stacks: [23, 25] })
    expect(words(walk('4h', 'p p'))).toEqual(['All-in · 23', 'Call · 6', 'Fold'])
    expect(words(walk('4h', 'p p p'))).toEqual(['Call · 17', 'Fold'])
    expect(spotOf(walk('4h', 'p p p')).options[0].allIn).toBe(true)
    const raise = spotOf(walk('4h', 'p p')).options[0]
    expect([raise.chips, raise.to]).toEqual([23, 25])
  })
  it('walks both draws, asks for the second card, then opens round 2', () => {
    const draw = walk('4h', 'c c')
    expect(spotOf(draw)).toMatchObject({ kind: 'draw', street: 'Draw', actor: 0 })
    expect(words(draw)).toEqual(['Draw one', 'Stand pat'])
    const owed = walk('4h', 'c c 0 1')
    expect(spotOf(owed)).toMatchObject({ kind: 'board2', actor: null, options: [] })
    expect(spotOf(owed).openCards).toHaveLength(14)
    expect(spotOf(play(owed, '2c'))).toMatchObject({ kind: 'bet', street: 'Second bet', actor: 0, pot: 2 })
  })
  it('names how the hand ended', () => {
    expect(spotOf(walk('4h', 'p f'))).toMatchObject({ kind: 'over', endedBy: 'fold', winner: 0, actor: null })
    expect(spotOf(walk('4h', 'c c 0 0 2c c c'))).toMatchObject({ kind: 'over', endedBy: 'showdown', winner: null })
    // All-in before the draw: the draws and the second card still come, then a showdown with no second bet.
    expect(spotOf(walk('4h', 'p p p c 0 0 2c'))).toMatchObject({ kind: 'over', endedBy: 'showdown', pot: 52 })
  })
  it('says where the hand stands in a sentence', () => {
    const say = (keys: string) => { const s = spotOf(walk('4h', keys)); return `${s.headline} · ${s.detail}` }
    expect(say('')).toBe('Player 0 to act · first to bet')
    expect(say('c')).toBe('Player 1 to act · checked to')
    expect(say('c p')).toBe('Player 0 to act · facing a bet, 2 to call')
    expect(say('p p')).toBe('Player 0 to act · facing a raise, 6 to call')
    expect(say('p p p')).toBe('Player 1 to act · facing an all-in, 17 to call')
    expect(say('c c')).toBe("Player 0's draw · swap one card or keep all three")
    expect(say('p f')).toBe('Hand over · Player 1 folded')
  })
  it('refuses a move that is not on offer, saying what is', () => {
    expect(() => play(startHand('4h'), 'f')).toThrow(/"f".*p, c/)
    expect(() => play(walk('4h', 'c c 0 0'), '4h')).toThrow(/4h is already on the board/)
    expect(() => play(walk('4h', 'p f'), 'c')).toThrow(/over/)
  })
})

describe('going back', () => {
  const full = walk('4h', 'c p c 1 0 2c c p')
  it('back undoes one move and lands on exactly the spot it was played from', () => {
    let h = full
    for (let n = full.moves.length - 1; n >= 0; n--) {
      h = back(h)
      expect(spotOf(h)).toEqual(spotOf(walk('4h', full.moves.slice(0, n).join(' '))))
    }
    expect(back(h)).toBe(h)
  })
  it('keeps the undone moves, and drops them only when a different move is played', () => {
    const h = goTo(full, 2)
    expect(spotOf(h)).toMatchObject({ actor: 0, toCall: 2 })
    expect(spotOf(goTo(h, full.moves.length))).toEqual(spotOf(full))
    expect(play(h, 'c').moves).toEqual(full.moves)
    expect(play(h, 'p').moves).toEqual(['c', 'p', 'p'])
  })
  it('refuses a jump outside the hand', () => {
    expect(() => goTo(full, 9)).toThrow(/0 to 8/)
  })
  it('lists every step with its words, its spot and whether it has been played', () => {
    const t = timeline(goTo(full, 2))
    expect(t.map((s) => s.words)).toEqual(['Checked', 'Bet 2', 'Called 2', 'Drew one', 'Stood pat', 'Dealt 2♣', 'Checked', 'Bet 6'])
    expect(t.map((s) => s.played)).toEqual([true, true, false, false, false, false, false, false])
    expect(t.map((s) => s.actor)).toEqual([0, 1, 0, 0, 1, null, 0, 1])
    expect(t[1]).toMatchObject({ before: 1, after: 2, potAfter: 4 })
    expect(t[1].spot.options.map((o) => o.key)).toEqual(['p', 'c'])
  })
})

describe('changing a board card', () => {
  const h = walk('4h', 'c c 0 0 2c p')
  it('swaps either card and keeps the action', () => {
    expect(setBoard1(h, '6d').moves).toEqual(h.moves)
    expect(spotOf(setBoard2(h, '3d')).board.map((c) => c.label)).toEqual(['4h', '3d'])
    expect(setBoard2(h, '3d').moves).toEqual(['c', 'c', '0', '0', '3d', 'p'])
  })
  it('cuts the hand back when the new first card is the old second card', () => {
    const cut = setBoard1(h, '2c')
    expect(cut.moves).toEqual(['c', 'c', '0', '0'])
    expect(spotOf(cut).kind).toBe('board2')
  })
  it('will not put one card on the board twice, or a second card before it is due', () => {
    expect(() => setBoard2(h, '4h')).toThrow(/already on the board/)
    expect(() => setBoard2(startHand('4h'), '2c')).toThrow(/not due/)
  })
})
