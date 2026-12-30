/** The reader's reduced-motion setting, as it is now and as it changes while the page is open. */

const setting = () => (typeof matchMedia === 'function' ? matchMedia('(prefers-reduced-motion: reduce)') : null)

/** Whether the reader asks for less motion at this moment. */
export const reducedMotion = (): boolean => setting()?.matches ?? false

/** Calls `then` each time the setting is switched, with whether it is now on. Returns the way to stop listening. */
export function onReducedMotion(then: (on: boolean) => void): () => void {
  const query = setting()
  const heard = (e: { matches: boolean }) => then(e.matches)
  query?.addEventListener('change', heard)
  return () => query?.removeEventListener('change', heard)
}
