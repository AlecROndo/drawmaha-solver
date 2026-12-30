/** Range against range: the other player's hands beside the hands of the player to act, and what any region of theirs is worth against the lot. */

import { gridView } from '../../../../solver-viz/src/engine/aggregate'
import type { MiniModel } from '../../../../solver-viz/src/ui/useMiniRange'
import { mixWords, sharePct } from '../../spot'
import { ROWS, columns } from './parts'
import type { Spot } from './useSpot'

const whole = (x: number): string => `${Math.round(x * 100)}%`

/** In: the model and spot. Out: the region in question: the one pointed at, else the most common one, so the numbers beside the grids are never blank. */
function regionOf(model: MiniModel, spot: Spot): { row: number; col: number } {
  if (model.hover && spot.whole.cells[model.hover.row][model.hover.col]?.n > 0) return model.hover
  const cells = spot.whole.cells.flatMap((r, row) => r.map((c, col) => ({ row, col, share: c.share })))
  return cells.reduce((a, b) => (b.share > a.share ? b : a))
}

/** In: the model and spot. Out: the two grids on shared rows, theirs in ink by weight, the actor's in its action colours. */
export function VersusGrids({ model, spot }: { model: MiniModel; spot: Spot }) {
  const { theirs } = spot
  const { setHover } = model
  const { cols } = columns(spot.board.length)
  const player = spot.model.current.spot.player
  const at = regionOf(model, spot)
  const most = (view: ReturnType<typeof gridView>) => Math.max(1e-9, ...view.cells.flat().map((c) => c.share))
  const [mostTheirs, mostMine] = [most(theirs), most(spot.whole)]
  const depth = (share: number, max: number) => 0.05 + 0.85 * Math.sqrt(share / max)
  const heads = (side: string) => cols.map((c) => <span key={`${side}${c.label}`} className="colhead" title={c.long}>{c.label}</span>)
  return (
    <div className="versus" style={{ '--cols': cols.length } as React.CSSProperties}>
      <span />
      <p className="side"><b>P{1 - player}</b> their range here · {spot.model.current.theirs.n} states</p>
      <span />
      <p className="side"><b>P{player}</b> to act · colour is its mix</p>
      <span />{heads('t')}<span />{heads('m')}
      {ROWS.map((r, i) => [
        <span key={r.label} className="rowhead" title={r.long}>{r.label}</span>,
        ...cols.map((c, j) => {
          const cell = theirs.cells[i][j]
          return <span key={`t${j}`} className="vbox" data-none={cell.n === 0 || undefined} title={`${r.label}, ${c.label.toLowerCase()}: ${sharePct(cell.share)} of their hands`}>{cell.n > 0 && <><i style={{ opacity: cell.share > 0 ? 0.55 * depth(cell.share, mostTheirs) : 0 }} /><b>{sharePct(cell.share)}</b></>}</span>
        }),
        <span key="gap" />,
        ...cols.map((c, j) => {
          const cell = spot.whole.cells[i][j]
          if (cell.n === 0) return <span key={`m${j}`} className="vbox" data-none />
          const top = spot.actions.reduce((a, b) => (cell[b.slot] > cell[a.slot] ? b : a))
          const on = at.row === i && at.col === j
          return (
            <button key={`m${j}`} type="button" className="vbox" data-a={top.hue} aria-pressed={on} aria-label={`${r.label}, ${c.label.toLowerCase()}: ${sharePct(cell.share)} of hands; ${cell.share > 0 ? mixWords(spot.actions, cell) : 'never gets here'}`}
              onPointerEnter={() => setHover({ row: i, col: j })} onFocus={() => setHover({ row: i, col: j })} onClick={() => setHover({ row: i, col: j })}>
              <i style={{ opacity: cell.share > 0 ? 0.45 * depth(cell.share, mostMine) : 0 }} /><b>{sharePct(cell.share)}</b>
            </button>
          )
        }),
      ])}
    </div>
  )
}

/** In: the model and spot. Out: the region's exact showdown equity against the other range, half by half, and both ranges class by class. */
export function VersusPanel({ model, spot }: { model: MiniModel; spot: Spot }) {
  const at = regionOf(model, spot)
  const e = spot.equityOf(at.row, at.col)
  const two = spot.board.length === 2
  const { cols } = columns(spot.board.length)
  const player = spot.model.current.spot.player
  const { theirs } = spot
  return (
    <div className="panel vs">
      <div className="scroll" tabIndex={0} aria-label="Equity of one region">
        <div className="pane-head"><div><h2>{ROWS[at.row].label}<span> × {cols[at.col].label}</span></h2><p>{two ? 'showdown equity against their range' : 'inner-half equity against their range'}</p></div></div>
        <p className="figure">{e ? whole(e.outer === null ? e.inner : (e.inner + e.outer) / 2) : '—'}</p>
        <dl>
          <div><dt>Inner half</dt><dd>{e ? whole(e.inner) : '—'}</dd></div>
          <div><dt>Outer half</dt><dd>{e?.outer != null ? whole(e.outer) : '—'}</dd></div>
          <div><dt>Scoop, both halves</dt><dd>{e?.scoop != null ? whole(e.scoop) : '—'}</dd></div>
        </dl>
        <p className="pane-note">{two ? 'Exact: both halves scored, pairs with a shared card skipped.' : 'One board card out: the outer half is not yet scorable.'} Point at a box on the side to act.</p>
        <table>
          <thead><tr><th>Share of the range</th><th>P{1 - player}</th><th>P{player}</th></tr></thead>
          <tbody>{ROWS.map((r, i) => <tr key={r.label}><td>{r.label}</td><td>{sharePct(theirs.rows[i].share)}</td><td>{sharePct(spot.whole.rows[i].share)}</td></tr>)}</tbody>
        </table>
        <p className="pane-note">Their hands given what they have done so far{model.held.length > 0 && ' and the cards you hold'}. Depth is how much of the range a box holds.</p>
      </div>
    </div>
  )
}
