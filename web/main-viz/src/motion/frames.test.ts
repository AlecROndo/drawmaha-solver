import { describe, expect, it } from 'vitest'
import { createFrames, REDUCED, type FramesEnv } from './frames'

/**
 * A browser small enough to hold in a test: a reduced-motion query, a tab that can hide, an element that can
 * scroll away, and animation frames that run only when the test says so. `attached` counts every listener and
 * observer still on; `waiting` the frames asked for and not yet run.
 */
function fakePage(reduced = false) {
  const heard = { motion: new Set<() => void>(), tab: new Set<() => void>() }
  const frames = new Map<number, (now: number) => void>()
  const observers: { tell: (entries: { isIntersecting: boolean }[]) => void; on: boolean }[] = []
  const queries: string[] = []
  let hidden = false, id = 0, now = 1000
  const env: FramesEnv = {
    matchMedia: (query) => { queries.push(query); return { get matches() { return reduced }, addEventListener: (_t, f) => { heard.motion.add(f) }, removeEventListener: (_t, f) => { heard.motion.delete(f) } } },
    document: { get hidden() { return hidden }, addEventListener: (_t, f) => { heard.tab.add(f) }, removeEventListener: (_t, f) => { heard.tab.delete(f) } },
    requestAnimationFrame: (f) => { frames.set(++id, f); return id },
    cancelAnimationFrame: (n) => { frames.delete(n) },
    IntersectionObserver: class { on = false; tell; constructor(tell: (entries: { isIntersecting: boolean }[]) => void) { this.tell = tell; observers.push(this) } observe() { this.on = true } disconnect() { this.on = false } },
  }
  return {
    env, queries,
    /** runs every frame waiting now (not the ones they ask for) and returns how many ran */
    run: () => { const due = [...frames]; frames.clear(); now += 16; due.forEach(([, f]) => f(now)); return due.length },
    waiting: () => frames.size,
    reduce: (on: boolean) => { reduced = on; [...heard.motion].forEach((f) => f()) },
    hide: (on: boolean) => { hidden = on; [...heard.tab].forEach((f) => f()) },
    scroll: (onScreen: boolean) => observers.filter((o) => o.on).forEach((o) => o.tell([{ isIntersecting: onScreen }])),
    attached: () => heard.motion.size + heard.tab.size + observers.filter((o) => o.on).length,
  }
}

/** Mounts the frames on a fake page and counts what they call. */
function mount(reduced = false) {
  const page = fakePage(reduced), drawn = { frames: 0, stills: 0 }
  const frames = createFrames({} as Element, { frame: () => { drawn.frames++ }, still: () => { drawn.stills++ } }, page.env)
  return { page, drawn, frames }
}

describe('when the home figure draws', () => {
  it('draws frame after frame while it is on screen, the tab shows and motion is wanted', () => {
    const { page, drawn } = mount()
    for (let i = 0; i < 5; i++) expect(page.run()).toBe(1)
    expect(drawn).toEqual({ frames: 5, stills: 0 })
    expect(page.waiting()).toBe(1)
  })

  it('reads the one reduced-motion query', () => {
    const { page } = mount()
    expect(page.queries).toEqual([REDUCED])
    expect(REDUCED).toBe('(prefers-reduced-motion: reduce)')
  })

  it('under reduced motion asks for no frame and draws the standing picture once', () => {
    const { page, drawn, frames } = mount(true)
    expect(frames.still).toBe(true)
    expect(page.waiting()).toBe(0)
    expect(drawn).toEqual({ frames: 0, stills: 1 })
  })

  it('obeys reduced motion switched while the page is open, both ways', () => {
    const { page, drawn, frames } = mount()
    page.run(); page.run()
    page.reduce(true)
    expect(frames.still).toBe(true)
    expect(page.waiting()).toBe(0)
    expect(drawn).toEqual({ frames: 2, stills: 1 })
    expect(page.run()).toBe(0)
    page.reduce(false)
    expect(frames.still).toBe(false)
    expect(page.waiting()).toBe(1)
    page.run(); page.run()
    expect(drawn).toEqual({ frames: 4, stills: 1 })
  })

  it.each([
    ['a hidden tab', (p: ReturnType<typeof fakePage>) => p.hide(true), (p: ReturnType<typeof fakePage>) => p.hide(false)],
    ['a figure scrolled off screen', (p: ReturnType<typeof fakePage>) => p.scroll(false), (p: ReturnType<typeof fakePage>) => p.scroll(true)],
  ])('draws no frame in %s, and starts again on the way back', (_name, away, back) => {
    const { page, drawn } = mount()
    page.run()
    away(page)
    expect(page.waiting()).toBe(0)
    expect(page.run()).toBe(0)
    expect(drawn.frames).toBe(1)
    back(page)
    expect(page.waiting()).toBe(1)
    page.run()
    expect(drawn.frames).toBe(2)
  })

  it('never has two frames waiting, whatever is switched and however often', () => {
    const { page } = mount()
    page.hide(true); page.hide(false); page.scroll(true); page.reduce(true); page.reduce(false); page.scroll(false); page.scroll(true); page.hide(false)
    expect(page.waiting()).toBe(1)
    page.run()
    expect(page.waiting()).toBe(1)
  })

  it('a frame that leaves the screen while it is being drawn asks for no other', () => {
    const page = fakePage(), drawn = { frames: 0 }
    createFrames({} as Element, { frame: () => { drawn.frames++; page.scroll(false) }, still: () => {} }, page.env)
    page.run()
    expect(page.waiting()).toBe(0)
  })

  it('the teardown leaves nothing running and nothing attached, and nothing can start a frame afterwards', () => {
    const { page, drawn, frames } = mount()
    page.run()
    expect(page.attached()).toBe(3)
    frames.stop()
    expect(page.waiting()).toBe(0)
    expect(page.attached()).toBe(0)
    page.hide(true); page.hide(false); page.scroll(true); page.reduce(true); page.reduce(false)
    expect(page.waiting()).toBe(0)
    expect(drawn).toEqual({ frames: 1, stills: 0 })
  })

  it('a teardown under reduced motion takes its listeners off too', () => {
    const { page, frames } = mount(true)
    frames.stop()
    expect(page.attached()).toBe(0)
  })
})
