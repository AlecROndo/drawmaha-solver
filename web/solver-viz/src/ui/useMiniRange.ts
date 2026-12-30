/**
 * Everything mini-drawmaha's range explorer knows at one spot, as one hook:
 * the page's state (the line, the held cards, the filters, the pin, the
 * sort, which strategy's export is loaded) and every figure derived from it
 * (the actor's reach-weighted range and the other seat's, the grid's view
 * under the mask, the ribbon's bins, the plane's density, the deck's pot
 * lift, the draw table, the held hand's own answers, the head's words).
 *
 * It is a hook and not part of a component because more than one page draws
 * it: `/explorer`'s one window (`fit/MiniFit.tsx`) and Learn
 * (`rung3-viz/src/ui/learn/`) are arrangements of the same numbers, and an
 * arrangement that computed its own could disagree with its neighbour.
 * Nothing here draws.
 *
 * Every number is the solver's, read from its export and exact to that
 * export's 1/250 rounding (`mini/range.ts`). The actor's range at a decision
 * is the reach-weighted set of its private states: every physical hole (and
 * discard) it could hold, weighted by the product of its own action
 * probabilities along the line. The other seat's range is the same for the
 * other seat. Equities are showdown-now between the two ranges with card
 * removal: at round 2 both halves, exactly; with one board card only the
 * inner half can be scored, so the outer equity, the plane and the scoop are
 * absent and the views say so.
 */

import { useCallback, useEffect, useMemo, useState } from 'react'

import { type RibbonKey, deckStats, density, drawTable, examples, gridView, keyValue, percentileOf, ribbon } from '../engine/aggregate'
import type { Node } from '../engine/policy'
import type { RangeTable } from '../engine/table'
import { type MiniCard, MINI_SUIT_GLYPH, miniGlyph, parseMini } from '../mini/cards'
import { drawOrder } from '../mini/canonical'
import { MiniData, type MiniIndex } from '../mini/data'
import type { MiniSpot } from '../mini/points'
import { type MiniRange as Range, equities, reachRange } from '../mini/range'
import { MINI_INNER_ROWS, MINI_R1_COLS, MINI_R2_COLS } from '../mini/regions'
import { STRATEGIES, Strategies, type StrategyId, describeStrategy, strategyChoice } from '../mini/strategies'
import type { GameUI } from './game'
import type { Pin } from './Grid'
import { type MiniLine, decisionOf, linesOf, nextOptions } from './MiniScore'
import type { RibbonView } from './Ribbon'
import { headOf } from './sofar/steps'
import type { Opened, SortKey } from './SpotHead'

const RIBBON_BINS = 60
export const PLANE_BINS = 12
export const THROW_OPTIONS = ['stand pat', 'throw low', 'throw mid', 'throw top']

/** The 15-card game as the shared views see it: 6 rows, 5 or 7 columns, three to a hand. */
function miniGame(boardCards: 1 | 2): GameUI {
  return {
    rows: MINI_INNER_ROWS,
    cols: boardCards === 1 ? MINI_R1_COLS : MINI_R2_COLS,
    handSize: 3,
    deck: {
      ranks: ['6', '5', '4', '3', '2'],
      suits: MINI_SUIT_GLYPH.map((glyph) => ({ glyph })),
      // rank index 0 is the six = engine rank 4; suits c d h = 0..2
      cardAt: (rankIndex, suitIndex) => (4 - rankIndex) * 3 + suitIndex,
    },
    label: (c) => miniGlyph(c),
  }
}

/** The actor's range and the other seat's, with the equities between them, at one spot, under one export. */
interface Ranges {
  data: MiniData
  spot: MiniSpot
  mine: Range
  theirs: Range
  eq: ReturnType<typeof equities>
}

/** The range as the shared views' table: the mix split into fold / check-call / pot, the equities as computed. */
function tableOf(r: Ranges, boardCards: 1 | 2): RangeTable {
  const { mine, eq } = r
  const n = mine.n
  const w = mine.mix.length / Math.max(1, n)
  const col = (sym: string) => mine.point.actions.indexOf(sym)
  const pick = (sym: string) => {
    const j = col(sym)
    const out = new Float32Array(n)
    if (j >= 0) for (let i = 0; i < n; i++) out[i] = mine.mix[i * w + j]
    return out
  }
  const cards = new Uint8Array(n * 3)
  for (let i = 0; i < n; i++) for (let k = 0; k < 3; k++) cards[i * 3 + k] = mine.cards[i * 4 + k]
  const total = new Float32Array(n)
  for (let i = 0; i < n; i++) total[i] = eq.outer ? (eq.inner[i] + eq.outer[i]) / 2 : eq.inner[i]
  return {
    n,
    rows: MINI_INNER_ROWS.length,
    cols: boardCards === 1 ? MINI_R1_COLS.length : MINI_R2_COLS.length,
    handSize: 3,
    deckSize: 15,
    cards,
    weight: mine.weight,
    row: mine.row,
    col: mine.col,
    f: pick('f'),
    c: pick('c'),
    p: pick('p'),
    eq: total,
    eqI: eq.inner,
    eqO: eq.outer,
  }
}

