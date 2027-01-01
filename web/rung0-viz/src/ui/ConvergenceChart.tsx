import { LineChart } from '../bench/LineChart'
import type { Engine } from '../sim/engine'
import { ACTIONS } from '../sim/game'
import { fmt, fmtIter, noRounds } from './format'
import { roundAxis } from './roundAxis'
import { samples } from './samples'
import { useReading } from './useReading'

const FINDING = {
  'self-play': "Each action's share of the average walks to one third, the uniform Nash.",
  'vs-fixed': 'Against a fixed opponent the average walks to the throw that does best.',
  'vs-you': 'Against you the average moves toward what beats your throws.',
} as const

const ROLES = ['subject', 'second', 'third'] as const

/** How much of the average strategy S/n each action holds, against rounds on a log axis. */
export function ConvergenceChart({ engine }: { engine: Engine }) {
  const pts = samples(engine)
  const { point, chart } = useReading(pts)
  const x = roundAxis(engine.iteration)
  const now = pts.at(-1)

  return (
    <div>
      <LineChart
        title={
          <>
            <b>share of the average S/n</b> · rounds on a log axis · the dash is ⅓
          </>
        }
        label="Each action's share of the average strategy, round by round"
        x={x}
        xEnd={`${fmtIter(x.max)} rounds`}
        y={{ min: 0, max: 1, ticks: [[1, '1'], [0.5, '0.5'], [0, '0']] }}
        mark={1 / 3}
        series={ACTIONS.map((name, i) => ({
          name,
          role: ROLES[i],
          pts: pts.map((p) => [p.t, p.avg[i]] as const),
          last: now && fmt(now.avg[i]),
        }))}
        read={
          point ? (
            <>
              Round {fmtIter(point.t)}:{' '}
              {ACTIONS.map((name, i) => (
                <span key={name}>
                  {name} <b>{fmt(point.avg[i])}</b>
                  {i < 2 && ', '}
                </span>
              ))}
            </>
          ) : (
            noRounds(engine.config.mode === 'vs-you')
          )
        }
        {...chart}
      />
      <p className="cap">{FINDING[engine.config.mode]}</p>
    </div>
  )
}
