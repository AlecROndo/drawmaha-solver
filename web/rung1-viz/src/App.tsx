import { useEffect, useState } from 'react'
import { Eyebrow, Onward, Switch } from '../../rung0-viz/src/bench/parts'
import { ExploitTab } from './ui/ExploitTab'
import { SolveTab } from './ui/SolveTab'
import { Footer, TopBar } from './ui/site'
import { SOLVE } from './ui/useSolve'

const VIEWS = [
  { id: 'solve', label: 'Solve', blurb: 'CFR finds the equilibrium' },
  { id: 'exploit', label: 'Exploit', blurb: 'CFR beats a strategy you lock' },
] as const

type ViewId = (typeof VIEWS)[number]['id']

/** The view the address names. Anything else, `#play` among them, is on the solve view. */
const viewFromHash = (): ViewId =>
  typeof location === 'object' && location.hash === '#exploit' ? 'exploit' : 'solve'

/** The Kuhn page: one exported solve played back, or a live run against locked spots. */
export default function App() {
  const [view, setView] = useState<ViewId>(viewFromHash)

  // `#play` names a section that only exists once the page has rendered.
  useEffect(() => {
    if (location.hash === '#play') document.getElementById('play')?.scrollIntoView({ block: 'start' })
  }, [])

  /** Replace, not push: two views of one page, so Back still leaves it. */
  const show = (id: ViewId) => {
    setView(id)
    history.replaceState(null, '', `#${id}`)
  }

  return (
    <>
      <TopBar here="benchmarks" />

      <main className="bench">
        <header className="band">
          <div>
            <Eyebrow game="Kuhn poker" />
            <h1>
              Kuhn poker:
              <span>exploitable by {SOLVE.exploitabilityAverage.at(-1)!.toFixed(5)}.</span>
            </h1>
          </div>
          <div>
            <p className="lede">
              Three cards, one bet, twelve information sets, and an equilibrium known in closed form. Nobody tells the
              solver to bluff; it finds that a jack bluffs a third as often as a king bets.
            </p>
            <div className="row">
              <Switch label="View" options={VIEWS} value={view} onChange={show} />
              <span className="mono blurb">{VIEWS.find((v) => v.id === view)!.blurb}</span>
            </div>
          </div>
        </header>

        {view === 'solve' ? <SolveTab /> : <ExploitTab />}

        <p className="mono source">
          {view === 'solve' ? (
            <>
              100,000 vanilla CFR iterations, solved by <code>src/drawmaha_solver/kuhn/</code> and exported to JSON. The
              page renders the solver’s own numbers rather than re-implementing it. Vanilla CFR enumerates the whole tree
              and never samples, so the run is deterministic: no seed, the same figures every time.
            </>
          ) : (
            <>
              Exploit runs are live: the locked spots are posted to a local Python process running{' '}
              <code>src/drawmaha_solver/kuhn/</code>, the same walk with your spots held still. No CFR is re-implemented
              in TypeScript; the browser draws numbers Python computed, and the ceiling they are graded against comes
              from a module that has never imported the solver.
            </>
          )}
        </p>

        <Onward to="/rung2" name="Leduc poker">
          Six cards, two betting rounds and a board card. There is no closed form, so OpenSpiel's solve is the check.
        </Onward>
      </main>

      <Footer />
    </>
  )
}
