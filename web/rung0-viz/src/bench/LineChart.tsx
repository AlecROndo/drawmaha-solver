import { useEffect, useRef, useState } from 'react'
import { linePath, scaleOf, spread, valueAt, type Axis, type Point } from './chart'
import { onReducedMotion, reducedMotion } from './motion'

/** How a line is drawn: ink, muted dashes, accent, blue dots, or a faint guide. */
export type Role = 'subject' | 'control' | 'second' | 'third' | 'faint'

export interface Series {
  name: string
  role: Role
  pts: readonly Point[]
  /** the last value, written after the name at the line's end */
  last?: string
}

interface ChartAxis extends Axis {
  ticks: readonly (readonly [value: number, label: string])[]
}

/** Least distance between two names at the right edge. */
const GAP = 16
/** One character of the 12 px mono the ticks are set in. */
const CHAR = 7.3

/** The element's own width, so a chart is drawn at the size it is shown and its type never scales. */
function useWidth(initial: number) {
  const ref = useRef<HTMLDivElement>(null)
  const [width, setWidth] = useState(initial)
  useEffect(() => {
    if (!ref.current) return
    const watch = new ResizeObserver(([entry]) => setWidth(Math.round(entry.contentRect.width)))
    watch.observe(ref.current)
    return () => watch.disconnect()
  }, [])
  return { ref, width }
}

/** Whether a finished chart still waits off screen to draw itself; never under reduced motion. */
function useWaiting(ref: React.RefObject<HTMLElement | null>, draw: boolean) {
  const [waiting, setWaiting] = useState(() => draw && !reducedMotion())
  useEffect(() => {
    if (!waiting || !ref.current) return
    const eye = new IntersectionObserver(([entry]) => entry.isIntersecting && setWaiting(false), { threshold: 0.3 })
    eye.observe(ref.current)
    const deaf = onReducedMotion((on) => on && setWaiting(false))
    return () => {
      eye.disconnect()
      deaf()
    }
  }, [ref, waiting])
  return waiting
}

/** A registration cross, the small plus that closes an axis. */
const cross = (x: number, y: number) => `M${x - 5} ${y}H${x + 5}M${x} ${y - 5}V${y + 5}`

/**
 * The benchmark pages' one line chart: an L of hairlines with a registration
 * cross at each far end, every line named at its end, no legend. `at` is the
 * sample being read; pointing (or dragging, with `drag`) and the arrow keys
 * move it, and `read` says that sample's values in words under the chart. A
 * screen reader hears `read` after each arrow key, and nothing while a run
 * plays by itself.
 */
