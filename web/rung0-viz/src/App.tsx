import { Eyebrow } from './bench/parts'
import { Console } from './ui/Controls'
import { ConvergenceChart } from './ui/ConvergenceChart'
import { ExploitChart } from './ui/ExploitChart'
import { LedgerPanel } from './ui/LedgerPanel'
import { LastTen, Numbers } from './ui/Scoreboard'
import { SimplexPlot } from './ui/SimplexPlot'
import { Footer, TopBar } from './ui/site'
import { useSimulation } from './ui/useSimulation'

/** What the triangle shows in each mode. Only self-play has an orbit, and a centre worth magnifying. */
const TRIANGLE = {
  'self-play':
    'Each grain is the average strategy after a round (every tenth past 1,000). The cross is the Nash, ⅓ each; the ring is the average now. The large triangle is the centre of the small one, six times over. Regret chases the last winner, so the current strategy orbits the small one and never settles.',
  'vs-fixed':
    'Each grain is the average strategy after a round (every tenth past 1,000); the corners are pure rock, paper and scissors, the cross is the Nash. Against a fixed opponent both strategies head for the corner that beats it.',
  'vs-you':
    'Each grain is the average strategy after a round (every tenth past 1,000); the corners are pure rock, paper and scissors, the cross is the Nash. Against you the strategy follows your habits around the triangle.',
} as const

/** The rock-paper-scissors page: one run in the browser, and every figure read off it. */
export default function App() {
  const sim = useSimulation()
  const { engine, mode, running } = sim

  return (
    <>
      <TopBar here="benchmarks" />

      <main className="bench">
        <section className="hero">
          <div>
            <Eyebrow game="Rock-paper-scissors" />
            <h1>
              Rock-paper-scissors,
              <span>by regret matching.</span>
            </h1>
            <p className="lede">
              Two regret matchers play each other in your browser. The current strategy chases last round's regret and
              never settles; its running average converges to (⅓, ⅓, ⅓) and is exploitable for{' '}
              <b>0.0009 chips per round</b> after 100,000 rounds.
            </p>
            <Console sim={sim} />
            <Numbers engine={engine} />
            <p className="mono keys">
              {mode === 'self-play' && 'Exploitability in chips per round, lower is better ↓ · '}
              {mode !== 'vs-you' && (
                <>
                  <kbd>Space</kbd> runs and pauses, <kbd>→</kbd> plays one round ·{' '}
                </>
              )}
              the same seed replays the same run, bit for bit
            </p>
          </div>
          <div className="hero-fig">
            <SimplexPlot engine={engine} version={sim.version} running={running} />
            <p className="mono">{TRIANGLE[mode]}</p>
          </div>
        </section>

        {mode !== 'self-play' && <LastTen engine={engine} />}
        <LedgerPanel engine={engine} running={running} />

        <section className="two" aria-label="The run against rounds">
          <ExploitChart engine={engine} />
          <ConvergenceChart engine={engine} />
        </section>
      </main>

      <Footer />
    </>
  )
}
