/**
 * Both seats: the other seat's range beside yours, theirs already filtered
 * by what they did on the flop (their betting range when they bet, their
 * checking range when they checked), and over them your picked
 * region's showdown-now equity against their whole range, split into the two
 * halves and the scoop proxy (inner × outer, the halves treated as
 * independent — they are not, so it is a proxy and is labelled one). Under
 * it the filmstrip: the lead-up as a strip of range thumbnails, one per
 * event, so the hand so far reads as two ranges shrinking.
 *
 * Card removal between the seats is ignored: each seat's range is sampled
 * from the same 49 cards. The page says so.
 */

import { useMemo, useState } from 'react'

import type { Cell, GridView } from '../engine/aggregate'
import type { Node } from '../engine/policy'
import { dominant } from './Grid'
import type { GameUI } from './game'
import { pct, pct0 } from './bars'
import type { VillainAct } from './Score'

export interface Equity {
  inner: number
  outer: number
  total: number
  scoop: number
  scooped: number
}

type Region = { row: number; col: number }

/**
 * A thumbnail of the two-half grid, in the matrix's own row order: depth =
 * `weight(cell)`, colour = the cell's dominant action (or ink when `plain`).
 * With `onPick` every region is a button that hovering, focusing or pressing
 * picks, and `picked` is outlined.
 */
export function Thumb({ game, view, weight, plain, picked, onPick }: { game: GameUI; view: GridView; weight: (c: Cell) => number; plain?: boolean; picked?: Region | null; onPick?: (p: Region) => void }) {
  const max = Math.max(1e-9, ...view.cells.flat().map(weight))
  return (
    <div className="heat" style={{ gridTemplateColumns: `repeat(${game.cols.length}, minmax(0, 1fr))` }}>
      {game.rows.map((r, i) =>
        game.cols.map((k, j) => {
          const c = view.cells[i][j]
          const key = `${i}-${j}`
          if (c.n === 0) return <i key={key} className="void" />
          const a = Math.pow(weight(c) / max, 0.5)
          const ink = plain ? 'var(--ink)' : `var(--rx-${dominant(c)})`
          const style = { background: `color-mix(in srgb, ${ink} ${(5 + 85 * Math.min(1, a)).toFixed(0)}%, var(--paper-2))` }
          const name = `${r.label} × ${k.label} · ${pct(c.share)}`
          if (!onPick) return <i key={key} style={style} title={name} />
          const on = picked?.row === i && picked.col === j
          const pick = () => onPick({ row: i, col: j })
          return <button key={key} type="button" className={on ? 'hov' : ''} style={style} aria-label={name} aria-pressed={on} onMouseEnter={pick} onFocus={pick} onClick={pick} />
        }),
      )}
    </div>
  )
}

/** The region with the most of the range in it, where the comparison opens before anything is picked. */
export function largestRegion(view: GridView): Region {
  let best = { row: 0, col: 0 }
  view.cells.forEach((cells, row) =>
    cells.forEach((c, col) => {
      if (c.share > view.cells[best.row][best.col].share) best = { row, col }
    }),
  )
  return best
}

/**
 * The two ranges side by side, for both games: the picked region's equity in
 * one line over the two maps, and the row names between them, since the maps
 * share their rows. `region`: the picked region; `figures`: its equities by
 * name, the first set large, null where one cannot be scored yet; `note`:
 * what the equities leave out; `left`, `right`: each map with its heading.
 */
export function SideBySide({ game, region, figures, note, left, right }: { game: GameUI; region: Region; figures: readonly (readonly [string, number | null])[]; note: string; left: { title: string; map: React.ReactNode }; right: { title: string; map: React.ReactNode } }) {
  const axis = (
    <div className="vs-axis">
      <span>{game.cols[0].label}</span>
      <span>with the board →</span>
      <span>{game.cols[game.cols.length - 1].label}</span>
    </div>
  )
  // Twice: between the maps where they stand side by side, and beside the second where a phone stacks them.
  const names = (cls: string) => (
    <div className={cls}>
      <div className="lbl">hand alone ↓</div>
      <div className="vs-rows">
        {game.rows.map((r) => (
          <span key={r.label}>{r.label}</span>
        ))}
      </div>
      <div className="vs-axis" />
    </div>
  )
  return (
    <>
      <div className="vs-read">
        <p className="vs-name">
          <b>
            {game.rows[region.row].label} <span>×</span> {game.cols[region.col].label}
          </b>
          <small>against their range, if the hands were shown now</small>
        </p>
        <dl>
          {figures.map(([name, v]) => (
            <div key={name}>
              <dt>{name}</dt>
              <dd>{v === null ? '—' : pct0(v)}</dd>
            </div>
          ))}
        </dl>
        <p className="vs-note">Point at or press a region of the second map. {note}</p>
      </div>
      <div className="vs">
        <div className="side">
          <div className="lbl">{left.title}</div>
          {left.map}
          {axis}
        </div>
        {names('names')}
        {names('names again')}
        <div className="side">
          <div className="lbl">{right.title}</div>
          {right.map}
          {axis}
        </div>
      </div>
    </>
  )
}

