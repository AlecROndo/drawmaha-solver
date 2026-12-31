import { useEffect, useState } from 'react'
import { Big, Eyebrow, Onward, Switch } from '../../rung0-viz/src/bench/parts'
import { freshSession, type Session } from './play'
import { SOLVE } from './solve'
import type { Step, Walk } from './timeline'
import { PlayPanel } from './ui/PlayPanel'
import { ResponsePanel } from './ui/ResponsePanel'
import { SeatPanel } from './ui/SeatPanel'
import { BoardChoice, Path } from './ui/Timeline'
import { Footer, TopBar } from './ui/site'
import { useExploit, type Exploit } from './ui/useExploit'

const VIEWS = [
  { id: 'walk', label: 'Walk the line', blurb: 'both seats as ranges' },
  { id: 'play', label: 'Play the solver', blurb: 'heads-up, one hand at a time' },
] as const

type ViewId = (typeof VIEWS)[number]['id']

const GRADE = SOLVE.exploitabilityAverage.toFixed(3)
const ITERATIONS = SOLVE.iterations.toLocaleString('en-US')

/** A signed value with a true minus sign, the way the page prints every game value. */
const fmt = (v: number): string => `${v < 0 ? '−' : ''}${Math.abs(v).toFixed(4)}`

/** The view named in the address, so it can be linked to and reloaded into. */
const viewFromHash = (): ViewId => (location.hash === '#play' ? 'play' : 'walk')

/**
 * The line the walk opens on: check, check, the jack turns, check. Deep
 * enough that the path, the board and both seats all have something to say.
 */
const OPENING: Step[] = [
  { k: 'a', v: 'c' },
  { k: 'a', v: 'c' },
  { k: 'b', v: 'J' },
  { k: 'a', v: 'c' },
]

/** Where the page's numbers come from. */
const PROVENANCE = `Every number on this page is the Python solver’s output, read from the committed ${ITERATIONS}-iteration solve. The exact value is OpenSpiel’s linear-program answer, frozen in the repository as a fixture.`

/** The solve's grade, the line so far, both seats at its end, and the locks. */
function WalkView({ walk, setWalk, x }: { walk: Walk; setWalk: (w: Walk) => void; x: Exploit }) {
  return (
    <section className="stage" aria-label="One hand, one decision at a time">
      <div>
        <dl className="bigs down">
          <Big name="Exploitability ↓" note="chips/hand, lower is better">
            {GRADE}
          </Big>
          <Big name="Game value, seat 0" note={`against ${fmt(SOLVE.gameValueExact)}`}>
            {fmt(SOLVE.gameValue)}
          </Big>
        </dl>
        <p className="mono">{PROVENANCE}</p>
      </div>
      <div>
        <Path walk={walk} setWalk={setWalk} />
        <BoardChoice walk={walk} setWalk={setWalk} />
        <div className="seats">
          <SeatPanel seat={0} walk={walk} setWalk={setWalk} x={x} />
          <SeatPanel seat={1} walk={walk} setWalk={setWalk} x={x} />
        </div>
        <ResponsePanel x={x} />
      </div>
    </section>
  )
}

/** The Leduc page: walk one hand as ranges and lock frequencies, or play a hand against the solve. */
export default function App() {
  const [view, setView] = useState<ViewId>(viewFromHash)
  // Both views' state lives here, so switching loses nothing: the explored
  // line with its locks and last run, the bankroll and the hand in progress.
  const [walk, setWalk] = useState<Walk>({ path: OPENING, cur: OPENING.length })
  const x = useExploit()
  const [play, setPlay] = useState<Session>(() => freshSession(SOLVE.strategy))

  // A link to #play from this page is a hash change with no reload.
  useEffect(() => {
    const onHash = () => setView(viewFromHash())
    addEventListener('hashchange', onHash)
    return () => removeEventListener('hashchange', onHash)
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
            <Eyebrow game="Leduc poker" />
            <h1>
              Leduc poker:
              <span>{`exploitable by ${GRADE}.`}</span>
            </h1>
          </div>
          <div>
            <p className="lede">
              Six cards, two betting rounds, one board card, 288 information sets. After {ITERATIONS} iterations the
              average strategy’s game value of {fmt(SOLVE.gameValue)} sits{' '}
              {Math.abs(SOLVE.gameValue - SOLVE.gameValueExact).toFixed(4)} from OpenSpiel’s exact{' '}
              {fmt(SOLVE.gameValueExact)}.
            </p>
            <div className="row">
              <Switch label="View" options={VIEWS} value={view} onChange={show} />
              <span className="mono blurb">{VIEWS.find((v) => v.id === view)!.blurb}</span>
            </div>
          </div>
        </header>

        {view === 'walk' ? (
          <WalkView walk={walk} setWalk={setWalk} x={x} />
        ) : (
          <PlayPanel session={play} setSession={setPlay} />
        )}

        <p className="mono source">
          {view === 'walk'
            ? 'The percentages on the round-1 actions are how often the average strategy reaches each branch, so the 288 spots are weighted by how often play arrives at them. Round-2 actions carry none: a reach conditioned on the board is not computed. Exploit runs are live: the locked rows are POSTed to a local Python process running src/drawmaha_solver/leduc/, the same walk with your rows held still. No CFR runs in TypeScript; the browser draws numbers Python computed.'
            : PROVENANCE}
        </p>

        <Onward to="/mini-drawmaha" name="Mini-drawmaha">
          6,220,050 information sets and a draw. Here the solver has to sample, and four regret rules are raced.
        </Onward>
      </main>

      <Footer />
    </>
  )
}
