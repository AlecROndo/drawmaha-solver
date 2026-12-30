import { describe, expect, it } from 'vitest'
import type { Fetcher } from '../../../solver-viz/src/mini/data'
import { createSession } from './session'
import { disk } from './disk'

const open = async (from = '') => {
  const s = createSession({ fetcher: disk, from })
  await s.settled()
  return s
}

describe('a session', () => {
  it('opens on 6♥ with the tabular answer and knows its spot before any data arrives', async () => {
    const s = createSession({ fetcher: disk })
    expect(s.get().spot.headline).toBe('Player 0 to act')
    expect(s.get().analysis).toBeNull()
    expect(s.get().busy).toBe(true)
    await s.settled()
    expect(s.get()).toMatchObject({ busy: false, error: null, strategyId: 'tabular' })
    expect(s.get().analysis!.actions[0].freq).toBeCloseTo(0.27, 2)
  })
  it('keeps the last answer to draw while the next is worked out', async () => {
    const s = await open()
    const first = s.get().analysis
    s.play('c')
    expect(s.get()).toMatchObject({ analysis: null, busy: true })
    expect(s.get().previous).toBe(first)
    await s.settled()
    expect(s.get().analysis!.actor).toBe(1)
  })
  it('shows only the latest spot when moves come faster than answers', async () => {
    const s = await open()
    s.play('c'); s.play('p'); s.play('c')
    await s.settled()
    expect(s.get().analysis!.spot.headline).toBe("Player 0's draw")
    s.goTo(0)
    await s.settled()
    expect(s.get().analysis!.spot.headline).toBe('Player 0 to act')
  })
  it('steps back and over to another strategy without losing the place', async () => {
    const s = await open()
    s.play('c'); s.play('p'); s.back()
    s.selectBucket({ row: 3, col: 3 }); s.find('6c4c3c')
    await s.settled()
    const before = s.get().found
    s.setStrategy('deep-pi')
    await s.settled()
    expect(s.get().hand.cursor).toBe(1)
    expect(s.get().bucket).toEqual({ row: 3, col: 3 })
    expect(s.get().strategy!.grade).toBe('0.136')
    expect(before!.ok && s.get().found!.ok).toBe(true)
    expect(s.get().found).not.toEqual(before)
  })
  it('follows one pinned hand, and lets go with a notice when its card lands on the board', async () => {
    const s = await open()
    s.find('6c4c3c')
    for (const k of ['c', 'c', '0', '0']) s.play(k)
    await s.settled()
    s.play('4c')
    await s.settled()
    expect(s.get().findText).toBe('')
    expect(s.get().notice).toBe('4♣ is on the board now, so 6♣ 4♣ 3♣ was cleared.')
    expect(s.get().analysis!.grid.cols).toHaveLength(7)
  })
  it('drops a cell when the columns change but keeps a whole row', async () => {
    const s = await open('b=6h&m=cc00&cell=3.3')
    s.play('2c')
    expect(s.get().bucket).toBeNull()
    s.back(); s.selectBucket({ row: 3 }); s.play('2c')
    expect(s.get().bucket).toEqual({ row: 3 })
  })
  it('reopens from its own link', async () => {
    const s = await open()
    s.play('c'); s.selectBucket({ row: 3, col: 3 }); s.find('6c4c3c')
    const again = await open(s.toUrl())
    await s.settled()
    expect(again.toUrl()).toBe(s.toUrl())
    expect(again.get().analysis!.actions).toEqual(s.get().analysis!.actions)
  })
  it('reports a failed download and recovers on retry', async () => {
    let down = true
    const flaky: Fetcher = (u) => (down ? Promise.resolve(new Response(null, { status: 503, statusText: 'down' })) : disk(u))
    const s = createSession({ fetcher: flaky })
    await s.settled()
    expect(s.get().error).toMatch(/503/)
    down = false
    s.retry()
    await s.settled()
    expect(s.get()).toMatchObject({ error: null, busy: false })
    expect(s.get().analysis).not.toBeNull()
  })
  it('tells subscribers about every change until they leave', async () => {
    const s = await open()
    let n = 0
    const leave = s.subscribe(() => n++)
    s.play('c')
    expect(n).toBeGreaterThan(0)
    leave()
    const seen = n
    s.back()
    expect(n).toBe(seen)
  })
})
