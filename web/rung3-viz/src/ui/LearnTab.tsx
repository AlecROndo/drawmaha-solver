/**
 * Learn: the strategy at any spot, in the solver page's frame. The path and
 * the strategy over the tool, the grid at left, the action blocks and the
 * panel at right; or range against range in the same places. The numbers are
 * the range explorer's own model (`solver-viz`'s `useMiniRange`), which reads
 * the exports under `/explorer/` (`EXPORTS_BASE`), one copy on the site. This
 * app's dev server does not serve that path: see the page through
 * `scripts/site/vercel_build.sh` and `scripts/site/serve_site.py`.
 *
 * Which view and which strategy live in the page's hash (`learn.ts`).
 */

import { useState } from 'react'

import type { StrategyId } from '../../../solver-viz/src/mini/strategies'
import { MiniFootnote } from '../../../solver-viz/src/ui/Notes'
import type { LearnView } from '../learn'
import { spotWords } from '../spot'
import { Acts } from './learn/Acts'
import { Grid } from './learn/Grid'
import { Panel, type Tab } from './learn/Panel'
import { Path, SolvedBy } from './learn/Path'
import { Picker } from './learn/Picker'
import { VersusGrids, VersusPanel } from './learn/Versus'
import { Switch } from './learn/parts'
import { useSpot } from './learn/useSpot'

/** Where the range explorer serves the exports; absolute, so it is the same from `/rung3`. */
export const EXPORTS_BASE = '/explorer/'

const VIEWS = [{ id: 'range', label: 'Your range' }, { id: 'versus', label: 'Range vs range' }] as const

/** In: the view and strategy the address names, and what changes them. Out: the page under the top bar. */
export function LearnTab({ view, strategy, onView, onStrategy }: { view: LearnView; strategy: StrategyId; onView: (v: LearnView) => void; onStrategy: (s: StrategyId) => void }) {
  const { model, spot, stale } = useSpot(strategy, EXPORTS_BASE)
  const [tab, setTab] = useState<Tab>('class')
  const [preview, setPreview] = useState<string | null>(null)
  const { decision, picking } = model
  const { who, detail } = spotWords(model.line)
  const which = picking ?? (decision.kind === 'board2' ? 2 : null)
  const over = decision.kind === 'over'
  const versus = view === 'versus' && spot !== null
  /** Out: nothing. Shows the hands of the region just opened; on a phone the panel is below the grid, so it comes into view. */
  const openHands = () => {
    setTab('hands')
    if (matchMedia('(max-width: 959px)').matches) document.querySelector('.tool .panel')?.scrollIntoView({ block: 'start' })
  }
  return (
    <div className="tool learn">
      <h1 className="intro"><b>Mini-drawmaha: every spot, every hand it could hold.</b> Pick an action to follow it. “Solved by” changes the strategy behind the numbers.</h1>
      <div className="learn-top">
        <Path model={model} />
        <Switch label="What the grid shows" choices={VIEWS} value={view} onChange={onView} />
        <SolvedBy manifests={model.manifests} strategy={strategy} onStrategy={onStrategy} />
      </div>
      <div className="learn-body" data-over={over || undefined}>
        <section aria-label="The range at this spot">
          <div className="spot">
            <h2 aria-live="polite">{who} <span>· {detail}</span></h2>
            <p>
              {model.switching && spot ? (model.status ?? 'Loading…') : spot && !which ? <>{spot.whole.all.n} private states · pot <b>{model.pot}</b> · halves scored now: {spot.board.length === 1 ? 'inner only' : 'inner and outer'}</> : <>pot <b>{model.pot}</b></>}
            </p>
          </div>
          <div className="stage">
            {which ? <Picker model={model} which={which} /> : versus ? <VersusGrids model={model} spot={spot} /> : <Grid model={model} spot={spot} preview={preview} onOpen={openHands} />}
            {model.loadError && !which && <div className="failed" role="alert"><span>Couldn't load the strategy.</span><button type="button" className="btn" onClick={model.retry}>Retry</button></div>}
          </div>
        </section>
        <aside aria-label="The answer here">
          <div className="side-in">
            <Acts model={model} spot={spot} stale={stale} onPreview={setPreview} />
            <div className="side-panel" inert={which !== null}>{versus ? <VersusPanel model={model} spot={spot} /> : <Panel model={model} spot={spot} tab={tab} onTab={setTab} />}</div>
          </div>
        </aside>
      </div>
      <p className="under">{which ? 'A card on the board cannot be dealt again.' : over ? `The grid still shows ${spot ? `P${spot.model.current.spot.player}'s` : 'the last'} decision, the last of the hand. Press a step in the path to go back to it.` : `Rows: what the three in hand make. Columns: what two of them make with the board. ${versus ? 'A deeper box is more hands.' : 'A taller bar is more hands. Tick a row or a column to keep only that.'}`}</p>
      <details className="how"><summary>How this page works</summary><p><MiniFootnote /></p></details>
    </div>
  )
}
