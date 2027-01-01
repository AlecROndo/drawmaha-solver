import { useState } from 'react'

import { ReadoutSlot } from './Plot'

/**
 * A figure of the write-up: its chart at up to 760 px, and beside it, never
 * stacked over it, the notes: the figure's number, what it finds, the
 * numbers at the mark being read (the chart writes those in, through
 * `ReadoutSlot`), what was measured and how to read it, and the files every
 * number in it came from. On a phone the notes fall under the chart.
 */
export function Figure({
  n,
  title,
  caption,
  source,
  label,
  children,
}: {
  /** the figure's number in page order; the anchor is `fig-<n>` */
  n: number
  /** the finding, in one line */
  title: React.ReactNode
  /** the run and the measure, and how to read the drawing */
  caption: React.ReactNode
  /** the file or files the numbers come from */
  source: React.ReactNode
  label: string
  children: React.ReactNode
}) {
  const [slot, setSlot] = useState<HTMLElement | null>(null)
  return (
    <figure className="figrow" id={`fig-${n}`} aria-label={label}>
      <ReadoutSlot.Provider value={slot}>
        <div className="figrow-chart">{children}</div>
      </ReadoutSlot.Provider>
      <figcaption>
        <p className="tag">
          Figure <b>{n}</b>
        </p>
        <p className="finding">{title}</p>
        <div className="read-slot" ref={setSlot} />
        <p className="cap">{caption}</p>
        <p className="src">{source}</p>
      </figcaption>
    </figure>
  )
}
