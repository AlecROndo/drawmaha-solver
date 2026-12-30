import { nearest, short } from '../../../rung0-viz/src/bench/chart'
import { LineChart } from '../../../rung0-viz/src/bench/LineChart'
import { grade } from './format'
import { SOLVE } from './useSolve'

const { iterations, exploitabilityAverage: average, exploitabilityCurrent: current } = SOLVE
const LAST = iterations.length - 1
const T_MAX = iterations[LAST]
const TEN = iterations.indexOf(10)

/** A 1/√T slope to compare with, not a fit: its constant makes it meet the average at the last mark. */
const guide = (t: number) => average[LAST] * Math.sqrt(T_MAX / t)

/**
 * The run's two candidate answers against a perfect adversary. Dragging moves
 * the playhead the tree and the answer sheet share.
 */
export function ConvergenceChart({ index, onScrub }: { index: number; onScrub: (i: number) => void }) {
  const t = iterations[index]
  return (
    <section className="sec" aria-labelledby="converge">
      <p className="eyebrow">Two answers, one run</p>
      <h2 id="converge">Only the average converges.</h2>
      <div className="beside">
        <LineChart
          title={
            <>
              <b>exploitability, chips/hand</b> · lower is better ↓ · both axes log
            </>
          }
          label={`Exploitability against iterations: at ${t.toLocaleString('en-US')} the average is ${grade(average[index])} and the current strategy ${grade(current[index])}`}
          height={320}
          x={{ min: 1, max: T_MAX, log: true, ticks: [1, 10, 100, 1000, 10000].map((v) => [v, short(v)] as const) }}
          xEnd="100k iterations"
          y={{ min: 0.0003, max: 1, log: true, ticks: [[1, '1'], [0.1, '0.1'], [0.01, '0.01'], [0.001, '0.001']] }}
          grid={[0.1, 0.01, 0.001]}
          right={150}
          series={[
            { name: '1/√T', role: 'faint', pts: [[1, guide(1)], [T_MAX, guide(T_MAX)]] },
            { name: 'Current', role: 'control', pts: iterations.map((n, i) => [n, current[i]]), last: grade(current[LAST]) },
            { name: 'Average', role: 'subject', pts: iterations.map((n, i) => [n, average[i]]), last: grade(average[LAST]) },
          ]}
          at={t}
          onAt={(x) => onScrub(nearest(iterations, x, true))}
          onStep={(by) => onScrub(Math.min(Math.max(index + by, 0), LAST))}
          drag
          draw
          read={
            <>
              At iteration {t.toLocaleString('en-US')}: average <b>{grade(average[index])}</b>, current{' '}
              <b>{grade(current[index])}</b>
            </>
          }
        />
        <div className="words">
          <p className="body">
            The average falls down the log axes; the current strategy, the thing the algorithm is actually playing,
            stays between 0.1 and 0.4 and ends worse than it was at ten iterations. Only the average carries a
            guarantee, so the average is what CFR reports.
          </p>
          <p className="mono">
            Both lines come from one run. The average falls from {grade(average[TEN])} at 10 iterations to{' '}
            {grade(average[LAST])} at 100,000; the current iterate ends at {grade(current[LAST])}, worse than its{' '}
            {grade(current[TEN])} at 10. The grey line is a 1/√T slope through the average's final mark.
          </p>
        </div>
      </div>
    </section>
  )
}