/** The spot the line stands on, or null when the hand is over or a chance card is owed. */
function spotOf(line: MiniLine): MiniSpot | null {
  const d = decisionOf(line)
  if (d.kind !== 'bet' && d.kind !== 'draw') return null
  const board = line.board2 === null ? [line.board1] : [line.board1, line.board2]
  const draws = d.kind === 'draw' ? line.draws.slice(0, d.player) : line.draws
  return { board, lines: linesOf(line), draws, player: d.player }
}

const spotKey = (s: MiniSpot | null): string => (s === null ? '' : JSON.stringify(s))

/**
 * `strategy`: which export the ranges are read from; `base`: where the
 * exports live, with its trailing slash (this app's base URL, or `/explorer/`
 * when Learn reads it), read once when the view mounts.
 * Returns the model: the state with its setters, and every derived figure
 * the panels draw, null or empty while the export or the range is loading.
 * Called once by whichever page is showing; the panels read it and never
 * compute a number of their own.
 */
export function useMiniRange(strategy: StrategyId, base: string) {
  const [set] = useState(() => new Strategies(base))
  // One more try is one more run of every fetch below; what already loaded is kept.
  const [attempt, setAttempt] = useState(0)
  const [manifests, setManifests] = useState<Partial<Record<StrategyId, MiniIndex>>>({})
  useEffect(() => {
    let live = true
    for (const s of STRATEGIES) {
      set
        .manifest(s.id)
        .then((m) => live && setManifests((have) => ({ ...have, [s.id]: m })))
        // A sibling's manifest failing only costs its button the grade; choosing it reports the error below.
        .catch(() => undefined)
    }
    return () => {
      live = false
    }
  }, [set, attempt])

  // The data shown is the chosen strategy's; while the next loads, the last stays up and the status line says so.
  const [data, setData] = useState<MiniData | null>(null)
  const [shown, setShown] = useState<StrategyId | null>(null)
  const [dataError, setDataError] = useState<string | null>(null)
  const [rangeError, setRangeError] = useState<string | null>(null)
  const loadError = dataError ?? rangeError
  useEffect(() => {
    let live = true
    setDataError(null)
    set
      .data(strategy)
      .then((d) => {
        if (!live) return
        setData(d)
        setShown(strategy)
      })
      .catch((e: unknown) => live && setDataError(e instanceof Error ? e.message : String(e)))
    return () => {
      live = false
    }
  }, [set, strategy, attempt])
  const switching = shown !== strategy

  const [line, setLine] = useState<MiniLine>({ board1: parseMini('4h'), r1: '', draws: [], board2: null, r2: '' })
  const [picking, setPicking] = useState<1 | 2 | null>(null)
  const [rows, setRows] = useState<ReadonlySet<number> | null>(null)
  const [cols, setCols] = useState<ReadonlySet<number> | null>(null)
  const [held, setHeld] = useState<MiniCard[]>([])
  const [pin, setPin] = useState<Pin | null>(null)
  const [opened, setOpened] = useState<Opened>(null)
  const [sort, setSort] = useState<SortKey>(null)
  const [rview, setRview] = useState<RibbonView>('class')
  // The key the sorted ribbon and the held hand's percentile read; the class stack reads none.
  const rkey: RibbonKey = rview === 'class' ? 'total' : rview
  const [hover, setHover] = useState<Pin | null>(null)

  const decision = decisionOf(line)
  const spot = useMemo(() => spotOf(line), [line])
  const boardCards: 1 | 2 = line.board2 === null ? 1 : 2
  const game = useMemo(() => miniGame(boardCards), [boardCards])

  // A new line resets what was pinned and held; a held card that is now on the board is gone.
  const onLine = (next: MiniLine) => {
    setLine(next)
    setPin(null)
    setSort(null)
    setOpened(null)
    setRows(null)
    setCols(null)
    setHeld((h) => h.filter((c) => c !== next.board1 && c !== next.board2))
  }

  // The ranges at the spot, computed off the main render: the exact enumeration is a few thousand states.
  const [ranges, setRanges] = useState<Ranges | null>(null)
  const [computing, setComputing] = useState(false)
  const key = spotKey(spot)
  useEffect(() => {
    setRangeError(null)
    if (!data || !spot) return
    let live = true
    setComputing(true)
    ;(async () => {
      const mine = await reachRange(data, spot, spot.player, [])
      const theirs = await reachRange(data, spot, (1 - spot.player) as 0 | 1, held)
      const eq = equities(mine, theirs)
      if (live) {
        setRanges({ data, spot, mine, theirs, eq })
        setComputing(false)
      }
    })().catch((e: unknown) => {
      if (live) {
        setRangeError(e instanceof Error ? e.message : String(e))
        setComputing(false)
      }
    })
    return () => {
      live = false
    }
    // `key` stands in for `spot`, which is a fresh object every render.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [data, key, held, attempt])

  // Ranges computed under another export are stale the moment the switch flips: the status line and the numbers must agree.
  const current = ranges && ranges.data === data && spotKey(ranges.spot) === key ? ranges : null
  const table = useMemo(() => (current ? tableOf(current, current.spot.board.length as 1 | 2) : null), [current])

  // The mask: whole rows, whole columns, and the states holding every held card.
  const mask = useMemo(() => {
    if (!current) return null
    if (rows === null && cols === null && held.length === 0) return null
    const m = new Uint8Array(current.mine.n)
    for (let i = 0; i < current.mine.n; i++) {
      if (rows !== null && !rows.has(current.mine.row[i])) continue
      if (cols !== null && !cols.has(current.mine.col[i])) continue
      let ok = true
      for (const h of held) {
        if (current.mine.cards[i * 4] !== h && current.mine.cards[i * 4 + 1] !== h && current.mine.cards[i * 4 + 2] !== h) ok = false
      }
      if (ok) m[i] = 1
    }
    return m
  }, [current, rows, cols, held])

  const view = useMemo(() => (table ? gridView(table, mask) : null), [table, mask])
  const whole = useMemo(() => (table ? gridView(table, null) : null), [table])
  const theirsView = useMemo(() => (current ? gridView(theirTable(current), null) : null), [current])
  const ribbonBins = useMemo(() => (table ? ribbon(table, mask, rkey === 'outer' || rkey === 'scoop' ? (table.eqO ? rkey : 'inner') : rkey, RIBBON_BINS) : []), [table, mask, rkey])
  const plane = useMemo(() => (table && table.eqO ? density(table, mask, PLANE_BINS) : null), [table, mask])
  const deck = useMemo(() => (table ? deckStats(table, mask) : null), [table, mask])
  const isDraw = decision.kind === 'draw'
  const draws = useMemo(() => {
    if (!table || !current || !isDraw) return null
    return drawTable(table, current.mine.mix, 4, mask)
  }, [table, current, isDraw, mask])
  const examplesFor = useCallback((row: number, col: number) => (table ? examples(table, mask, row, col, 6) : []), [table, mask])

  // The held hand's own answers, when all three cards are placed.
  const full = held.length === 3
  const handRow = useMemo(() => {
    if (!full || !current) return -1
    for (let i = 0; i < current.mine.n; i++) if (mask === null || mask[i]) return i
    return -1
  }, [full, current, mask])
  const handPct = useMemo(() => (table && handRow >= 0 ? percentileOf(table, rkey === 'outer' || rkey === 'scoop' ? (table.eqO ? rkey : 'inner') : rkey, keyValue(table, rkey === 'outer' || rkey === 'scoop' ? (table.eqO ? rkey : 'inner') : rkey, handRow)) : null), [table, handRow, rkey])
  const handPoint = useMemo(() => (table && table.eqO && handRow >= 0 ? { inner: table.eqI[handRow], outer: table.eqO[handRow] } : null), [table, handRow])
  const handThrow = useMemo(() => {
    if (!full || !current || !isDraw || !view) return null
    // The three cards in the canonical draw order are what 'throw low / mid / top' point at.
    const order = drawOrder({ hole: held, thrown: [], board: [line.board1] })
    const w = current.mine.mix.length / current.mine.n
    const counts = [0, 0, 0, 0]
    let wsum = 0
    for (let i = 0; i < current.mine.n; i++) {
      if (mask !== null && !mask[i]) continue
      const wi = current.mine.weight[i]
      wsum += wi
      for (let k = 0; k < 4; k++) counts[k] += wi * current.mine.mix[i * w + k]
    }
    if (wsum === 0) return null
    const perCard = held.map((c) => counts[1 + order.indexOf(c)] / wsum)
    return { cards: held, counts: counts.map((v) => v / wsum), perCard }
  }, [full, current, isDraw, view, held, line.board1, mask])

  // The next strip's percentages: the reach-weighted share of the actor's range taking each option.
  const shares = useMemo(() => {
    if (!current) return null
    const out: Record<string, number> = {}
    const w = current.mine.mix.length / current.mine.n
    const sum = (j: number) => {
      let s = 0
      for (let i = 0; i < current.mine.n; i++) s += current.mine.weight[i] * current.mine.mix[i * w + j]
      return s
    }
    if (current.mine.point.draw) {
      const pat = sum(current.mine.point.actions.indexOf('n'))
      out['0'] = pat
      out['1'] = 1 - pat
    } else {
      for (const o of nextOptions(line)) {
        const j = current.mine.point.actions.indexOf(o.key)
        if (j >= 0) out[o.key] = sum(j)
      }
    }
    return out
  }, [current, line])

  const node: Node = current && current.mine.point.actions.includes('f') ? 'facing' : 'open'
  const toggleHeld = (c: MiniCard) => setHeld((h) => (h.includes(c) ? h.filter((x) => x !== c) : h.length < 3 ? [...h, c] : h))

  const equityOf = useCallback(
    (row: number, col: number) => {
      if (!current) return null
      let w = 0
      let inner = 0
      let outer = 0
      let scoop = 0
      for (let i = 0; i < current.mine.n; i++) {
        if (current.mine.row[i] !== row || current.mine.col[i] !== col) continue
        const wi = current.mine.weight[i]
        w += wi
        inner += wi * current.eq.inner[i]
        if (current.eq.outer) outer += wi * current.eq.outer[i]
        if (current.eq.scoop) scoop += wi * current.eq.scoop[i]
      }
      if (w === 0) return null
      return { inner: inner / w, outer: current.eq.outer ? outer / w : null, scoop: current.eq.scoop ? scoop / w : null }
    },
    [current],
  )

  const words = data ? describeStrategy(data.index) : null
  const pot = headOf(line).pot
  const title =
    decision.kind === 'bet'
      ? `Seat ${decision.player} to act, ${node === 'facing' ? 'facing a bet' : 'first to bet'}`
      : decision.kind === 'draw'
        ? `Seat ${decision.player} to draw`
        : decision.kind === 'board2'
          ? 'Board card 2 is owed'
          : decision.why === 'fold'
            ? 'The hand ended on a fold'
            : 'Showdown'
  const sub = decision.kind === 'bet' ? `round ${decision.round}, pot ${pot}` : decision.kind === 'draw' ? `stand pat or throw one, pot ${pot}` : decision.kind === 'board2' ? 'pick it in the hand so far' : `pot ${pot}`
  const status = loadError ? null : !data ? 'Loading the strategy’s export…' : spot === null ? null : computing && !current ? 'Computing the exact range…' : switching ? `Loading ${strategyChoice(strategy).label}…` : null
  const waiting = spot === null ? 'No decision stands here. Rewind with a step, or pick board card 2.' : (status ?? loadError ?? 'Loading…')

  return {
    manifests,
    loadError,
    retry: () => setAttempt((n) => n + 1),
    switching,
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
    hover,
    setHover,
    decision,
    spot,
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
    equityOf,
    words,
    pot,
    title,
    sub,
    status,
    waiting,
  }
}

/** What `useMiniRange` returns: the one object both arrangements of the page are drawn from. */
export type MiniModel = ReturnType<typeof useMiniRange>

/** The other seat's range as a table with no mix: only its weights, regions and equities matter here. */
function theirTable(r: Ranges): RangeTable {
  const t = r.theirs
  const cards = new Uint8Array(t.n * 3)
  for (let i = 0; i < t.n; i++) for (let k = 0; k < 3; k++) cards[i * 3 + k] = t.cards[i * 4 + k]
  const zero = new Float32Array(t.n)
  return {
    n: t.n,
    rows: MINI_INNER_ROWS.length,
    cols: r.spot.board.length === 1 ? MINI_R1_COLS.length : MINI_R2_COLS.length,
    handSize: 3,
    deckSize: 15,
    cards,
    weight: t.weight,
    row: t.row,
    col: t.col,
    f: zero,
    c: zero,
    p: zero,
    eq: zero,
    eqI: zero,
    eqO: null,
  }
}
