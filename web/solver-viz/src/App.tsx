/**
 * The range explorer: one page, two games. Full Drawmaha runs on a sampled
 * range and an illustrative policy (`ui/FullRange.tsx`, built ahead of the
 * network that will replace the policy); mini-drawmaha runs on a solved
 * strategy, every number the solver's (`ui/MiniRange.tsx`) — the tabular
 * LCFR average or either of the Deep CFR answers. The bar carries the three
 * page-wide choices: the game and the view (segmented controls) and the
 * strategy (a select). The game, the view and the strategy live in the URL
 * hash (`ui/hash.ts`) so a view can be linked to.
 *
 * The page is an application and not a document: one bar of controls (the
 * page's name, the game, the strategy, the view, About) over the tool, which
 * takes exactly the room between that bar and a one-line footer, so the
 * whole tool is on screen and the window does not scroll (`ui/fit/`,
 * `index.css`). What a document would set under each panel and at its foot
 * is in the sheet About opens. A window too small to hold the tool legibly
 * gets the same panels stacked, and scrolls.
 */

import { useEffect, useLayoutEffect, useState } from 'react'

import { STRATEGIES, Strategies, describeStrategy } from './mini/strategies'
import { About } from './ui/fit/About'
import { FullRange } from './ui/FullRange'
import { type GameId, type View, formatHash, parseHash } from './ui/hash'
import { MiniRange } from './ui/MiniRange'
import { Footer, TopBar } from './ui/site'

export type { TabId } from './ui/hash'

/** The name alone: the strategy select beside the switch says which game is solved and which is illustrative. */
const GAMES: readonly { id: GameId; label: string }[] = [
  { id: 'mini', label: 'Mini-drawmaha' },
  { id: 'full', label: 'Full Drawmaha' },
]

const TABS = [
  { id: 'range', label: 'Your range' },
  { id: 'versus', label: 'Range vs range' },
] as const

/** The strategy select's grades, read from each export's manifest: one small fetch per strategy, kept. */
function useGrades(): Partial<Record<string, string>> {
  const [grades, setGrades] = useState<Partial<Record<string, string>>>({})
  useEffect(() => {
    const set = new Strategies(import.meta.env.BASE_URL)
    let live = true
    for (const s of STRATEGIES) {
      set
        .manifest(s.id)
        .then((m) => {
          const g = describeStrategy(m).grade
          if (live && g) setGrades((have) => ({ ...have, [s.id]: g }))
        })
        // A manifest that fails only costs its option the grade; choosing it reports the error in the tool.
        .catch(() => undefined)
    }
    return () => {
      live = false
    }
  }, [])
  return grades
}

export default function App() {
  const [view, setView] = useState<View>(() => parseHash(location.hash))
  useEffect(() => {
    const onHash = () => setView(parseHash(location.hash))
    addEventListener('hashchange', onHash)
    return () => removeEventListener('hashchange', onHash)
  }, [])
  // `body.rx-fit` is what locks the window to the tool (index.css); `wide` is the
  // widening /rung3's Learn tab also sets. Layout effects, so the page is locked
  // before its first paint rather than laid out as a document and then again.
  useLayoutEffect(() => {
    document.body.classList.add('wide', 'rx-fit')
    return () => document.body.classList.remove('wide', 'rx-fit')
  }, [])
  const show = (next: View) => {
    setView(next)
    // Replace rather than push: the switches are views of one page.
    history.replaceState(null, '', formatHash(next))
  }
  const { game, tab, strategy } = view
  const grades = useGrades()
  const [about, setAbout] = useState(false)

  return (
    <>
      <TopBar here="solver" />
      <main className="wrap">
        <div className="fit-bar">
          <h1 className="fit-title">Range explorer</h1>
          <div className="seg" role="group" aria-label="Game">
            {GAMES.map((g) => (
              <button key={g.id} type="button" aria-pressed={game === g.id} onClick={() => show({ ...view, game: g.id })}>
                {g.label}
              </button>
            ))}
          </div>
          {game === 'mini' ? (
            <select className="rx-select" aria-label="Strategy" value={strategy} onChange={(e) => show({ ...view, strategy: e.target.value as View['strategy'] })}>
              {STRATEGIES.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.label}
                  {grades[s.id] ? ` · exploitability ${grades[s.id]}` : ''}
                </option>
              ))}
            </select>
          ) : (
            <select className="rx-select" aria-label="Strategy" value="illustrative" disabled>
              <option value="illustrative">Illustrative policy · not a solver’s</option>
            </select>
          )}
          <div className="seg" role="group" aria-label="View">
            {TABS.map((entry) => (
              <button key={entry.id} type="button" aria-pressed={tab === entry.id} onClick={() => show({ ...view, tab: entry.id })}>
                {entry.label}
              </button>
            ))}
          </div>
          <button type="button" className="btn quiet fit-about-btn" aria-expanded={about} onClick={() => setAbout(!about)}>
            About
          </button>
        </div>
        {about && <About game={game} onClose={() => setAbout(false)} />}

        {game === 'full' ? <FullRange tab={tab} /> : <MiniRange tab={tab} strategy={strategy} onStrategy={(s) => show({ ...view, strategy: s })} fit />}
      </main>
      <Footer />
    </>
  )
}
