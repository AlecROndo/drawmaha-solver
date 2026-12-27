/**
 * A box that tells its child how big it is. The one-window page gives
 * each drawing a tile whose size follows the window, and an SVG scaled to
 * fit a tile would scale its labels with it (an 11.5 px name at 0.6 is not
 * read); a drawing that is told its box draws itself at that size with its
 * type intact.
 */

import { useLayoutEffect, useRef, useState } from 'react'

/**
 * `ref`: the element to watch.
 * Returns its content box in whole px, null until it has been laid out, and
 * again whenever the window changes it.
 * `Measured` reads it for the drawings, and the shell's stage for the matrix
 * (`Shell.tsx`), which needs only to know whether its rows came out short.
 */
export function useBox(ref: React.RefObject<HTMLElement | null>): { w: number; h: number } | null {
  const [box, setBox] = useState<{ w: number; h: number } | null>(null)
  useLayoutEffect(() => {
    const el = ref.current
    if (!el) return
    const read = (w: number, h: number) => setBox((have) => (have && have.w === w && have.h === h ? have : { w, h }))
    read(Math.floor(el.clientWidth), Math.floor(el.clientHeight))
    const seen = new ResizeObserver(([entry]) => read(Math.floor(entry.contentRect.width), Math.floor(entry.contentRect.height)))
    seen.observe(el)
    return () => seen.disconnect()
  }, [ref])
  return box
}

/**
 * `children`: a function of the box's content width and height in whole px.
 * Returns the box (`.measured`, which the sheet stretches over the room its
 * parent has) with the child drawn inside once the box has been measured,
 * and redrawn when the window changes it. The child is taken out of the
 * box's flow by the sheet, so its size can never feed back into the box's.
 * `Ribbon` and `Plane` wrap their drawings in it when asked to `fill`.
 */
export function Measured({ children }: { children: (w: number, h: number) => React.ReactNode }) {
  const ref = useRef<HTMLDivElement>(null)
  const box = useBox(ref)
  return (
    <div ref={ref} className="measured">
      {box && box.w > 0 && box.h > 0 ? children(box.w, box.h) : null}
    </div>
  )
}
