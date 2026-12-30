/**
 * The write-up's one chart language, as parts: an L of two hairlines with a
 * registration cross at its far ends, mono ticks at a few places, 1.5 px
 * lines named where they end, 8 px bars with their value written after them.
 * A chart is a `Plot` (the title line, the svg at its real width, the arrow
 * keys) with these parts inside, and a `Readout` that lands in the margin
 * beside it. Classes are in `writeup.css`.
 */

import { createContext, useContext, useLayoutEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'

import { type Ink, type Tick, barScale, columnEdges, keepTicks, labelPad, step } from './chart'
import { stackLabels } from './scales'

/** The place in a figure's margin its chart writes a readout to (`Figure.tsx` provides it). */
export const ReadoutSlot = createContext<HTMLElement | null>(null)

/** Whether the chart has yet to come into view; its lines and bars wait for it. */
const Waiting = createContext(false)

/** The plot's four edges in pixels. */
export interface Box {
  l: number
  t: number
  r: number
  b: number
}

/** Which mark of `n` is read out, and how to move it. */
export function usePick(n: number, first = n - 1) {
  const [at, set] = useState(first)
  return { at, set, n }
}
export type Pick = ReturnType<typeof usePick>

/**
 * The frame every chart shares. In: `measure`, the title line's subject and
 * unit; `better`, which way is better, if either is; `more`, anything else the
 * line says; `label`, the picture in words; `h`, its height, or a function of
 * its width; `pick`, for a chart whose marks can be read out. `children` draws
 * at the width the chart really has, so type is 12 px on every screen.
 */
export function Plot({
  measure,
  better,
  more,
  label,
  h,
  pick,
  children,
}: {
  measure: string
  better?: 'lower' | 'higher'
  more?: string
  label: string
  h: number | ((w: number) => number)
  pick?: Pick
  children: (w: number) => React.ReactNode
}) {
  const host = useRef<HTMLDivElement>(null)
  const [w, setW] = useState(760)
  const [waiting, setWaiting] = useState(false)

  useLayoutEffect(() => {
    const el = host.current!
    // never narrower than a small phone leaves: a page still laying itself out can report nothing
    const measured = () => setW(Math.max(280, Math.round(el.clientWidth)))
    measured()
    const sized = new ResizeObserver(measured)
    sized.observe(el)
    return () => sized.disconnect()
  }, [])

  // The lines draw once, when the chart first comes into view. Without the
  // observer, or under reduced motion, they are simply there.
  useLayoutEffect(() => {
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) return
    setWaiting(true)
    const seen = new IntersectionObserver(
      (entries) => {
        if (!entries.some((e) => e.isIntersecting)) return
        setWaiting(false)
        seen.disconnect()
      },
      { rootMargin: '0px 0px -15% 0px' },
    )
    seen.observe(host.current!)
    return () => seen.disconnect()
  }, [])

  const onKey = (e: React.KeyboardEvent) => {
    const to = pick && step(e.key, pick.at, pick.n)
    if (pick === undefined || to === null || to === undefined) return
    e.preventDefault()
    pick.set(to)
  }

  return (
    <div className="chart" ref={host}>
      <p className="c-title">
        <b>{measure}</b>
        {better && <span> · {better} is better {better === 'lower' ? '↓' : '↑'}</span>}
        {more && <span> · {more}</span>}
      </p>
      <Waiting.Provider value={waiting}>
        <svg width={w} height={typeof h === 'number' ? h : h(w)} role="img" aria-label={label} tabIndex={pick ? 0 : undefined} onKeyDown={onKey}>
          {children(w)}
        </svg>
      </Waiting.Provider>
    </div>
  )
}

/** What draws itself in, once: a chart's lines or bars, never its axes or labels. */
export const Draw = ({ children }: { children: React.ReactNode }) => (
  <g className={useContext(Waiting) ? 'c-draw is-waiting' : 'c-draw'}>{children}</g>
)

/** A registration cross: the small plus that closes an axis. */
const Cross = ({ x, y }: { x: number; y: number }) => <path className="c-reg" d={`M${x - 5} ${y}H${x + 5}M${x} ${y - 5}V${y + 5}`} />

