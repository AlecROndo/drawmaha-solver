/** The phone's bottom sheet: the detail panel, opened by a tap on a bucket or "Find a hand"; a drag, the cross, the scrim or Escape closes it. */

export interface SheetView { open(from: HTMLElement): void; /** true if it was open */ close(): boolean; /** true while the sheet is up over the page */ isOpen(): boolean }

/**
 * In: the panel, the scrim behind it, and what to do when it closes. Out: the view. Over 960 px wide
 * the panel is an ordinary column and every call here does nothing, so callers never check the width.
 */
export function createSheet(panel: HTMLElement, scrim: HTMLElement, onClose: () => void): SheetView {
  const phone = matchMedia('(max-width: 959px)')
  let from: HTMLElement | null = null
  /** In: whether the sheet is up. Out: nothing; while it is, everything else on the page is out of reach, which also keeps Tab inside it. */
  const alone = (on: boolean): void => {
    scrim.toggleAttribute('data-open', on)
    for (const el of [...panel.parentElement!.children, document.getElementById('nav')!]) if (el !== panel) el.toggleAttribute('inert', on)
  }
  /** Out: nothing. Gives the panel the sheet's classes on a narrow window and takes them off on a wide one, also when the window is resized. */
  const dress = (): void => {
    panel.classList.toggle('m-sheet', phone.matches)
    if (phone.matches) { panel.dataset.from = 'bottom'; panel.setAttribute('role', 'dialog'); return }
    if (panel.dataset.open !== undefined) alone(false)
    delete panel.dataset.from
    delete panel.dataset.open
    panel.removeAttribute('role')
  }
  phone.addEventListener('change', dress)
  dress()

  /** Out: true if the sheet was open. Sends it away and puts the focus back on what opened it. */
  const close = (): boolean => {
    if (!phone.matches || panel.dataset.open === undefined) return false
    delete panel.dataset.open
    panel.style.translate = ''
    alone(false)
    from?.focus({ preventScroll: true })
    from = null
    onClose()
    return true
  }
  panel.querySelector('.sheet-x')!.addEventListener('click', close)
  scrim.addEventListener('click', close)

  // only the grabber drags; the rest of the sheet keeps its own scrolling
  const grab = panel.querySelector<HTMLElement>('.grab')!
  let y0: number | null = null
  /** In: the end of a drag. Out: nothing; past 72 px the sheet closes, short of that it settles back. */
  const up = (e: PointerEvent): void => {
    if (y0 === null) return
    const far = e.clientY - y0 > 72
    y0 = null
    if (far) close()
    else panel.style.translate = ''
  }
  grab.addEventListener('pointerdown', (e) => { y0 = e.clientY; grab.setPointerCapture(e.pointerId) })
  grab.addEventListener('pointermove', (e) => { if (y0 !== null) panel.style.translate = `0 ${Math.max(0, e.clientY - y0)}px` })
  grab.addEventListener('pointerup', up)
  grab.addEventListener('pointercancel', up)

  return {
    open(trigger) {
      if (!phone.matches || panel.dataset.open !== undefined) return
      from = trigger
      panel.dataset.open = ''
      alone(true)
      panel.tabIndex = -1
      panel.focus({ preventScroll: true })
    },
    close,
    isOpen: () => phone.matches && panel.dataset.open !== undefined,
  }
}
