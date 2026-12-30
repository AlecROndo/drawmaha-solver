import { nearest, short } from '../../../rung0-viz/src/bench/chart'
import { LineChart, type Series } from '../../../rung0-viz/src/bench/LineChart'
import { num } from './format'
import type { ExploitRun } from './useExploit'

/**
 * What the counter-strategy earns, rising toward the exact best response. The
 * dashes are what equilibrium play earns against the same locks; the band
 * between the two is the money Nash leaves. A partial lock has neither.
 */
export function EvChart({ run, index, onScrub }: { run: ExploitRun; index: number; onScrub: (i: number) => void }) {
  const { iterations, ev, ceiling, nashValue, evSeat } = run
  const last = iterations.length - 1
  const end = iterations[last]
  const marks = [...ev, ceiling, nashValue].filter((v) => v !== null)
  const lo = Math.min(...marks)
  const hi = Math.max(...marks)
  // A flat run would collapse the axis to one line; a fixed floor keeps it a curve.
  const pad = Math.max((hi - lo) * 0.08, 0.02)
  /** A value every checkpoint shares, as a level line. */
  const level = (name: string, role: Series['role'], v: number | null): Series[] =>
    v === null ? [] : [{ name, role, pts: [[1, v], [end, v]], last: num(v, 4) }]

  return (
    <LineChart
      title={
        <>
          <b>what P{evSeat} earns, chips/hand</b> · higher is better ↑ · iterations log
        </>
      }
      label={`What P${evSeat} earns against iterations: ${num(ev[index], 5)} at ${iterations[index].toLocaleString('en-US')}`}
      height={320}
      x={{ min: 1, max: end, log: true, ticks: [1, 10, 100, 1000, 10000].map((v) => [v, short(v)] as const) }}
      xEnd={`${short(end)} iterations`}
      y={{ min: lo - pad, max: hi + pad, ticks: [hi + pad, (hi + lo) / 2, lo - pad].map((v) => [v, num(v, 3)] as const) }}
      right={120}
      series={[
        ...level('Nash', 'control', nashValue),
        ...level('Exact', 'second', ceiling),
        { name: 'CFR', role: 'subject', pts: iterations.map((n, i) => [n, ev[i]]), last: num(ev[last], 4) },
      ]}
      at={iterations[index]}
      onAt={(x) => onScrub(nearest(iterations, x, true))}
      onStep={(by) => onScrub(Math.min(Math.max(index + by, 0), last))}
      drag
      read={
        <>
          At iteration {iterations[index].toLocaleString('en-US')}: earning <b>{num(ev[index], 5)}</b>
          {ceiling !== null && (
            <>
              , <b>{num(ceiling - ev[index], 5)}</b> under the exact ceiling
            </>
          )}
        </>
      }
    />
  )
}
