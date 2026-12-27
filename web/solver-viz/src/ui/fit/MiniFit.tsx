/**
 * Mini-drawmaha's range explorer in the one-window shell (`Shell.tsx`):
 * the page's panels built as tiles from the model (`useMiniRange`), the
 * same components and the same numbers the scrolling three columns of
 * `MiniRange.tsx` draw, so the two pages can differ in where a figure sits
 * and never in what it is.
 *
 * Four things are different from the scrolling page:
 *
 * - The two filter lists are gone and the grid's own headers filter (a
 *   press on a row or column header keeps it). The lists repeated the
 *   headers' shares and took thirteen rows.
 * - The strategy's radio list is gone; the select in the page's bar is the
 *   same switch, and "This spot" still quotes the grade of the strategy
 *   showing.
 * - The sentence under each panel and the paragraph at the page's foot are
 *   in one sheet the bar's "About" opens (`About.tsx`).
 * - The ribbon and the plane are drawn at the size of their tile.
 */

import { MixBar, actionWord, count, pct, pct0 } from '../bars'
import { Deck } from '../Deck'
import { DrawBoard } from '../DrawBoard'
import { Grid } from '../Grid'
import type { TabId } from '../hash'
import { Ledger } from '../Ledger'
import { MiniVersus } from '../MiniVersus'
import { Panes } from '../Panes'
import { Plane } from '../Plane'
import { Ribbon } from '../Ribbon'
import { Sheet } from '../Sheet'
import { HandScore } from '../sofar'
import { SpotHead } from '../SpotHead'
import { HeldSlots, Selected, Stats } from '../Tool'
import { PLANE_BINS, THROW_OPTIONS, type MiniModel } from '../useMiniRange'
import { Shell, Stage, Tile } from './Shell'

/**
 * `tab`: your range or range vs range; `model`: the page's state and
 * figures.
 * Returns the tool, sized by the sheet to the room under the page's bar.
 * `MiniRange` renders it in place of its three columns when the page asks
 * for one window.
 */