/**
 * The axes. `x.ticks` and `y.ticks` are already in pixels; `x.end` is the last
 * value with its unit, set at the axis' end; `grid` is the heights that carry
 * a hairline.
 */
export function Axes({
  box,
  x,
  y,
  grid = [],
}: {
  box: Box
  x: { ticks: readonly Tick[]; end?: string }
  y: readonly { y: number; text: string }[]
  grid?: readonly number[]
}) {
  return (
    <g>
      {grid.map((gy) => (
        <path key={gy} className="c-grid" d={`M${box.l} ${gy}H${box.r}`} />
      ))}
      <path className="c-axis" d={`M${box.l} ${box.t}V${box.b}H${box.r}`} />
      <Cross x={box.l} y={box.t} />
      <Cross x={box.r} y={box.t} />
      <Cross x={box.r} y={box.b} />
      {y.map((t) => (
        <text key={t.text} className="c-tick" x={box.l - 10} y={t.y + 4} textAnchor="end">
          {t.text}
        </text>
      ))}
      {keepTicks(x.ticks, box.r, x.end ?? '').map((t) => (
        <text key={t.text} className="c-tick" x={t.x} y={box.b + 20} textAnchor="middle">
          {t.text}
        </text>
      ))}
      {x.end && (
        <text className="c-tick" x={box.r} y={box.b + 20} textAnchor="end">
          {x.end}
        </text>
      )}
    </g>
  )
}

/** One series: its line, a ring at each measured mark, a dot where it ends and at the mark being read (`at`). */
export function Line({ ink, pts, at, rings = true }: { ink: Ink; pts: readonly (readonly [number, number])[]; at?: number; rings?: boolean }) {
  const last = pts.length - 1
  return (
    <g className={`r-${ink}`}>
      <path className="c-line" d={pts.map(([x, y], i) => `${i ? 'L' : 'M'}${x.toFixed(1)} ${y.toFixed(1)}`).join('')} />
      {pts.map(([x, y], i) =>
        i === last || i === at ? <circle key={i} className="c-dot" cx={x} cy={y} r={3} /> : rings && <circle key={i} className="c-pt" cx={x} cy={y} r={2} />,
      )}
    </g>
  )
}

/** A line that is a yardstick and not a series: dotted, in the hairline's ink. */
export const Guide = ({ from, to }: { from: readonly [number, number]; to: readonly [number, number] }) => (
  <path className="c-guide" d={`M${from[0]} ${from[1]}L${to[0]} ${to[1]}`} />
)

export interface End {
  name: string
  value: string
  y: number
  ink: Ink
}

/** The names and last values of lines that end at `x`, stacked 16 px apart where the lines end together, never below `floor`. */
export function Ends({ x, ends, floor, left = false }: { x: number; ends: readonly End[]; floor?: number; left?: boolean }) {
  const ys = stackLabels(ends.map((e) => e.y + 4), 16, floor)
  return (
    <g>
      {ends.map((e, i) => (
        <text key={e.name} className={`c-end r-${e.ink}`} x={left ? x - 8 : x + 10} y={ys[i]} textAnchor={left ? 'end' : 'start'}>
          {e.name} <tspan>{e.value}</tspan>
        </text>
      ))}
    </g>
  )
}

/** The room to leave at the right for these end labels. */
export const endsPad = (ends: readonly Omit<End, 'y' | 'ink'>[]): number => labelPad(ends.map((e) => `${e.name} ${e.value}`))

/** The hairline through the mark being read. */
export const Marker = ({ x, box }: { x: number; box: Box }) => <path className="c-marker" d={`M${x} ${box.t}V${box.b}`} />

/** The hover and touch targets: one column per mark, over everything else in the plot. */
export function Columns({ xs, box, pick }: { xs: readonly number[]; box: Box; pick: Pick }) {
  return (
    <g>
      {columnEdges(xs, box.l, box.r).map(([a, b], i) => (
        <rect key={i} x={a} y={box.t} width={b - a} height={box.b - box.t} fill="transparent" onMouseEnter={() => pick.set(i)} onPointerDown={() => pick.set(i)} />
      ))}
    </g>
  )
}

