import { describe, expect, it } from 'vitest'
import { BACK, ON, REST, SCENE_KEYS, STEPS, captionAt, stepAt, stepFor, storyAt } from './story'

const LAST = STEPS.length - 1
/** the scroll position of a place `d` steps past step `k` */
const at = (k: number, d = 0): number => (k + d) / LAST

describe('the homepage scroll story', () => {
  it('rests on every step: nothing in the scene changes within REST of its middle', () => {
    STEPS.forEach((scene, k) => {
      for (const d of [-REST, -REST / 2, 0, REST / 2, REST]) {
        if (k + d < 0 || k + d > LAST) continue
        const now = storyAt(at(k, d))
        for (const key of SCENE_KEYS) expect(now[key]).toBeCloseTo(scene[key], 9)
      }
    })
  })

  it('moves all the way through every passage: no dead scroll between two rests', () => {
    for (let k = 0; k < LAST; k++) {
      let before = storyAt(at(k, REST))
      for (let i = 1; i <= 20; i++) {
        const now = storyAt(at(k, REST + (1 - 2 * REST) * i / 20))
        const moved = SCENE_KEYS.some((key) => Math.abs(now[key] - before[key]) > 1e-6)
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
    for (const k of [2, 3, 4, 5]) expect(storyAt(at(k)).back).toBe(1)
  })

  it('steps the drawing back only for the real grades, with the network left as it was', () => {
    for (const k of [0, 1, 2, 3, 4]) expect(storyAt(at(k)).aside).toBe(0)
    expect(storyAt(1)).toEqual({ ...storyAt(at(4)), aside: 1 })
  })

  it('always leaves a caption to read, and never more than the old one and the new', () => {
    const count = STEPS.length
    for (let i = 0; i <= 2000; i++) {
      const p = i / 2000
      const seen = Array.from({ length: count }, (_, k) => captionAt(p, k, count).seen)
      expect(Math.max(...seen), `at ${p}`).toBeGreaterThan(0.6)
      expect(seen.filter((s) => s > 0).length, `at ${p}`).toBeLessThanOrEqual(2)
    }
  })

  it('keeps the old caption and the new one a whole way apart, so they cannot touch', () => {
    const count = STEPS.length
    for (let k = 0; k < LAST; k++) for (let i = 0; i <= 50; i++) {
      const p = at(k, i / 50)
      expect(captionAt(p, k + 1, count).shift - captionAt(p, k, count).shift).toBeCloseTo(1, 9)
    }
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
    expect(captionAt(at(2, 1 - REST), 2, count).seen).toBe(0)
    expect(captionAt(at(2, REST - 1), 2, count).seen).toBe(0)
  })

  it('keeps the last caption once it has arrived', () => {
    const end = captionAt(1, LAST, STEPS.length)
    expect(end.seen).toBe(1)
    expect(end.shift).toBeCloseTo(0, 9)
  })

  it('turns over once per step going down, and once per step going up', () => {
    let step = 0
    const down: number[] = [], up: number[] = []
    for (let i = 0; i <= 5000; i++) { const next = stepFor(i / 5000, step); if (next !== step) down.push(next); step = next }
    for (let i = 5000; i >= 0; i--) { const next = stepFor(i / 5000, step); if (next !== step) up.push(next); step = next }
    expect(down).toEqual([1, 2, 3, 4, 5])
    expect(up).toEqual([4, 3, 2, 1, 0])
  })

  it('does not flicker for a scroll resting on the line, and lands a jump on its step from either side', () => {
    const line = at(2, (ON + BACK) / 2)
    expect(stepFor(line, 2)).toBe(2)
    expect(stepFor(line, 3)).toBe(3)
    for (let k = 0; k <= LAST; k++) for (const d of [-0.15, 0, 0.15]) for (const from of [0, LAST]) {
      if (k + d >= 0 && k + d <= LAST) expect(stepFor(at(k, d), from)).toBe(k)
    }
  })

  it('names the nearest step', () => {
    expect([0, 0.09, 0.11, 0.4, 0.89, 0.91, 1].map(stepAt)).toEqual([0, 0, 1, 2, 4, 5, 5])
  })
})
