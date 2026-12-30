/**
 * Learn's grid, the solver page's drawing: six kinds of hand down the side,
 * how they fit the board across the top. A box's colours are its mix and its
 * height is how many hands it holds. The heads are the two filters: ticking a
 * row or a column keeps only the ticked ones, and the rest fade.
 */

import { useRef, useState } from 'react'

import type { Cell } from '../../../../solver-viz/src/engine/aggregate'
import { toggled } from '../../../../solver-viz/src/ui/Filters'
import type { MiniModel } from '../../../../solver-viz/src/ui/useMiniRange'
import { mixPct, mixWords, sharePct } from '../../spot'
import { MixBar, MixText, ROWS, columns } from './parts'
import type { Spot } from './useSpot'

/** In: a share and the largest of the whole range, so a filter moves no bar it keeps. Out: how much of its box a bar fills. The root keeps a 40-to-1 spread readable. */
const fillOf = (share: number, largest: number): number => Math.max(0.14, Math.sqrt(share / largest))

/** In: arrow keys in a grid of `[data-at="row,col"]` boxes. Out: nothing; moves the focus to the next box that can take it. */
function onArrows(e: React.KeyboardEvent<HTMLElement>): void {
  const step = { ArrowUp: [-1, 0], ArrowDown: [1, 0], ArrowLeft: [0, -1], ArrowRight: [0, 1] }[e.key]
  const at = (e.target as HTMLElement).dataset.at?.split(',').map(Number)
  if (!step || !at) return
  e.preventDefault()
  for (let r = at[0] + step[0], c = at[1] + step[1]; r >= -1 && r < 6 && c >= -1 && c < 7; r += step[0], c += step[1]) {
    const next = e.currentTarget.querySelector<HTMLButtonElement>(`[data-at="${r},${c}"]:not(:disabled)`)
    if (next) return next.focus()
  }
}

/** In: the model, the spot (null before the first answer), the action to single out and what opening a box does. Out: the grid with its two filters. */
export function Grid({ model, spot, preview, onOpen }: { model: MiniModel; spot: Spot | null; preview: string | null; onOpen: () => void }) {
  const { rows, setRows, cols, setCols, pin, setPin } = model
  const [stop, setStop] = useState('0,-1')
  const box = useRef<HTMLDivElement>(null)
  const { title, cols: names } = columns(spot?.board.length ?? 1)
  const actions = spot?.actions ?? []
  const largest = spot ? Math.max(...spot.whole.cells.flat().map((c) => c.share)) || 1 : 1
  const narrowed = rows !== null || cols !== null || model.held.length > 0
  /** In: a place. Out: what makes its box one Tab stop among all the grid's boxes. */
  const rove = (at: string) => ({ 'data-at': at, tabIndex: at === stop ? 0 : -1, onFocus: () => setStop(at) })
  /** In: a head's cell in view and in the whole range. Out: the one to print: a head filtered off keeps its own numbers, faded. */
  const headOf = (inView: Cell | undefined, whole: Cell | undefined): Cell | undefined => (inView && inView.n > 0 ? inView : whole)

  const clear = () => { setRows(null); setCols(null); model.held.forEach(model.toggleHeld); box.current?.querySelector<HTMLElement>('[data-at="0,-1"]')?.focus({ preventScroll: true }) }

  return (
    <div className="grid" ref={box} role="group" aria-label={`Your three cards, by ${title.toLowerCase()}. Arrow keys move.`} data-cols={names.length} data-preview={preview ?? undefined} onKeyDown={onArrows} style={{ '--cols': names.length } as React.CSSProperties}>
      <p className="axis">Your three cards</p>
      <p className="axis across">
        <span>{title}</span>
        {narrowed && spot ? (
          <span role="status">{sharePct(spot.view.all.share)} of hands in view <button type="button" className="textbtn" onClick={clear}>Show all</button></span>
        ) : <span className="hint">Taller bar, more hands</span>}
      </p>
      <span />
      {names.map((c, j) => {
        const cell = headOf(spot?.view.cols[j], spot?.whole.cols[j])
        const off = cols !== null && !cols.has(j)
        return (
          <button key={c.label} type="button" className="colhead" title={c.long} data-off={off || undefined} aria-pressed={cols?.has(j) ?? false} disabled={!spot}
            aria-label={`Keep ${c.label.toLowerCase()}${cell ? `: ${sharePct(cell.share)} of hands` : ''}`} onClick={() => setCols(toggled(cols, j, names.length))} {...rove(`-1,${j}`)}>
            <b><i className="tick" />{c.label}</b>
            <small>{cell ? <>{sharePct(cell.share)}<span> of hands</span></> : '\u00a0'}</small>
            <MixBar mix={cell && cell.share > 0 ? cell : null} actions={actions} />
          </button>
        )
      })}
      {ROWS.map((r, i) => {
        const cell = headOf(spot?.view.rows[i], spot?.whole.rows[i])
        const offRow = rows !== null && !rows.has(i)
        return [
          <button key={r.label} type="button" className="rowhead" title={r.long} data-off={offRow || undefined} aria-pressed={rows?.has(i) ?? false} disabled={!spot}
            aria-label={`Keep ${r.label.toLowerCase()}${cell && cell.share > 0 ? `: ${sharePct(cell.share)} of hands; ${mixWords(actions, cell)}` : ''}`} onClick={() => setRows(toggled(rows, i, ROWS.length))} {...rove(`${i},-1`)}>
            <b><i className="tick" />{r.label}</b>
            <small>{cell ? `${sharePct(cell.share)} of hands` : '\u00a0'}</small>
            <MixBar mix={cell && cell.share > 0 ? cell : null} actions={actions} />
            {cell && cell.share > 0 ? <MixText mix={cell} actions={actions} /> : <span className="mixtext">{cell && cell.n > 0 ? 'never gets here' : '\u00a0'}</span>}
          </button>,
          ...names.map((c, j) => {
            const inView = spot?.view.cells[i][j]
            const whole = spot?.whole.cells[i][j]
            const at = `${i},${j}`
            if (!whole || whole.n === 0) return <span key={at} className="box none" />
            const off = !inView || inView.n === 0
            const shown = off ? whole : inView
            const on = pin?.row === i && pin.col === j
            const top = actions.reduce((a, b) => (shown[b.slot] > shown[a.slot] ? b : a))
            const text = mixPct(actions.map((a) => shown[a.slot]))[actions.indexOf(top)]
            return (
              <button key={at} type="button" className="box" disabled={off} data-off={off || undefined} data-never={shown.share === 0 || undefined} aria-pressed={on}
                aria-label={`${r.label}, ${c.label.toLowerCase()}: ${sharePct(shown.share)} of hands; ${shown.share > 0 ? mixWords(actions, shown) : 'never gets here'}`}
                title={shown.share > 0 ? `${shown.n} private states · ${mixWords(actions, shown)}` : `${shown.n} private states · never gets here`}
                onClick={() => { setPin(on ? null : { row: i, col: j }); if (!on) onOpen() }} {...rove(at)}>
                <MixBar mix={shown.share > 0 ? shown : null} actions={actions} fill={fillOf(shown.share, largest)} />
                {shown.share > 0 && <span className="words"><b><span>{top.short} </span>{text}</b><small>{sharePct(shown.share)}<span> of hands</span></small></span>}
              </button>
            )
          }),
        ]
      })}
    </div>
  )
}
