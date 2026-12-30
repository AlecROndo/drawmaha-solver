import { describe, expect, it } from 'vitest'
import { GONE, REST, STEPS, captionAt, stepAt, storyAt } from './story'

const LAST = STEPS.length - 1
/** the scroll position of a place `d` steps past step `k` */
const at = (k: number, d = 0): number => (k + d) / LAST

describe('the homepage scroll story', () => {
  it('rests on every step: nothing in the scene changes within REST of its middle', () => {
    STEPS.forEach((scene, k) => {
      for (const d of [-REST, -REST / 2, 0, REST / 2, REST]) {
        if (k + d < 0 || k + d > LAST) continue
        const now = storyAt(at(k, d))
        for (const key of ['learned', 'back', 'hush', 'firm'] as const) expect(now[key]).toBeCloseTo(scene[key], 9)
      }
    })
  })

  it('moves all the way through every passage: no dead scroll between two rests', () => {
    for (let k = 0; k < LAST; k++) {
      let before = storyAt(at(k, REST))
      for (let i = 1; i <= 20; i++) {
        const now = storyAt(at(k, REST + (1 - 2 * REST) * i / 20))
        const moved = (['learned', 'back', 'hush', 'firm'] as const).some((key) => Math.abs(now[key] - before[key]) > 1e-6)
        expect(moved, `passage ${k}, part ${i}`).toBe(true)
        before = now
      }
    }
  })

  it('opens on the trained network, rewinds to step 0, and ends trained', () => {
    expect(storyAt(0).learned).toBe(1)
    expect(storyAt(at(1)).learned).toBe(0)
    expect(storyAt(1).learned).toBe(1)
    expect(storyAt(-1)).toEqual(storyAt(0))
    expect(storyAt(2)).toEqual(storyAt(1))
  })

  it('draws no correction before the gradient step, and all of them from it on', () => {
    expect(storyAt(at(0)).back).toBe(0)
    expect(storyAt(at(1)).back).toBe(0)
    for (const k of [2, 3, 4]) expect(storyAt(at(k)).back).toBe(1)
  })

  it('shows one caption at a time: wherever one is visible at all, every other is gone', () => {
    const count = STEPS.length
    for (let i = 0; i <= 2000; i++) {
      const p = i / 2000
      const visible = Array.from({ length: count }, (_, k) => captionAt(p, k, count).seen).filter((s) => s > 0)
      expect(visible.length, `at ${p}`).toBeLessThanOrEqual(1)
    }
  })

  it('never leaves the column empty for more than a tenth of a step', () => {
    expect(1 - 2 * GONE).toBeLessThanOrEqual(0.1)
    expect(GONE).toBeLessThan(0.5)
  })

  it('holds a caption whole and still for its rest, lets it leave upward and arrive from below', () => {
    const count = STEPS.length
    for (const d of [-REST, -REST / 2, 0, REST / 2, REST]) {
      const resting = captionAt(at(2, d), 2, count)
      expect(resting.seen).toBeCloseTo(1, 9)
      expect(resting.shift).toBeCloseTo(0, 9)
    }
    const leaving = captionAt(at(2, 0.35), 2, count), arriving = captionAt(at(2, -0.35), 2, count)
    expect(leaving.shift).toBeLessThan(0)
    expect(arriving.shift).toBeGreaterThan(0)
    expect(leaving.seen).toBeCloseTo(arriving.seen, 9)
    expect(captionAt(at(2, GONE), 2, count).seen).toBe(0)
  })

  it('keeps the last caption once it has arrived', () => {
    const end = captionAt(1, LAST, STEPS.length)
    expect(end.seen).toBe(1)
    expect(end.shift).toBeCloseTo(0, 9)
  })

  it('names the nearest step', () => {
    expect([0, 0.12, 0.13, 0.5, 0.88, 1].map(stepAt)).toEqual([0, 0, 1, 2, 4, 4])
  })
})
