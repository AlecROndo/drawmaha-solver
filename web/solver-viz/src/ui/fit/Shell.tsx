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

import { useEffect, useRef } from 'react'

import type { Node } from '../../engine/policy'
import { useBox } from './Measured'

/** The px the matrix's column headers take, and the least a class row needs: a cell's share, action word and bar are 50 px with its padding, and so is a row header whose name wraps to two lines over its bar. */
const GRID = { head: 70, row: 50 } as const

/**
 * `stage`: the height in px of the box the matrix is drawn in, or null
 * before it is measured; `rows`: how many classes the matrix has.
 * Returns whether each row gets less than a cell's three lines need, in
 * which case the grid is drawn `dense`. Six classes of mini-drawmaha fit a
 * laptop window; nine of the full game do not, and a short window squeezes
 * either.
 */
export function denseRows(stage: number | null, rows: number): boolean {
  return stage !== null && (stage - GRID.head) / rows < GRID.row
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
 * `rows`: how many classes the matrix has; `children`: what is drawn in the
 * centre under the spot's head — the grid, the draw board or the
 * comparison — as a function of whether the grid must be dense.
 * Returns the stage: the box that takes whatever height the head leaves,
 * measured so the matrix can be told when its rows came out short. A sheet
 * the caller renders inside it (the panes) opens over the matrix, not above
 * it, so nothing below moves.
 */
export function Stage({ rows, children }: { rows: number; children: (dense: boolean) => React.ReactNode }) {
  const ref = useRef<HTMLDivElement>(null)
  const box = useBox(ref)
  return (
    <div className="fit-stage" ref={ref}>
      {children(denseRows(box ? box.h : null, rows))}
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
