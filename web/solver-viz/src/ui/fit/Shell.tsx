/**
 * The range explorer as one window: the arrangement both games are drawn
 * in. At left the hand so far over the deck; in the centre the spot's head
 * over the matrix; at right every figure at once — this spot, the strength
 * ribbon beside the equity plane, the ledger. Nothing on it is reached by
 * scrolling the page; the sheet (`index.css`, "the one-window page") locks
 * the window and divides it between these tiles.
 *
 * This file places panels and computes no number. A game builds its panels
 * (`MiniFit.tsx`, `FullRange.tsx`) as `Tile`s and hands them over; the
 * shell decides where each goes. Every tile carries `data-panel`, the name
 * the browser check finds it by (`scripts/site/solver_fit_check.mjs`): a
 * panel whose box leaves the window, or whose content its box cuts off, is
 * the failure this arrangement exists to prevent.
 */

import { useEffect, useLayoutEffect, useRef, useState } from 'react'

import type { Node } from '../../engine/policy'

/**
 * The height in px a cell's three lines need: its border and padding, its
 * share, its action's word, and the gap and the bar under them, as
 * `index.css` declares them (1 + 8 + 16 + 10.5 + 6 + 3 + 7 + 1 = 52.5).
 * `Shell.test.tsx` reads those declarations and fails if this number stops
 * covering them. A row header fits the same height: a name that wraps to
 * two lines over its bar is 50 px.
 */
export const CELL_NEEDS_PX = 53

/**
 * `row`: the height in px of one class row of the matrix as the browser
 * laid it out, or null before one has been measured.
 * Returns whether that is less than a cell's three lines need, in which
 * case the grid is drawn `dense`. Measured in Chrome at each game's opening
 * spot: in a 1440 × 900 window a row is 95 px for mini-drawmaha's six
 * classes and 55 px for the full game's nine, neither dense; in a
 * 1180 × 680 window they are 58 px and 31 px, and the full game's is dense.
 */
export function denseRows(row: number | null): boolean {
  return row !== null && row < CELL_NEEDS_PX
}

/**
 * `stage`: the box the matrix is drawn in.
 * Returns the height in px of the matrix's first class row, null while no
 * matrix is drawn there (a draw, range vs range, the export still loading).
 * It is the row's own box that is read, not a share worked out from the
 * stage's, so the column headers' height (one line for five columns, three
 * for the full game's eight) is whatever it is. Under the window's lock a
 * row's height is its equal share of what the headers leave and does not
 * depend on what its cells hold, so drawing the grid dense cannot change
 * the number that decided it; on the stacked page a cell is 72 px either
 * way. `Stage` reads it after every render, because the matrix is mounted
 * and unmounted by the game's state, and watches the row for the window
 * changing under it.
 */
function useRowHeight(stage: React.RefObject<HTMLElement | null>): number | null {
  const [height, setHeight] = useState<number | null>(null)
  const watched = useRef<{ row: Element; seen: ResizeObserver } | null>(null)
  useLayoutEffect(() => {
    const row = stage.current?.querySelector('.grid2 .rh') ?? null
    if (row === (watched.current?.row ?? null)) return
    watched.current?.seen.disconnect()
    watched.current = null
    if (!row) {
      setHeight(null)
      return
    }
    // Tenths of a px: finer than the comparison needs, coarse enough that sub-pixel jitter is not a render.
    const read = () => setHeight(Math.round(row.getBoundingClientRect().height * 10) / 10)
    const seen = new ResizeObserver(read)
    seen.observe(row)
    watched.current = { row, seen }
    read()
  })
  useEffect(() => () => watched.current?.seen.disconnect(), [])
  return height
}

/**
 * `name`: the panel's `data-panel`; `title` and `aside`: its small heading
 * and the note at the heading's right; `scroll`: let the body scroll inside
 * the tile (the ledger, whose rows open; the hand, which grows as it is
 * played) instead of being held to it.
 * Returns one tile: a heading on a hairline over a body that takes the rest
 * of the tile's box. Every panel is one of these, so the shell only ever
 * places tiles.
 */
export function Tile({ name, title, aside, scroll, children }: { name: string; title: string; aside?: React.ReactNode; scroll?: boolean; children: React.ReactNode }) {
  return (
    <section className={`fit-tile fit-${name}`} data-panel={name}>
      <h2 className="rx-h">
        <span>{title}</span>
        {aside && <span className="rx-h-aside">{aside}</span>}
      </h2>
      <div className={scroll ? 'fit-body scroll' : 'fit-body'}>{children}</div>
    </section>
  )
}

/**
 * `children`: what is drawn in the centre under the spot's head — the grid,
 * the draw board or the comparison — as a function of whether the grid
 * must be dense.
 * Returns the stage: the box that takes whatever height the head leaves,
 * with the matrix's row measured so the grid can be told when its rows came
 * out short. A sheet the caller renders inside it (the panes) opens over
 * the matrix, not above it, so nothing below moves.
 */
export function Stage({ children }: { children: (dense: boolean) => React.ReactNode }) {
  const ref = useRef<HTMLDivElement>(null)
  const row = useRowHeight(ref)
  return (
    <div className="fit-stage" ref={ref}>
      {children(denseRows(row))}
    </div>
  )
}

/**
 * `node`: whether the decision opens the betting or faces a bet (the sheet
 * turns the mix's middle band from a check into a call by it); `versus`:
 * the range vs range view; `handKey`: any value that changes when the hand
 * so far does; `hand`, `deck`, `spot`, `ribbon`, `plane`, `ledger`: the
 * tiles, the last three null at a spot with no mix to chart, where `note`
 * says why in their place; `main`: the centre panel.
 * Returns the tool. In range vs range there are no figures, so the right
 * column is the spot alone, narrow, and the comparison takes the rest.
 */
export function Shell({
  node,
  versus,
  handKey,
  hand,
  deck,
  main,
  spot,
  ribbon,
  plane,
  ledger,
  note,
}: {
  node: Node
  versus: boolean
  handKey: unknown
  hand: React.ReactNode
  deck: React.ReactNode
  main: React.ReactNode
  spot: React.ReactNode
  ribbon: React.ReactNode
  plane: React.ReactNode
  ledger: React.ReactNode
  note?: React.ReactNode
}) {
  // The hand grows downward as it is played, and its foot is where the next decision's options
  // are: in a window too short for the whole path, keep the foot in view whenever the hand moves.
  const root = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const path = root.current?.querySelector('.fit-hand .fit-body.scroll')
    if (path) path.scrollTop = path.scrollHeight
  }, [handKey])

  const figures = ribbon || plane || ledger
  return (
    <div className={versus ? 'rx rx-fit fit-vs' : 'rx rx-fit'} data-node={node} ref={root}>
      <div className="fit-left">
        {hand}
        {deck}
      </div>
      {main}
      <div className="fit-side">
        {spot}
        {figures ? (
          <>
            <div className="fit-pair">
              {ribbon}
              {plane}
            </div>
            {ledger}
          </>
        ) : (
          !versus && note && <p className="fit-wait">{note}</p>
        )}
      </div>
    </div>
  )
}
