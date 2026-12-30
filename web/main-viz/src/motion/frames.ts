/**
 * When the home figure may draw. It asks for an animation frame only while its element is on screen, the tab is
 * showing and the visitor has not asked for less motion; each of the three is watched for as long as the page is
 * open, so switching reduced motion on stops the movement at once and switching it off starts it again.
 * It knows nothing about what is drawn: `figure.ts` hands it the two things to call.
 */

/** The parts of the browser this needs. The page passes none and gets the real ones; a test passes its own. */
export interface FramesEnv {
  matchMedia(query: string): { readonly matches: boolean; addEventListener(type: 'change', heard: () => void): void; removeEventListener(type: 'change', heard: () => void): void }
  document: { readonly hidden: boolean; addEventListener(type: 'visibilitychange', heard: () => void): void; removeEventListener(type: 'visibilitychange', heard: () => void): void }
  requestAnimationFrame(frame: (now: number) => void): number
  cancelAnimationFrame(id: number): void
  IntersectionObserver: new (heard: (entries: { isIntersecting: boolean }[]) => void) => { observe(el: Element): void; disconnect(): void }
}

export interface Frames {
  /** whether the visitor asks for less motion right now */
  readonly still: boolean
  /** Stops for good: the frame in flight is cancelled and every listener and observer is taken off. */
  stop(): void
}

/** The one query that decides whether anything on the page moves by itself. */
export const REDUCED = '(prefers-reduced-motion: reduce)'

/**
 * In: the element whose being on screen matters, what to call every frame (`frame`, with the frame's time in ms)
 * and what to call once whenever movement is switched off (`still`: draw the picture standing), and the browser.
 * Out: the handle. Nothing is called before this returns except `still`, when the visitor already asks for less motion.
 */
export function createFrames(host: Element, on: { frame(now: number): void; still(): void }, env: FramesEnv = globalThis as unknown as FramesEnv): Frames {
  const motion = env.matchMedia(REDUCED)
  let seen = true, id = 0, stopped = false

  /** Out: whether a frame should be drawn now. */
  const wanted = (): boolean => !stopped && seen && !env.document.hidden && !motion.matches
  /** One frame: ask for the next first (so a frame that throws does not end the movement), then draw. */
  const tick = (now: number): void => { id = wanted() ? env.requestAnimationFrame(tick) : 0; on.frame(now) }
  /** Starts or stops the frames to match what is wanted now. */
  const sync = (): void => {
    if (wanted() === (id !== 0)) return
    if (id) { env.cancelAnimationFrame(id); id = 0 } else id = env.requestAnimationFrame(tick)
  }
  /** The visitor changed their mind about motion: stop and stand still, or start again. */
  const onMotion = (): void => { sync(); if (motion.matches && !stopped) on.still() }

  const watch = new env.IntersectionObserver((entries) => { seen = entries[entries.length - 1].isIntersecting; sync() })
  watch.observe(host)
  env.document.addEventListener('visibilitychange', sync)
  motion.addEventListener('change', onMotion)
  if (motion.matches) on.still()
  sync()

  return {
    get still() { return motion.matches },
    stop() {
      stopped = true
      sync()
      watch.disconnect()
      env.document.removeEventListener('visibilitychange', sync)
      motion.removeEventListener('change', onMotion)
    },
  }
}
