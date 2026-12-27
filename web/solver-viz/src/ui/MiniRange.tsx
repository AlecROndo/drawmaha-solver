/**
 * Mini-drawmaha's range explorer, over a frozen strategy. `/solver` draws it
 * in one window (`fit/MiniFit.tsx`, from the same model); what is laid out
 * in this file is the scrolling form `/rung3`'s Learn tab shows, a tool in
 * three columns. At left, the hand so far as a path with the next decision
 * branching off its foot (`sofar/`), the grid's two filters and the deck
 * that builds a hand. In the centre, the spot's head — who acts, the whole
 * range's mix, the keys that open the panes and sort the ledger — over the
 * two-half grid, or the draw board at a draw. At right, the selected region,
 * this spot's figures, the strength ribbon, the equity plane, the ledger and
 * the strategy switch. The second tab puts the other seat's range beside the
 * actor's with exact showdown equities, across the centre and right.
 *
 * Which strategy is the switch at the foot of the right column (and the
 * select in the page head, the same state; `mini/strategies.ts`): the
 * tabular LCFR average, or Deep CFR at iteration 500 as Π, the policy net,
 * or as the exact average. The switch changes one thing, the export the
 * ranges are read from; the line, the held cards, the filters, the pin and
 * the sort are view state and stay put, which is honest because the three
 * exports enumerate the same states at every spot and differ only in each
 * state's mix. "This spot" names the strategy showing and quotes its graded
 * exploitability, both read from the loaded manifest.
 *
 * Every number is the solver's, read from its export and exact to that
 * export's 1/250 rounding (`mini/range.ts`). The actor's range at a decision
 * is the reach-weighted set of its private states: every physical hole (and
 * discard) it could hold, weighted by the product of its own action
 * probabilities along the line. The other seat's range is the
 * same for the other seat. Equities are showdown-now between the two
 * ranges with card removal: at round 2 both halves, exactly; with one board
 * card only the inner half can be scored, so the outer equity, the plane
 * and the scoop are absent and the page says so.
 */

import type { Cell, GridView } from '../engine/aggregate'
import { STRATEGIES, type StrategyId, describeStrategy, strategyChoice } from '../mini/strategies'
import { MixBar, actionWord, count, pct, pct0 } from './bars'
import { Deck } from './Deck'
import { DrawBoard } from './DrawBoard'
import { Filters } from './Filters'
import { MiniFit } from './fit/MiniFit'
import { Grid } from './Grid'
import type { TabId } from './hash'
import { Ledger } from './Ledger'
import { MiniFootnote } from './Notes'
import { MiniVersus } from './MiniVersus'
import { Panes } from './Panes'
import { Plane } from './Plane'
import { Ribbon } from './Ribbon'
import { Sheet } from './Sheet'
import { HandScore } from './sofar'
import { SpotHead } from './SpotHead'
import { HeldSlots, Section, Selected, Stats } from './Tool'
import { PLANE_BINS, THROW_OPTIONS, useMiniRange } from './useMiniRange'

/**
 * `tab`: your range or range vs range; `strategy` / `onStrategy`: the export
 * showing and the switch that changes it (the page's hash owns it);
 * `base`: where the exports live, with its trailing slash — this app's own
 * base URL here, `/solver/` when `/rung3` hosts the same view, so one copy of
 * the data serves both pages, read once when the view mounts; `fit`: draw
 * the tool in one window (`fit/MiniFit.tsx`) and not as the scrolling three
 * columns below.
 * Returns the tool. `/solver` asks for one window; `/rung3`'s Learn tab, a
 * tab of a page that scrolls, takes the three columns.
 */
