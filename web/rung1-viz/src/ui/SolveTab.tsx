import { Big } from '../../../rung0-viz/src/bench/parts'
import { AnswerSheet } from './AnswerSheet'
import { ConvergenceChart } from './ConvergenceChart'
import { GameTree } from './GameTree'
import { PlayPanel } from './PlayPanel'
import { Scrubber } from './Scrubber'
import { grade, num } from './format'
import { SOLVE, useSolve } from './useSolve'

/** The solve: one playhead over the tree, the convergence chart and the answer sheet, then a hand against it. */
export function SolveTab() {
  const { index, last, playing, toggle, scrub } = useSolve()
  const average = SOLVE.exploitabilityAverage[index]
  const jack = SOLVE.bet.J[index]
  const king = SOLVE.bet.K[index]

  return (
    <>
      <section className="stage" aria-label="The game tree over the run">
        <div>
          <dl className="bigs down">
            <Big name="Iteration">{SOLVE.iterations[index].toLocaleString('en-US')}</Big>
            <Big name="Exploitability ↓" note="the average strategy">
              {grade(average)}
            </Big>
            <Big name="Current strategy" note="times as exploitable">
              {Math.round(SOLVE.exploitabilityCurrent[index] / average)}×
            </Big>
          </dl>
          <p className="mono">
            Exploitability in chips per hand, lower is better ↓. At 100,000 iterations:{' '}
            {grade(SOLVE.exploitabilityAverage[last])}, and a game value of {num(SOLVE.gameValue, 5)} against the exact
            −1/18.
          </p>
        </div>
        <div>
          <Scrubber
            iterations={SOLVE.iterations}
            index={index}
            playing={playing}
            onToggle={toggle}
            onScrub={scrub}
          />
          <GameTree index={index} bet={SOLVE.bet} hairline={SOLVE.closedForm} playing={playing} />
          <p className="mono under">
            Bar: P(bet), or P(call) facing a bet. Tick: the closed form at the α = {SOLVE.alpha.toFixed(3)} this run
            found. Grains: the share of all hands on that branch.
          </p>
          <p className="cap under">
            <b>The bluff is discovered, not supplied.</b> The jack's opening bar and the king's move together: now{' '}
            {jack.toFixed(3)} and {king.toFixed(3)}, a ratio of {jack > 0.005 ? (king / jack).toFixed(2) : '—'}. It
            settles at 3, and α itself is free anywhere in [0, ⅓].
          </p>
        </div>
      </section>

      <ConvergenceChart index={index} onScrub={scrub} />
      <AnswerSheet index={index} />
      <PlayPanel />
    </>
  )
}