export function Versus({
  game,
  mine,
  theirs,
  node,
  villainAct,
  equityOf,
  throwsMine,
  throwsTheirs,
}: {
  game: GameUI
  mine: GridView
  theirs: GridView
  node: Node
  villainAct: VillainAct
  /** equity of one of your cells against their filtered range */
  equityOf: (row: number, col: number) => Equity
  throwsMine: number[]
  throwsTheirs: number[]
}) {
  const INNER_ROWS = game.rows
  const OUTER_COLS = game.cols
  const [picked, setPicked] = useState<Region | null>(null)
  const theirWeight = (c: Cell) => c.share * (villainAct === 'pot' ? c.p : c.c)
  const myWeight = (c: Cell) => c.share * c.c
  const theirKept = theirs.all[villainAct === 'pot' ? 'p' : 'c']
  // A new flop can empty the picked region; the comparison then returns to the largest.
  const region = picked && mine.cells[picked.row][picked.col].n > 0 ? picked : largestRegion(mine)
  const eq = useMemo(() => equityOf(region.row, region.col), [equityOf, region.row, region.col])
  const yourAct = node === 'facing' ? 'call' : 'check'

  return (
    <div className="versus">
      <SideBySide
        game={game}
        region={region}
        figures={[
          ['equity', eq.total],
          ['inner', eq.inner],
          ['outer', eq.outer],
          ['scoop', eq.scoop],
          ['scooped', eq.scooped],
        ]}
        note="No draws played out; scoop is inner × outer; card removal ignored."
        left={{ title: `Seat 0, ${villainAct === 'pot' ? 'betting' : 'checking'} range`, map: <Thumb game={game} view={theirs} weight={theirWeight} plain /> }}
        right={{ title: 'You, by action', map: <Thumb game={game} view={mine} weight={(c) => c.share} picked={region} onPick={setPicked} /> }}
      />

      <div className="lbl" style={{ marginTop: 22 }}>
        the hand so far, as ranges
      </div>
      <div className="film">
        <Frame who="deal · flop" what="both ranges" kept="100%">
          <Thumb game={game} view={mine} weight={(c) => c.share} plain />
        </Frame>
        <Frame who="seat 0" what={villainAct === 'pot' ? 'bets pot' : 'checks'} cls={villainAct === 'pot' ? 'p' : 'c'} kept={pct0(theirKept)} keptLabel="kept">
          <Thumb game={game} view={theirs} weight={theirWeight} plain />
        </Frame>
        <Frame who="you" what={yourAct} cls="c" kept={pct0(mine.all.c)} keptLabel="kept" now>
          <Thumb game={game} view={mine} weight={myWeight} plain />
        </Frame>
        <Frame who="seat 0 · draw" what="throws" kept="" keptLabel="throw-count mix">
          <ThrowBars t={throwsTheirs} />
        </Frame>
        <Frame who="you · draw" what="throw" kept="" keptLabel="throw-count mix">
          <ThrowBars t={throwsMine} />
        </Frame>
        <Frame who="turn" what="not trained" kept="—">
          <div className="heat" style={{ gridTemplateColumns: `repeat(${OUTER_COLS.length}, 1fr)` }}>
            {Array.from({ length: INNER_ROWS.length * OUTER_COLS.length }, (_, k) => (
              <i key={k} className="void" />
            ))}
          </div>
        </Frame>
      </div>
    </div>
  )
}

function Frame({ who, what, cls, kept, keptLabel, now, children }: { who: string; what: string; cls?: string; kept: string; keptLabel?: string; now?: boolean; children: React.ReactNode }) {
  return (
    <div className={`frame ${now ? 'now' : ''}`}>
      <div className="who">{who}</div>
      <div className={`what ${cls ?? ''}`}>
        <b>{what}</b>
      </div>
      {children}
      <div className="kept">
        <span>{keptLabel ?? ''}</span>
        <b>{kept}</b>
      </div>
    </div>
  )
}

function ThrowBars({ t }: { t: number[] }) {
  return (
    <div className="throwbars" aria-label="how many cards the range throws, stand pat through five">
      {t.map((v, k) => (
        <i key={k} style={{ height: `${Math.max(4, v * 100)}%`, background: `color-mix(in srgb, var(--ink) ${(30 + k * 13).toFixed(0)}%, var(--paper-2))` }} title={`${k === 0 ? 'stand pat' : `throw ${k}`} ${pct0(v)}`} />
      ))}
    </div>
  )
}