export function MiniRange({
  tab,
  strategy,
  onStrategy,
  base = import.meta.env.BASE_URL,
  fit = false,
}: {
  tab: TabId
  strategy: StrategyId
  onStrategy: (s: StrategyId) => void
  base?: string
  fit?: boolean
}) {
  const model = useMiniRange(strategy, base)
  const {
    manifests,
    shown,
    loadError,
    line,
    onLine,
    picking,
    setPicking,
    rows,
    setRows,
    cols,
    setCols,
    held,
    toggleHeld,
    pin,
    setPin,
    opened,
    setOpened,
    sort,
    setSort,
    rview,
    setRview,
    game,
    current,
    table,
    mask,
    view,
    whole,
    theirsView,
    ribbonBins,
    plane,
    deck,
    isDraw,
    draws,
    examplesFor,
    full,
    handRow,
    handPct,
    handPoint,
    handThrow,
    shares,
    node,
    words,
    pot,
    title,
    sub,
    status,
    waiting,
  } = model

  if (fit) return <MiniFit tab={tab} model={model} />

  const handSoFar = (
    <Section title="Hand so far">
      <HandScore game={game} line={line} onLine={onLine} picking={picking} onPick={setPicking} shares={shares} />
    </Section>
  )
  const deckSection = (
    <Section title="Deck · build a hand">
      <div className="rx-held">
        <HeldSlots game={game} held={held} onUnhold={toggleHeld} />
        <span className="rx-held-n">
          {view && current ? (
            mask ? (
              <>
                <b>{pct(view.all.share)}</b> of the range · {count(view.all.n)} of {count(current.mine.n)} states
              </>
            ) : (
              <>
                <b>100%</b> of the range · {count(current.mine.n)} states
              </>
            )
          ) : (
            '—'
          )}
        </span>
      </div>
      {deck ? <Deck game={game} board={line.board2 === null ? [line.board1] : [line.board1, line.board2]} held={held} potLift={deck.potLift} onToggle={toggleHeld} /> : null}
    </Section>
  )
  const strategySection = (
    <Section title="Strategy">
      <div className="radios rx-strats" role="radiogroup" aria-label="the strategy showing">
        {STRATEGIES.map((s) => {
          const m = manifests[s.id]
          const g = m ? describeStrategy(m).grade : null
          return (
            <label key={s.id}>
              <input type="radio" name="rx-strategy" checked={strategy === s.id} onChange={() => onStrategy(s.id)} />
              <span className="nm">{s.label}</span>
              <span className="v">{g ?? '—'}</span>
            </label>
          )
        })}
      </div>
      <p className="legend-line">The number is each strategy’s exploitability in chips per hand. The spot, your cards and the filters stay; only the strategy under them changes.</p>
    </Section>
  )

  return (
    <>
      <div className={`rx ${tab === 'versus' ? 'rx-vs' : ''}`} data-node={isDraw ? 'open' : node}>
        <aside className="rx-left">
          {handSoFar}
          {tab === 'range' && current && whole && !isDraw && <Filters game={game} whole={whole} rows={rows} cols={cols} onRows={setRows} onCols={setCols} />}
          {deckSection}
        </aside>

        {tab === 'range' ? (
          <>
            <div className="rx-centre">
              <SpotHead title={title} sub={sub} error={loadError} node={node} all={current && whole && !isDraw ? whole.all : null} opened={opened} onOpen={setOpened} sort={sort} onSort={setSort}>
                {current && isDraw && shares && (
                  <span className="mixkey">
                    <span className="c">
                      <i />
                      stand pat <b>{pct0(shares['0'] ?? 0)}</b>
                    </span>
                    <span className="p">
                      <i />
                      throw one <b>{pct0(shares['1'] ?? 0)}</b>
                    </span>
                    <span>which card: the board below, by the hand’s canonical order</span>
                  </span>
                )}
              </SpotHead>
              {status && <p className="rx-status">{status}</p>}

              {opened === 'panes' && view && (
                <Sheet title="One map per action" onClose={() => setOpened(null)}>
                  <Panes game={game} view={view} node={node} />
                </Sheet>
              )}
              {full && view && current && view.all.n > 0 && view.all.share === 0 && (
                <div className="handanswer">
                  <span className="lbl">Your hand</span>
                  <span className="nums">The strategy never brings this hand here: at an earlier decision it took another action with probability one, so its reach is zero.</span>
                </div>
              )}
              {full && view && current && !isDraw && view.all.n > 0 && view.all.share > 0 && (
                <div className="handanswer">
                  <span className="lbl">Your hand</span>
                  <MixBar mix={view.all} h={8} />
                  <span className="nums">
                    {node === 'facing' && (
                      <>
                        fold <b>{pct0(view.all.f)}</b> ·{' '}
                      </>
                    )}
                    {actionWord('c', node)} <b>{pct0(view.all.c)}</b> · pot <b>{pct0(view.all.p)}</b>
                    {handRow >= 0 && table && (
                      <>
                        {' '}
                        · inner equity <b>{pct0(table.eqI[handRow])}</b>
                        {table.eqO && (
                          <>
                            {' '}
                            · outer <b>{pct0(table.eqO[handRow])}</b>
                          </>
                        )}
                      </>
                    )}
                  </span>
                </div>
              )}

              {view && table && current ? (
                isDraw ? (
                  <DrawBoard game={game} options={THROW_OPTIONS} table={draws ?? []} hand={handThrow} fullHint="Place three cards from the deck to see which of them is thrown." />
                ) : (
                  <Grid game={game} view={view} node={node} rows={rows} cols={cols} pin={pin && pin.row >= 0 ? pin : null} onPin={setPin} />
                )
              ) : (
                <p className="legend-line">{waiting}</p>
              )}
            </div>

            <aside className="rx-right">
              {view && current && pin && pin.row >= 0 && pin.col >= 0 && !isDraw && (
                <Selected
                  name={
                    <>
                      {game.rows[pin.row].label} <span>×</span> {game.cols[pin.col].label}
                    </>
                  }
                  cell={view.cells[pin.row][pin.col]}
                  node={node}
                  noun="Private states"
                  onClear={() => setPin(null)}
                />
              )}
              <Section title="This spot">
                <Stats
                  rows={[
                    ['Private states', current ? count(current.mine.n) : '—'],
                    ['Of the range in view', view && current ? pct(view.all.share) : '—'],
                    ['Pot', String(pot)],
                    ['Halves scored now', current ? (current.spot.board.length === 1 ? 'inner only' : 'inner and outer') : '—'],
                    ['Strategy', shown ? strategyChoice(shown).label : '—'],
                    ['Exploitability', words?.grade ? `${words.grade} chips/hand` : words ? 'ungraded' : '—'],
                  ]}
                />
                {words && <p className="legend-line">{words.detail}. Every number here is this strategy’s, enumerated exactly and weighted by reach.</p>}
              </Section>
              {view && table && current && !isDraw && (
                <>
                  <Section title="Strength ribbon">
                    <Ribbon bins={ribbonBins} classes={game.rows.map((r, i) => ({ label: r.label, cell: view.rows[i] }))} rview={rview} onView={setRview} percentile={rview === 'class' ? null : handPct} />
                  </Section>
                  <Section title="The two equities">
                    {plane ? <Plane cells={plane} bins={PLANE_BINS} hand={handPoint} /> : <p className="legend-line">The plane needs both board cards: with one out, only the inner half can be scored.</p>}
                  </Section>
                  <Section title="Ledger · by class" aside={sort ? `sorted by ${actionWord(sort, node)}` : undefined}>
                    <Ledger game={game} view={view} node={node} sort={sort} pin={pin && pin.row >= 0 ? pin : null} onPin={setPin} examplesFor={examplesFor} />
                  </Section>
                </>
              )}
              {strategySection}
            </aside>
          </>
        ) : (
          <div className="rx-wide">
            <SpotHead title={title} sub={sub} error={loadError} node={node} all={null} opened={null} onOpen={() => undefined} sort={null} onSort={() => undefined} />
            {whole && theirsView && current ? <MiniVersus model={model} /> : <p className="legend-line">{waiting}</p>}
            {strategySection}
          </div>
        )}
      </div>

      <p className="foot rx-foot">
        <MiniFootnote />
      </p>
    </>
  )
}

export type { Cell, GridView }
