import { describe, expect, it } from 'vitest'
import { goTo, play, startHand } from './hand'
import { START, readUrl, writeUrl } from './url'

const hand = ['c', 'p', 'c', '1', '0', '2c', 'c'].reduce(play, startHand('6h'))

describe('the page state in the URL', () => {
  it('goes out and comes back the same, undone moves and all', () => {
    const state = { strategyId: 'deep-pi' as const, hand: goTo(hand, 3), bucket: { row: 3, col: 2 }, find: '6c5c3d threw 2d' }
    const text = writeUrl(state)
    expect(text).toBe('v=1&s=deep-pi&b=6h&m=cpc102cc&at=3&cell=3.2&hand=6c5c3d-2d')
    expect(readUrl(text)).toEqual({ state, problems: [] })
    expect(readUrl(`#${text}`).state).toEqual(state)
  })
  it('keeps a whole-row selection apart from a cell', () => {
    expect(readUrl(writeUrl({ ...START, bucket: { row: 3 } })).state.bucket).toEqual({ row: 3 })
  })
  it('is empty-safe: no text gives the first screen', () => {
    expect(readUrl('')).toEqual({ state: START, problems: [] })
    expect(START.hand.board1.label).toBe('6h')
  })
  it('opens a damaged link as far as it makes sense, and says what it dropped', () => {
    const { state, problems } = readUrl('v=1&s=gpt&b=9z&m=cpfp&cell=9.9&hand=6c6c3d&at=77')
    expect(state.strategyId).toBe('tabular')
    expect(state.hand.board1.label).toBe('6h')
    expect(state.hand.moves).toEqual(['c', 'p', 'f'])
    expect(state.bucket).toBeNull()
    expect(state.find).toBe('')
    expect(problems).toHaveLength(6)
  })
})
