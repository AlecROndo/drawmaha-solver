/**
 * The full game's range explorer, in the same one-window shell as
 * mini-drawmaha's (`fit/Shell.tsx`): at left the hand so far (the flop,
 * what seat 0 did, your two decisions) over the deck; in the centre the
 * spot's head over the two-half grid, whose headers filter it, or the draw
 * board at the draw; at right this spot's figures or the selected region,
 * the strength ribbon beside the equity plane, and the ledger. The second
 * tab puts the other seat's range beside yours with the filmstrip at its
 * foot.
 *
 * Everything here is an aggregate over one sampled range: N holdings drawn
 * from the cards unseen on the flop and classified twice. The composition
 * is real to sampling error; the action mix is an illustrative function of
 * each hand's two equities, because the network that will replace it is
 * not trained yet. The status line under the spot's head says so, "This
 * spot" says so, the page's About says so, and nothing pretends otherwise.
 * Mini-drawmaha, the solved game, is `MiniRange.tsx`.
 */

import { useCallback, useMemo, useState } from 'react'

import { density, deckStats, drawTable, examples, gridView, percentileOf, ribbon, type RibbonKey } from '../engine/aggregate'
import { parseBoard, type Card } from '../engine/cards'
import { equityAgainst } from '../engine/equity'
import { EMPTY_FILTER, maskFor, type Filter } from '../engine/filter'
import { mixOfHand, policyFor, throwCounts, throwOfHand, type Node } from '../engine/policy'
import { exactRange, sampleRange } from '../engine/sample'
import { Deck } from './Deck'
import { DrawBoard } from './DrawBoard'
import { Grid, type Pin } from './Grid'
import { Ledger } from './Ledger'
import { Panes } from './Panes'
import { Plane } from './Plane'
import { Ribbon, type RibbonView } from './Ribbon'
import { Score, type Cursor, type HandLine } from './Score'
import { Sheet } from './Sheet'
import { SpotHead, type Opened, type SortKey } from './SpotHead'
import { Versus } from './Versus'
import { MixBar, MixKey, actionWord, count, pct } from './bars'
import { Shell, Stage, Tile } from './fit/Shell'
import { FULL_SAMPLE } from './Notes'
import { HeldSlots, Selected, Stats } from './Tool'
import type { TabId } from '../App'
import { tableOf } from '../engine/table'
import { FULL_GAME } from './game'
import { equitiesOfHand as handEquities } from '../engine/policy'

/** Holdings sampled per seat (`Notes.tsx` holds the number, which the page's About also quotes). */
const N = FULL_SAMPLE
const RIBBON_BINS = 120
const PLANE_BINS = 18
const DEFAULT_BOARD = 'Ks 9s 4d'

/** The throw options of the full game's draw node, as the draw board's columns. */
const THROW_OPTIONS = ['stand pat', 'throw 1', 'throw 2', 'throw 3', 'throw 4', 'throw 5']