export interface Bar {
  name: string
  /** the bar's length, 0 to 1 of the longest the figure can hold */
  f: number
  value: string
  /** a remark after the value */
  note?: string
  /** the figure's subject; the rest are what it is compared with */
  subject?: boolean
  /** a line above the bar that names the group it opens */
  group?: string
}

/**
 * Horizontal bars, one a row, the value written where each ends. On a phone
 * the name stands over its bar and the remark under it.
 */
export function Bars({
  rows,
  step: pitch = 28,
  foot,
  ...plot
}: { rows: readonly Bar[]; step?: number; foot?: string } & Omit<Parameters<typeof Plot>[0], 'h' | 'children' | 'pick'>) {
  const NARROW = 560
  /** each row's top, and where the last one ends */
  const lay = (w: number) => {
    const narrow = w < NARROW
    let y = narrow ? 12 : 4
    const tops = rows.map((r, i) => {
      if (r.group) y += (i ? 32 : 18) + (narrow ? 6 : 0)
      const top = y
      y += narrow ? (r.note ? 52 : 36) : pitch
      return top
    })
    return { narrow, tops, end: y - (narrow ? 12 : pitch - 16) }
  }
  return (
    <Plot {...plot} h={(w) => lay(w).end + (foot ? 26 : 0)}>
      {(w) => {
        const { narrow, tops, end } = lay(w)
        const left = narrow ? 0 : labelPad(rows.map((r) => r.name)) - 2
        const said = (r: Bar) => (r.note && !narrow ? `${r.value}  ${r.note}` : r.value)
        const s = barScale(rows.map((r) => ({ f: r.f, text: said(r) })), w - left)
        return (
          <>
            {!narrow && <path className="c-axis" d={`M${left} ${rows[0].group ? 14 : 0}V${end}`} />}
            {rows.map((r, i) => {
              const y = tops[i] + (narrow ? 8 : 0)
              const len = Math.max(1, r.f * s)
              return (
                <g key={`${r.group ?? ''}${i}`} className={r.subject ? 'r-subject' : 'r-control'}>
                  {r.group && (
                    <text className="c-group" x={left} y={tops[i] - (narrow ? 17 : 10)}>
                      {r.group}
                    </text>
                  )}
                  <text className="c-tick" x={narrow ? 0 : left - 12} y={narrow ? tops[i] + 2 : y + 8} textAnchor={narrow ? 'start' : 'end'}>
                    {r.name}
                  </text>
                  <Draw>
                    <rect className="c-bar" x={left} y={y} width={len} height={8} />
                  </Draw>
                  <text className="c-value" x={left + len + 8} y={y + 8}>
                    {r.value}
                    {r.note && !narrow && <tspan dx={12}>{r.note}</tspan>}
                  </text>
                  {r.note && narrow && (
                    <text className="c-tick" x={0} y={y + 24}>
                      {r.note}
                    </text>
                  )}
                </g>
              )
            })}
            {foot && (
              <text className="c-tick" x={left} y={end + 20}>
                {foot}
              </text>
            )}
          </>
        )
      }}
    </Plot>
  )
}

export interface Read {
  name: string
  value: React.ReactNode
  /** a second line under the row */
  note?: React.ReactNode
}

/** The mark being read, written into the figure's margin as a name and a value a row. A live region when the reader can move it. */
export function Readout({ title, rows, live = true }: { title?: string; rows: readonly Read[]; live?: boolean }) {
  const slot = useContext(ReadoutSlot)
  if (!slot) return null
  return createPortal(
    <div aria-live={live ? 'polite' : undefined} aria-atomic={live ? 'true' : undefined}>
      {title && <p className="read-at">{title}</p>}
      <dl className="read">
        {rows.map((r) => (
          <div key={r.name}>
            <dt>{r.name}</dt>
            <dd>{r.value}</dd>
            {r.note && <dd className="more">{r.note}</dd>}
          </div>
        ))}
      </dl>
    </div>,
    slot,
  )
}
