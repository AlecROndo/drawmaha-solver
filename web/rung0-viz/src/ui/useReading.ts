import { useState } from 'react'
import type { HistoryPoint } from '../sim/engine'
import { nearest } from '../bench/chart'

/** Which sample of the run a chart is read at: the one pointed at or arrowed to, otherwise the latest. */
export function useReading(points: HistoryPoint[]) {
  const [t, setT] = useState<number | null>(null)
  const times = points.map((p) => p.t)
  const last = points.length - 1
  const i = t === null || last < 0 ? last : nearest(times, t, true)
  return {
    point: points[i] as HistoryPoint | undefined,
    chart: {
      at: t === null || last < 0 ? null : times[i],
      onAt: setT,
      onLeave: () => setT(null),
      onStep: (by: 1 | -1) => setT(times[Math.min(Math.max(i + by, 0), last)] ?? null),
    },
  }
}