export function FullRange({ tab }: { tab: TabId }) {

  // The hand: its board, what seat 0 did, and which of your two decisions is on screen.
  const [line, setLine] = useState<HandLine>({ board: parseBoard(DEFAULT_BOARD), villainAct: 'pot', cursor: 'you' })
  const [boardText, setBoardText] = useState(DEFAULT_BOARD)
  const [boardError, setBoardError] = useState<string | null>(null)
  const onBoard = useCallback((text: string) => {
    setBoardText(text)
    try {
      const board = parseBoard(text)
      setBoardError(null)
      setLine((l) => ({ ...l, board }))
      setFilter(EMPTY_FILTER)
      setPin(null)
    } catch (e) {
      // The range on screen stays the last good one; the error is printed under the field.
      setBoardError(e instanceof Error ? e.message : String(e))
    }
  }, [])
  const node: Node = line.villainAct === 'pot' ? 'facing' : 'open'

  // The two seats' ranges: your sample and theirs, from the same board.
  const sample = useMemo(() => sampleRange(line.board, N, 1), [line.board])
  const other = useMemo(() => sampleRange(line.board, N, 2), [line.board])
  const pol = useMemo(() => policyFor(sample, node), [sample, node])
  const theirOpen = useMemo(() => policyFor(other, 'open'), [other])
  const throws = useMemo(() => throwCounts(sample), [sample])
  const theirThrows = useMemo(() => throwCounts(other), [other])

  // The filter: whole rows, whole columns, and the cards placed from the deck.
  // Held cards are not a mask over the sample — a sample cannot narrow to a
  // hand — but an exact enumeration of every holding that contains them,
  // with equities still measured against the whole sample. `range` is the
  // set every view below is drawn over; `sample` stays the reference.
  const [filter, setFilter] = useState<Filter>(EMPTY_FILTER)
  const held = filter.held
  const range = useMemo(() => (held.length ? exactRange(line.board, held, sample) : sample), [line.board, held, sample])
  const rangePol = useMemo(() => (range === sample ? policyFor(sample, node) : policyFor(range, node)), [range, sample, node])
  const rangeThrows = useMemo(() => (range === sample ? throwCounts(sample) : throwCounts(range)), [range, sample])
  const rowColFilter = useMemo<Filter>(() => ({ rows: filter.rows, cols: filter.cols, held: [] }), [filter.rows, filter.cols])
  const mask = useMemo(() => maskFor(range, rowColFilter), [range, rowColFilter])
  const table = useMemo(() => tableOf(range, rangePol), [range, rangePol])
  const wholeTable = useMemo(() => tableOf(sample, pol), [sample, pol])
  const view = useMemo(() => gridView(table, mask), [table, mask])
  const whole = useMemo(() => gridView(wholeTable, null), [wholeTable])
  const theirs = useMemo(() => gridView(tableOf(other, theirOpen), null), [other, theirOpen])

  const [pin, setPin] = useState<Pin | null>(null)
  const [opened, setOpened] = useState<Opened>(null)
  const [sort, setSort] = useState<SortKey>(null)
  const [rview, setRview] = useState<RibbonView>('class')
  // The key the sorted ribbon and the held hand's percentile read; the class stack reads none.
  const rkey: RibbonKey = rview === 'class' ? 'total' : rview

  // With five cards placed the range is one hand, and a one-slice ribbon says
  // nothing: the ribbon and the plane then show the whole range with the hand
  // marked on it, which is the question they exist to answer.
  const full = held.length === 5
  const ribbonBins = useMemo(() => (full ? ribbon(wholeTable, null, rkey, RIBBON_BINS) : ribbon(table, mask, rkey, RIBBON_BINS)), [full, wholeTable, table, mask, rkey])
  const plane = useMemo(() => (full ? density(wholeTable, null, PLANE_BINS) : density(table, mask, PLANE_BINS)), [full, wholeTable, table, mask])
  const deck = useMemo(() => deckStats(table, mask), [table, mask])
  const draws = useMemo(() => drawTable(table, rangeThrows, 6, mask), [table, rangeThrows, mask])

  // The held hand, when five cards are placed: its own direct answer, not an aggregate.
  const handMix = useMemo(() => (full ? mixOfHand(held, line.board, sample, node) : null), [full, held, line.board, sample, node])
  const handThrow = useMemo(() => (full ? throwOfHand(held, line.board, sample) : null), [full, held, line.board, sample])
  const handPoint = useMemo(() => {
    if (!full) return null
    const eq = handEquities(held, line.board, sample)
    return { inner: eq.eqI, outer: eq.eqO }
  }, [full, held, line.board, sample])
  // The held hand's ribbon key, computed the way the sample's own keys were.
  const handPct = useMemo(() => {
    if (!full || !handPoint || !handMix) return null
    const v = rkey === 'total' ? handMix.eq : rkey === 'inner' ? handPoint.inner : rkey === 'outer' ? handPoint.outer : handPoint.inner * handPoint.outer
    return percentileOf(wholeTable, rkey, v)
  }, [full, handPoint, handMix, rkey, wholeTable])

  const toggleHeld = (c: Card) =>
    setFilter((f) => ({ ...f, held: f.held.includes(c) ? f.held.filter((x) => x !== c) : f.held.length < 5 ? [...f.held, c] : f.held }))

  const examplesFor = useCallback((row: number, col: number) => examples(table, mask, row, col, 5), [table, mask])

  const equityOf = useCallback(
    (row: number, col: number) => {
      const cellMask = new Uint8Array(sample.n)
      for (let i = 0; i < sample.n; i++) cellMask[i] = sample.row[i] === row && sample.col[i] === col && (mask === null || mask[i] === 1) ? 1 : 0
      const weights = line.villainAct === 'pot' ? theirOpen.p : theirOpen.c
      return equityAgainst(sample, cellMask, other, weights)
    },
    [sample, other, mask, theirOpen, line.villainAct],
  )
  const throwMix = (table: { share: number; counts: number[] }[]) => {
    const total = table.reduce((s, r) => s + r.share, 0) || 1
    return [0, 1, 2, 3, 4, 5].map((k) => table.reduce((s, r) => s + r.share * r.counts[k], 0) / total)
  }

  const onCursor = (cursor: Cursor) => {
    setLine((l) => ({ ...l, cursor }))
    setOpened(null)
    setSort(null)
  }

  const facing = node === 'facing'
  const title = line.cursor === 'draw' ? 'Your draw' : facing ? 'You, seat 1, facing a pot bet' : 'You, seat 1, first to act'
  const sub = line.cursor === 'draw' ? 'the flop is settled; how many to throw, and which' : facing ? 'pot 4, 2 to call, a raise is 8' : 'pot 2, check or bet 2'
  const inView = range !== sample ? `${count(Math.round(view.all.share * range.n))} of ${count(range.n)}, exact` : `${count(Math.round(view.all.share * 1906884))} of ${count(1906884)}`

  const versus = tab === 'versus'
  const onYou = line.cursor === 'you'
  const pinned = !versus && onYou && pin && pin.row >= 0 && pin.col >= 0 && view.cells[pin.row][pin.col].n > 0 ? pin : null
  const board = !versus && onYou

  const hand = (
    <Tile name="hand" title="Hand so far" aside={`pot ${facing ? (onYou ? 4 : 6) : 2}`} scroll>
      <Score
        line={line}
        boardText={boardText}
        boardError={boardError}
        onBoard={onBoard}
        onToggleVillain={() => setLine((l) => ({ ...l, villainAct: l.villainAct === 'pot' ? 'check' : 'pot' }))}
        onCursor={onCursor}
      />
    </Tile>
  )

  const main = (
    <div className="fit-main" data-panel="main">
      <SpotHead title={title} sub={sub} node={node} all={board ? whole.all : null} opened={versus ? null : opened} onOpen={setOpened} sort={versus ? null : sort} onSort={setSort}>
        {versus && <MixKey mix={whole.all} node={node} />}
      </SpotHead>
      <p className="rx-status">
        <b>{!versus && !onYou ? 'The throws are illustrative' : 'The action mix is illustrative'}</b>, not a solver’s; the hands are a real sample.
      </p>
      {handMix && board && (
        <div className="handanswer">
          <span className="lbl">Your hand</span>
          <MixBar mix={handMix} h={8} />
          <span className="nums">
            {facing && (
              <>
                fold <b>{Math.round(handMix.f * 100)}%</b> ·{' '}
              </>
            )}
            {facing ? 'call' : 'check'} <b>{Math.round(handMix.c * 100)}%</b> · {actionWord('p', node)} <b>{Math.round(handMix.p * 100)}%</b> · equity <b>{Math.round(handMix.eq * 100)}%</b>
          </span>
        </div>
      )}
      <Stage>
        {(dense) => (
          <>
            {versus ? (
              <Versus
                game={FULL_GAME}
                mine={whole}
                theirs={theirs}
                node={node}
                villainAct={line.villainAct}
                equityOf={equityOf}
                throwsMine={throwMix(drawTable(wholeTable, throws, 6, null))}
                throwsTheirs={throwMix(drawTable(tableOf(other, theirOpen), theirThrows, 6, null))}
              />
            ) : onYou ? (
              <Grid
                game={FULL_GAME}
                view={view}
                node={node}
                rows={filter.rows}
                cols={filter.cols}
                pin={pinned}
                onPin={setPin}
                filter={{ onRows: (rows) => setFilter((f) => ({ ...f, rows })), onCols: (cols) => setFilter((f) => ({ ...f, cols })) }}
                dense={dense}
              />
            ) : (
              <DrawBoard game={FULL_GAME} options={THROW_OPTIONS} table={draws} hand={handThrow && full ? { cards: held, ...handThrow } : null} fullHint="Place five cards from the deck to see which of them are thrown." />
            )}
            {board && opened === 'panes' && (
              <Sheet title="One map per action" onClose={() => setOpened(null)}>
                <Panes game={FULL_GAME} view={view} node={node} />
              </Sheet>
            )}
          </>
        )}
      </Stage>
    </div>
  )

  const spot = pinned ? (
    <section className="fit-tile fit-spot" data-panel="spot">
      <Selected
        name={
          <>
            {FULL_GAME.rows[pinned.row].label} <span>×</span> {FULL_GAME.cols[pinned.col].label}
          </>
        }
        cell={view.cells[pinned.row][pinned.col]}
        node={node}
        noun={range === sample ? 'Sampled holdings' : 'Holdings, exact'}
        onClear={() => setPin(null)}
      />
    </section>
  ) : (
    <Tile name="spot" title="This spot">
      <Stats
        rows={[
          ['Holdings sampled', count(FULL_SAMPLE)],
          ['In view', pct(view.all.share)],
          ['Pot', facing ? (onYou ? '4' : '6') : '2'],
          ['Policy', 'illustrative'],
          // The longest figure, so it is the row the sheet sets across both columns.
          ['Holdings in view', inView],
        ]}
      />
    </Tile>
  )

  const deckTile = (
    <Tile
      name="deck"
      title="Deck"
      aside={
        <>
          <b>{pct(view.all.share)}</b> of {range === sample ? 'the range in view' : 'the holdings with your cards'}
        </>
      }
    >
      <div className="rx-held">
        <HeldSlots game={FULL_GAME} held={held} onUnhold={toggleHeld} />
        <span className="rx-held-n">{held.length === 0 ? 'press a card to hold it' : `${held.length} of 5 placed`}</span>
      </div>
      <Deck game={FULL_GAME} board={line.board} held={held} potLift={deck.potLift} onToggle={toggleHeld} />
    </Tile>
  )

  return (
    <Shell
      node={onYou ? node : 'open'}
      versus={versus}
      handKey={line.cursor}
      hand={hand}
      deck={deckTile}
      main={main}
      spot={spot}
      ribbon={
        board && (
          <Tile name="ribbon" title="Strength ribbon">
            <Ribbon bins={ribbonBins} classes={FULL_GAME.rows.map((r, i) => ({ label: r.label, cell: (full ? whole : view).rows[i] }))} rview={rview} onView={setRview} percentile={rview === 'class' ? null : handPct} />
          </Tile>
        )
      }
      plane={
        board && (
          <Tile name="plane" title="The two equities">
            <Plane cells={plane} bins={PLANE_BINS} hand={handPoint} />
          </Tile>
        )
      }
      ledger={
        board && (
          <Tile name="ledger" title="Ledger · by class" aside={sort ? `sorted by ${actionWord(sort, node)}` : undefined} scroll>
            <Ledger game={FULL_GAME} view={view} node={node} sort={sort} pin={pin} onPin={setPin} examplesFor={examplesFor} />
          </Tile>
        )
      }
      note="A draw has no fold, call or bet mix to chart; the table at left is the whole answer."
    />
  )
}