export function LineChart({
  title,
  label,
  height = 280,
  x,
  y,
  xEnd,
  grid = [],
  mark,
  series,
  right = 120,
  at = null,
  onAt,
  onLeave,
  onStep,
  drag = false,
  draw = false,
  read,
}: {
  /** the measure and unit in <b>, then which way is better and the axes */
  title: React.ReactNode
  label: string
  height?: number
  x: ChartAxis
  y: ChartAxis
  /** the last x value with its unit */
  xEnd: string
  grid?: readonly number[]
  /** a known answer to measure the lines against: a dashed rule at this y */
  mark?: number
  series: readonly Series[]
  /** room at the right for the line names */
  right?: number
  at?: number | null
  onAt?: (x: number) => void
  onLeave?: () => void
  onStep?: (by: 1 | -1) => void
  /** move the reading by dragging instead of pointing */
  drag?: boolean
  /** the data is finished: draw the lines once when they come into view */
  draw?: boolean
  read?: React.ReactNode
}) {
  const { ref, width } = useWidth(760)
  const waiting = useWaiting(ref, draw)
  const [stepped, setStepped] = useState(false)
  const left = Math.max(48, 12 + CHAR * Math.max(...y.ticks.map(([, t]) => t.length)))
  const box = { l: left, r: Math.max(width - right, left + 80), t: 8, b: height - 30 }
  const sx = scaleOf(x, box.l, box.r)
  const sy = scaleOf(y, box.b, box.t)
  const ends = series.map((s) => s.pts.findLast((p) => p[1] !== null))
  const names = spread(
    ends.map((p) => (p ? sy(p[1]!) : box.b)),
    GAP,
    box.t,
    box.b,
  )

  /** Tell the page which x value the pointer is over. */
  const pick = (e: React.PointerEvent<SVGSVGElement>) => {
    const edge = e.currentTarget.getBoundingClientRect().left
    onAt?.(valueAt(x, (e.clientX - edge - box.l) / (box.r - box.l)))
  }

  return (
    <div className="chart" ref={ref}>
      <p className="c-title">{title}</p>
      <svg
        width={width}
        height={height}
        role="img"
        aria-label={label}
        className={drag ? 'c-drag' : undefined}
        tabIndex={onStep ? 0 : undefined}
        onPointerDown={(e) => {
          if (!drag) return
          e.currentTarget.setPointerCapture(e.pointerId)
          pick(e)
        }}
        onPointerMove={(e) => {
          if (!drag || e.buttons & 1) pick(e)
        }}
        onPointerLeave={onLeave}
        onBlur={() => {
          setStepped(false)
          onLeave?.()
        }}
        onKeyDown={(e) => {
          const by = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0
          if (!by || !onStep) return
          e.preventDefault()
          e.nativeEvent.stopPropagation() // the page's own arrow shortcut stays out of it
          setStepped(true)
          onStep(by)
        }}
      >
        <rect x={box.l} y={box.t} width={box.r - box.l} height={box.b - box.t} fill="transparent" />
        {grid.map((v) => (
          <path key={v} className="c-grid" d={`M${box.l} ${sy(v)}H${box.r}`} />
        ))}
        {mark !== undefined && <path className="c-mark" d={`M${box.l} ${sy(mark)}H${box.r}`} />}
        <path
          className="c-axis"
          d={`M${box.l} ${box.t}V${box.b}H${box.r}${cross(box.l, box.t)}${cross(box.r, box.t)}${cross(box.r, box.b)}`}
        />
        {y.ticks.map(([v, t]) => (
          <text key={t} className="c-tick" x={box.l - 10} y={sy(v) + 4} textAnchor="end">
            {t}
          </text>
        ))}
        {x.ticks
          .filter(([v]) => sx(v) < box.r - CHAR * (xEnd.length + 3))
          .map(([v, t]) => (
            <text key={t} className="c-tick" x={sx(v)} y={box.b + 20} textAnchor="middle">
              {t}
            </text>
          ))}
        <text className="c-tick" x={box.r} y={box.b + 20} textAnchor="end">
          {xEnd}
        </text>
        {at !== null && <path className="c-at" d={`M${sx(at)} ${box.t}V${box.b}`} />}
        <g className={waiting ? 'c-draw is-waiting' : 'c-draw'}>
          {series.map((s) => (
            <path key={s.name} className={`c-line r-${s.role}`} d={linePath(s.pts, sx, sy)} />
          ))}
        </g>
        {series.map((s, i) => {
          const end = ends[i]
          const here = s.role === 'faint' ? undefined : s.pts.find((p) => p[0] === at && p[1] !== null)
          return (
            <g key={s.name} className={`r-${s.role}`}>
              {end && s.role !== 'faint' && <circle className="c-dot" cx={sx(end[0])} cy={sy(end[1]!)} r={3} />}
              {here && <circle className="c-pt" cx={sx(here[0])} cy={sy(here[1]!)} r={3.5} />}
              {end && (
                <text className="c-end" x={sx(end[0]) + 10} y={names[i] + 4}>
                  {s.name}
                  {s.last && <tspan> {s.last}</tspan>}
                </text>
              )}
            </g>
          )
        })}
      </svg>
      {read && (
        <p className="c-read">
          {read}
          {drag && '. Drag to move the run.'}
        </p>
      )}
      {onStep && (
        <p className="c-said" aria-live="polite" aria-atomic="true">
          {stepped && read}
        </p>
      )}
    </div>
  )
}
