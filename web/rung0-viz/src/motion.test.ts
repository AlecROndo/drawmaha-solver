import { afterEach, expect, test, vi } from 'vitest'
import { onReducedMotion, reducedMotion } from './bench/motion'
import { fakeReducedMotion, mountHook } from './bench/testing'
import { useSimulation } from './ui/useSimulation'

afterEach(() => vi.unstubAllGlobals())

test('the setting is read as it stands now, and each switch of it is heard until told to stop', () => {
  const motion = fakeReducedMotion(false)
  const said: boolean[] = []
  const stop = onReducedMotion((on) => said.push(on))
  expect(reducedMotion()).toBe(false)
  motion.set(true)
  expect(reducedMotion()).toBe(true)
  motion.set(false)
  stop()
  motion.set(true)
  expect(said).toEqual([true, false])
})

test('switching reduced motion on pauses the run; Run still starts it, and switching off does not', async () => {
  vi.stubGlobal('requestAnimationFrame', () => 1)
  vi.stubGlobal('cancelAnimationFrame', () => {})
  const motion = fakeReducedMotion(false)
  const sim = await mountHook(useSimulation)
  expect(sim.now.running).toBe(true)
  await sim.act(() => motion.set(true))
  expect(sim.now.running).toBe(false)
  await sim.act(() => motion.set(false))
  expect(sim.now.running).toBe(false)
  await sim.act(() => sim.now.setRunning(true))
  expect(sim.now.running).toBe(true)
  await sim.unmount()
  expect(motion.heard()).toBe(0)
})
