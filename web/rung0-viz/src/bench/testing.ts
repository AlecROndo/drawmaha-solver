/** What the three apps' tests stand in for a browser with. No page imports it. */
import { act, createElement } from 'react'
import { createRoot } from 'react-dom/client'
import { vi } from 'vitest'

type Ear = (e: { matches: boolean }) => void

/** Stubs `matchMedia` with a reduced-motion setting the test can switch while something runs. */
export function fakeReducedMotion(on: boolean) {
  const ears = new Set<Ear>()
  vi.stubGlobal('matchMedia', () => ({
    get matches() {
      return on
    },
    addEventListener: (_: string, ear: Ear) => ears.add(ear),
    removeEventListener: (_: string, ear: Ear) => ears.delete(ear),
  }))
  return {
    /** how many listeners are left */
    heard: () => ears.size,
    set(next: boolean) {
      on = next
      ears.forEach((ear) => ear({ matches: on }))
    },
  }
}

/**
 * Runs a hook with its effects, in a component that draws nothing, so the few
 * stubs below are all the DOM React asks for. `now` is the hook's last answer.
 */
export async function mountHook<T>(hook: () => T) {
  const deaf = { addEventListener() {}, removeEventListener() {} }
  const document = { ...deaf, nodeType: 9, activeElement: null }
  vi.stubGlobal('IS_REACT_ACT_ENVIRONMENT', true)
  vi.stubGlobal('document', document)
  vi.stubGlobal('window', { ...deaf, document, HTMLIFrameElement: class {} })
  const box = { ...deaf, nodeType: 1, nodeName: 'DIV', tagName: 'DIV', ownerDocument: document }
  const root = createRoot(box as unknown as HTMLElement)
  const held = {} as { now: T }
  const Probe = () => {
    held.now = hook()
    return null
  }
  await act(async () => root.render(createElement(Probe)))
  return {
    get now() {
      return held.now
    },
    act: (does: () => void) => act(async () => does()),
    unmount: () => act(async () => root.unmount()),
  }
}
