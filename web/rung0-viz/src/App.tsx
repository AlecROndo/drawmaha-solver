import { Eyebrow, Onward } from './bench/parts'
import { Console } from './ui/Controls'
import { ConvergenceChart } from './ui/ConvergenceChart'
import { ExploitChart } from './ui/ExploitChart'
import { LedgerPanel } from './ui/LedgerPanel'
import { LastTen, Numbers } from './ui/Scoreboard'
import { SimplexPlot } from './ui/SimplexPlot'
import { Footer, TopBar } from './ui/site'
import { useSimulation } from './ui/useSimulation'

/** Who is playing, and what to press, in each mode. */
const LEDE = {
  'self-play': (
    <>
      Two regret matchers play each other in your browser. The current strategy chases last round's regret and never
      settles; its running average converges to (⅓, ⅓, ⅓). The graded run, in Python, ended
      exploitable for <b>0.0009 chips per round</b>; this one draws its own throws.
    </>
  ),
  'vs-fixed':
    'A regret matcher plays an opponent who never changes the mix. Set that mix below, then press Run: the learner moves to the throw that does best against it.',
  'vs-you':
    'You play a regret matcher. Pick a throw below. After every round it leans toward the throws that would have done better against yours.',
} as const

/** What the triangle shows in each mode. Only self-play has an orbit, and a centre worth magnifying. */
const TRIANGLE = {
  'self-play':
    "The large triangle is the centre of the small one, six times over. Each grain is the average strategy after a round (thinned out past 1,000) and the cross is the Nash, ⅓ each. The ring is the average now; while it is still outside the large triangle, only the small one's dot shows it. The thin grey line in the small one is the current strategy, which never settles.",
  'vs-fixed':
    'The corners are pure rock, paper and scissors, and the cross is the Nash. Each grain is the average strategy after a round (thinned out past 1,000); the ring is the average now. Against a fixed mix it heads for the corner that does best.',
  'vs-you':
    'The corners are pure rock, paper and scissors, and the cross is the Nash. Each grain is the average strategy after a round; the ring is the average now. Against you it follows your habits around the triangle.',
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
            <p className="lede">{LEDE[mode]}</p>
            <Console sim={sim} />
            <Numbers engine={engine} />
            <p className="mono keys">
              {mode !== 'vs-you' && (
                <span className="keyed">
                  <kbd>Space</kbd> runs and pauses, <kbd>→</kbd> plays one round.{' '}
                </span>
              )}
              The same seed{mode === 'vs-you' && ' and the same throws'} replays the same run, bit for bit.
            </p>
          </div>
          <div className="hero-fig">
            <SimplexPlot engine={engine} version={sim.version} running={running} />
            <p className="cap">{TRIANGLE[mode]}</p>
          </div>
        </section>

        {mode !== 'self-play' && <LastTen engine={engine} />}
        <LedgerPanel engine={engine} running={running} />

        <section className="two" aria-label="The run against rounds">
          <ExploitChart engine={engine} />
          <ConvergenceChart engine={engine} />
        </section>

        <Onward to="/rung1" name="Kuhn poker">
          Three cards and one bet: hidden information, and a solver that finds the bluff by itself.
        </Onward>
      </main>

      <Footer />
    </>
  )
}