export function MiniFit({ tab, model }: { tab: TabId; model: MiniModel }) {
  const m = model
  const { game, line, current, view, whole, table, isDraw, node, pin } = m
  const versus = tab === 'versus'
  const pinned = !versus && !isDraw && view && current && pin && pin.row >= 0 && pin.col >= 0 ? pin : null
  // The figures of a betting decision; a draw has no fold / call / pot mix to chart.
  const charts = !versus && !isDraw && view && table && current ? { view, table, current } : null

  const hand = (
    <Tile name="hand" title="Hand so far" aside={`pot ${m.pot}`} scroll>
      <HandScore game={game} line={line} onLine={m.onLine} picking={m.picking} onPick={m.setPicking} shares={m.shares} />
    </Tile>
  )

  const main = (
    <div className="fit-main" data-panel="main">
      <SpotHead title={m.title} sub={m.sub} error={m.loadError} node={node} all={!versus && current && whole && !isDraw ? whole.all : null} opened={versus ? null : m.opened} onOpen={m.setOpened} sort={versus ? null : m.sort} onSort={m.setSort}>
        {!versus && current && isDraw && m.shares && (
          <span className="mixkey">
            <span className="c">
              <i />
              stand pat <b>{pct0(m.shares['0'] ?? 0)}</b>
            </span>
            <span className="p">
              <i />
              throw one <b>{pct0(m.shares['1'] ?? 0)}</b>
            </span>
          </span>
        )}
      </SpotHead>
      {m.status && <p className="rx-status">{m.status}</p>}
      {!versus && m.full && view && current && view.all.n > 0 && view.all.share === 0 && (
        <div className="handanswer">
          <span className="lbl">Your hand</span>
          <span className="nums">The strategy never brings this hand here: its reach is zero.</span>
        </div>
      )}
      {!versus && m.full && view && current && !isDraw && view.all.n > 0 && view.all.share > 0 && (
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
            {m.handRow >= 0 && table && (
              <>
                {' '}
                · inner equity <b>{pct0(table.eqI[m.handRow])}</b>
                {table.eqO && (
                  <>
                    {' '}
                    · outer <b>{pct0(table.eqO[m.handRow])}</b>
                  </>
                )}
              </>
            )}
          </span>
        </div>
      )}
      <Stage rows={game.rows.length}>
        {(dense) => (
          <>
            {versus ? (
              whole && m.theirsView && current ? (
                <MiniVersus model={m} />
              ) : (
                <p className="fit-wait">{m.waiting}</p>
              )
            ) : view && table && current ? (
              isDraw ? (
                <DrawBoard game={game} options={THROW_OPTIONS} table={m.draws ?? []} hand={m.handThrow} fullHint="Place three cards from the deck to see which of them is thrown." />
              ) : (
                <Grid game={game} view={view} node={node} rows={m.rows} cols={m.cols} pin={pinned} onPin={m.setPin} onRows={m.setRows} onCols={m.setCols} dense={dense} />
              )
            ) : (
              <p className="fit-wait">{m.waiting}</p>
            )}
            {!versus && m.opened === 'panes' && view && (
              <Sheet title="One map per action" onClose={() => m.setOpened(null)}>
                <Panes game={game} view={view} node={node} />
              </Sheet>
            )}
          </>
        )}
      </Stage>
    </div>
  )

  const spot =
    pinned && view ? (
      <section className="fit-tile fit-spot" data-panel="spot">
        <Selected
          name={
            <>
              {game.rows[pinned.row].label} <span>×</span> {game.cols[pinned.col].label}
            </>
          }
          cell={view.cells[pinned.row][pinned.col]}
          node={node}
          noun="Private states"
          onClear={() => m.setPin(null)}
        />
      </section>
    ) : (
      <Tile name="spot" title="This spot">
        <Stats
          rows={[
            ['Private states', current ? count(current.mine.n) : '—'],
            ['In view', view && current ? pct(view.all.share) : '—'],
            ['Pot', String(m.pot)],
            ['Halves scored', current ? (current.spot.board.length === 1 ? 'inner only' : 'both') : '—'],
            // The bar's select names the strategy; its grade is the one figure of it this tile repeats, across both columns.
            ['Exploitability', m.words?.grade ? `${m.words.grade} chips/hand` : m.words ? 'ungraded' : '—'],
          ]}
        />
      </Tile>
    )

  const deck = (
    <Tile
      name="deck"
      title="Deck"
      aside={
        view && current ? (
          <>
            <b>{m.mask ? pct(view.all.share) : '100%'}</b> of the range in view
          </>
        ) : undefined
      }
    >
      <div className="rx-held">
        <HeldSlots game={game} held={m.held} onUnhold={m.toggleHeld} />
        <span className="rx-held-n">
          {view && current ? (
            <>
              build a hand: {m.held.length} of 3 placed · {count(m.mask ? view.all.n : current.mine.n)} of {count(current.mine.n)} states
            </>
          ) : (
            '—'
          )}
        </span>
      </div>
      {m.deck ? <Deck game={game} board={line.board2 === null ? [line.board1] : [line.board1, line.board2]} held={m.held} potLift={m.deck.potLift} onToggle={m.toggleHeld} /> : null}
    </Tile>
  )

  return (
    <Shell
      node={isDraw ? 'open' : node}
      versus={versus}
      // The options' shares arrive after the line does and make the path's foot taller.
      handKey={`${JSON.stringify(line)}|${m.shares ? 1 : 0}`}
      hand={hand}
      deck={deck}
      main={main}
      spot={spot}
      ribbon={
        charts && (
          <Tile name="ribbon" title="Strength ribbon">
            <Ribbon bins={m.ribbonBins} classes={game.rows.map((r, i) => ({ label: r.label, cell: charts.view.rows[i] }))} rview={m.rview} onView={m.setRview} percentile={m.rview === 'class' ? null : m.handPct} fill />
          </Tile>
        )
      }
      plane={
        charts && (
          <Tile name="plane" title="The two equities">
            {m.plane ? <Plane cells={m.plane} bins={PLANE_BINS} hand={m.handPoint} fill /> : <p className="fit-wait">Needs both board cards: with one out, only the inner half can be scored.</p>}
          </Tile>
        )
      }
      ledger={
        charts && (
          <Tile name="ledger" title="Ledger · by class" aside={m.sort ? `sorted by ${actionWord(m.sort, node)}` : undefined} scroll>
            <Ledger game={game} view={charts.view} node={node} sort={m.sort} pin={pinned} onPin={m.setPin} examplesFor={m.examplesFor} />
          </Tile>
        )
      }
      note={isDraw ? 'A draw has no fold, call or pot mix to chart; the board at left is the whole answer.' : m.waiting}
    />
  )
}
