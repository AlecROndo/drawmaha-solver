import { useState } from 'react'
import { Big, LocalOnly, Switch } from '../../../rung0-viz/src/bench/parts'
import type { Exploit } from './useExploit'

/** One Leduc iteration walks 9,450 nodes (~50 ms), so budgets stay small. */
const ITERATIONS = [50, 200, 800].map((n) => ({ id: n, label: String(n) }))

/** A value to five places, or a dash where the run has none. */
const f5 = (v: number | null): string => (v === null ? '—' : `${v < 0 ? '−' : ''}${Math.abs(v).toFixed(5)}`)

/** What the locks so far would be graded against. */
function guidance({ lockedCount, fullSeat }: Exploit): string {
  if (lockedCount === 0)
    return 'Nothing is locked. Press Lock on a row in a seat panel and drag it off Nash, or lock a whole seat: that case has an exact answer to check against.'
  if (fullSeat !== null)
    return `All 144 of P${fullSeat}’s spots are locked, so an exact best response exists. The re-solve will be graded against it.`
  return `${lockedCount} spot${lockedCount > 1 ? 's' : ''} locked. A partial lock still runs, but the rest of that seat keeps learning: the answer is a constrained equilibrium, not a best response, so there is no exact ceiling.`
}

/** The lock row: what is locked, the button that sends it to the local Python server, and the grade that comes back. */
export function ResponsePanel({ x }: { x: Exploit }) {
  const [iterations, setIterations] = useState(200)
  const { run } = x

  return (
    <section className="lockrow" aria-label="The solver’s answer to the frequencies you lock">
      <div className="row">
        <h2>Lock frequencies, re-solve</h2>
        <span className="label">Iterations</span>
        <Switch label="Iterations" options={ITERATIONS} value={iterations} onChange={setIterations} />
        <button
          type="button"
          className="btn primary"
          disabled={x.lockedCount === 0 || x.busy}
          onClick={() => void x.solve(iterations)}
        >
          {x.busy ? 'Solving…' : 'Run the solver'}
        </button>
        <button type="button" className="btn" onClick={() => x.lockSeat(0)}>
          Lock all of P0
        </button>
        <button type="button" className="btn" onClick={() => x.lockSeat(1)}>
          Lock all of P1
        </button>
        <button type="button" className="btn" disabled={x.lockedCount === 0} onClick={x.clearLocks}>
          Clear
        </button>
      </div>

      <div className="says" aria-live="polite">
        <p className="mono">{guidance(x)}</p>
        {x.error && <p className="mono bad">{x.error}</p>}
        {run && x.stale && (
          <p className="mono">
            <b>These figures are the previous run:</b> they grade the locks as they were when you pressed Run, not the
            ones set now. Run again to bring them forward.
          </p>
        )}
        {run && run.exploiter === null && (
          <p className="mono">
            A constrained equilibrium, not a best response: both seats kept learning around your locks. The bars above
            show where every strategy settled: the full bar is now, the slim lane is where Nash stood.
          </p>
        )}
        {!run && !x.error && x.lockedCount > 0 && (
          <p className="mono">Ready. A run re-solves with your rows held still, at roughly a second per twenty iterations.</p>
        )}
        {!run && !x.error && <LocalOnly server="leduc-exploit-server" />}
      </div>

      {run && run.exploiter !== null && (
        <>
          <dl className="bigs small">
            <Big name="Equilibrium play earns">{f5(run.nashValue)}</Big>
            <Big name="The exploiter takes">{f5(run.ceiling)}</Big>
            <Big name="The band between">
              {f5(run.ceiling !== null && run.nashValue !== null ? run.ceiling - run.nashValue : null)}
            </Big>
            <Big name="CFR is short of it by ↓">{run.gap === null ? '—' : run.gap.toFixed(6)}</Big>
          </dl>
          <p className="mono">Chips a hand to P{run.exploiter}, the seat left free.</p>
        </>
      )}
    </section>
  )
}
