import type { Engine } from '../sim/engine'
import { averageStrategy } from '../sim/ledger'
import { actionName, fmt, fmtIter, fmtSigned, fmtVec } from './format'

/**
 * The last round's arithmetic. One line while running, because at ten thousand
 * rounds a second a table would only be a blur; paused, every step of it.
 */
export function TracePanel({ engine, running }: { engine: Engine; running: boolean }) {
  const round = engine.lastRound
  if (round === null) {
    return (
      <p className="step mono">No rounds played yet. The first one writes out its arithmetic here, line by line.</p>
    )
  }

  const vsYou = engine.config.mode === 'vs-you'
  const L = engine.ledgers[0]
  const positive = L.R.map((r) => Math.max(r, 0))
  const { trace } = round
  const mine = actionName(round.playerAction)
  const theirs = actionName(round.oppAction)

  const rows: [string, string][] = [
    [`round ${fmtIter(round.t)}`, `${vsYou ? 'bot ' : ''}sampled a = ${mine}, ${vsYou ? 'you' : 'opponent'} played b = ${theirs}`],
    ['utility u = PAYOFF[:, b]', `${fmtVec(trace.utility, 0, true)}, what rock, paper, scissors each score against b`],
    ['acting strategy σ', fmtVec(trace.sigma)],
    ['expected utility ⟨σ, u⟩', fmtSigned(trace.expectedUtility)],
    ['regret increments u − ⟨σ, u⟩', fmtVec(trace.increments, 3, true)],
    ['new cumulative R', fmtVec(L.R)],
    ['next σ = R⁺ / ΣR⁺', `R⁺ = ${fmtVec(positive)}, ΣR⁺ = ${fmt(positive.reduce((a, b) => a + b))} → ${fmtVec(round.nextSigma)}`],
    ['average S / n', `${fmtVec(averageStrategy(L))} over n = ${fmtIter(L.n)}`],
  ]

  return (
    <>
      <p className="step mono">
        <b>round {fmtIter(round.t)}</b> · {mine} vs {theirs} · ⟨σ, u⟩ = {fmtSigned(trace.expectedUtility)} · ΔR ={' '}
        {fmtVec(trace.increments, 3, true)} · avg = {fmtVec(averageStrategy(L))}
        <br />
        One round moves each regret by u − ⟨σ, u⟩: the baseline is the strategy's expected utility against the revealed
        throw, not the sampled throw's payoff.
        {running && ' Pause, then Step ×1, to follow one update line by line.'}
      </p>
      {!running && (
        <table className="trace mono" aria-label="The last round's arithmetic, step by step">
          <tbody>
            {rows.map(([name, value]) => (
              <tr key={name}>
                <th scope="row">{name}</th>
                <td>{value}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  )
}
