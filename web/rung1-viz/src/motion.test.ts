import { afterEach, expect, test, vi } from 'vitest'
import { fakeReducedMotion, mountHook } from '../../rung0-viz/src/bench/testing'
import { runGrains, type Grains } from './ui/GameTree'
import { branches } from './ui/GameTreeGrains'
import { useExploit } from './ui/useExploit'
import { useSolve } from './ui/useSolve'

afterEach(() => vi.unstubAllGlobals())

/** Counts the animation frames asked for and not cancelled. */
function fakeFrames() {
  const waiting = new Map<number, FrameRequestCallback>()
  let id = 0
  vi.stubGlobal('requestAnimationFrame', (f: FrameRequestCallback) => (waiting.set(++id, f), id))
  vi.stubGlobal('cancelAnimationFrame', (n: number) => waiting.delete(n))
  return waiting
}

test('the tree’s grains stop when reduced motion is switched on and drift again when it is off', () => {
  const frames = fakeFrames()
  const motion = fakeReducedMotion(false)
  const watcher = class {
    observe() {}
    disconnect() {}
  }
  vi.stubGlobal('ResizeObserver', watcher)
  vi.stubGlobal('IntersectionObserver', watcher)
  vi.stubGlobal('document', { hidden: false, addEventListener() {}, removeEventListener() {} })
  const canvas = { clientWidth: 0, getContext: () => null } as unknown as HTMLCanvasElement
  const none = branches().map(() => 0)
  const grains: Grains = { counts: none, target: none, seconds: 0, width: 0, seen: true }

  const stop = runGrains(canvas, grains, true)
  expect(frames.size).toBe(1)
  motion.set(true)
  expect(frames.size).toBe(0)
  motion.set(false)
  expect(frames.size).toBe(1)
  stop()
  expect(frames.size + motion.heard()).toBe(0)
})

test('the solve’s playback stops on the solved state when reduced motion is switched on', async () => {
  const motion = fakeReducedMotion(false)
  const solve = await mountHook(useSolve)
  expect([solve.now.playing, solve.now.index]).toEqual([true, 0])
  await solve.act(() => motion.set(true))
  expect([solve.now.playing, solve.now.index]).toEqual([false, solve.now.last])
  await solve.unmount()
})

test('an exploit run plays back, unless reduced motion is on or comes on: then it stands at its end', async () => {
  const answer = { iterations: [1, 10, 100], locked: {}, ev: [0, 0, 0] }
  vi.stubGlobal('fetch', async () => ({ ok: true, json: async () => answer }))
  const motion = fakeReducedMotion(false)
  const x = await mountHook(useExploit)
  await x.act(() => void x.now.solve(100))
  expect([x.now.playing, x.now.index]).toEqual([true, 0])
  await x.act(() => motion.set(true))
  expect([x.now.playing, x.now.index]).toEqual([false, 2])
  await x.act(() => void x.now.solve(100))
  expect([x.now.playing, x.now.index]).toEqual([false, 2])
  await x.unmount()
})
