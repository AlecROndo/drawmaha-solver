/**
 * The two equities as a plane: outer equity across, inner equity up, the
 * filtered range's density drawn as cells (depth = how many holdings, colour
 * = what most of them do, in the mix's fills) so a million holdings do not become soup. The
 * corners have names a player can remember — scoop, Omaha only, hand only,
 * air — and the held hand, when five cards are placed, is a ring.
 */

import type { Cell } from '../engine/aggregate'
import { Measured } from './fit/Measured'
import { dominant } from './Grid'

/** under this side the four corner names would run into each other, so a small square goes without them */
const QUAD_MIN = 170

/** the px the two axis names take under the square, kept out of the square's side when the plane fills a box */
const AXIS_H = 22

/**
 * `cells`: the density, `bins` × `bins`, row-major from the lowest inner
 * equity; `hand`: the held hand's two equities, or null; `fill`: draw the
 * square as large as the box the page gives it (the one-window layouts)
 * and not at its own 300 px.
 * Returns the plane with its axis names under it.
 */
export function Plane({ cells, bins, hand, fill }: { cells: Cell[]; bins: number; hand: { inner: number; outer: number } | null; fill?: boolean }) {
  const draw = (side: number) => (
    <div className="plane-in" style={fill ? { width: side } : undefined}>
      <PlaneDrawing cells={cells} bins={bins} hand={hand} side={side} />
      <div className="plane-axis">
        <span>inner ↑</span>
        <span>outer →</span>
      </div>
    </div>
  )
  return <div className="plane">{fill ? <Measured>{(w, h) => draw(Math.max(60, Math.min(w, h - AXIS_H)))}</Measured> : draw(300)}</div>
}

/**
 * `side`: the square's side in px, also its viewBox, so the corner names
 * keep their size at any side. Returns the square alone: the quadrant
 * rules, one tinted cell per bin, the held hand's ring.
 */
function PlaneDrawing({ cells, bins, hand, side: W }: { cells: Cell[]; bins: number; hand: { inner: number; outer: number } | null; side: number }) {
  const pad = 14
  const inner = W - pad * 2
  const cw = inner / bins
  const maxShare = Math.max(1e-9, ...cells.map((c) => c.share))
  return (
      <svg viewBox={`0 0 ${W} ${W}`} width={W} height={W} aria-label="holdings placed by outer equity across and inner equity up; depth is how many, colour is what most do">
        <rect x={pad} y={pad} width={inner} height={inner} fill="var(--paper-2)" stroke="var(--rule)" />
        <line x1={pad + inner / 2} x2={pad + inner / 2} y1={pad} y2={pad + inner} stroke="var(--rule)" />
        <line x1={pad} x2={pad + inner} y1={pad + inner / 2} y2={pad + inner / 2} stroke="var(--rule)" />
        {cells.map((c, idx) => {
          if (c.n === 0) return null
          const x = idx % bins
          const y = Math.floor(idx / bins)
          const a = Math.pow(c.share / maxShare, 0.45)
          return (
            <rect
              key={idx}
              x={pad + x * cw + 0.75}
              y={pad + inner - (y + 1) * cw + 0.75}
              width={cw - 1.5}
              height={cw - 1.5}
              rx={1.5}
              fill={`var(--rx-${dominant(c)})`}
              opacity={0.1 + 0.9 * a}
            />
          )
        })}
        {hand && (
          <circle cx={pad + hand.outer * inner} cy={pad + inner - hand.inner * inner} r={5} fill="none" stroke="var(--ink)" strokeWidth={2} />
        )}
        {W >= QUAD_MIN && (
          <>
        <text x={pad + inner - 2} y={pad + 11} textAnchor="end" className="quad">
          scoop
        </text>
        <text x={pad + 3} y={pad + 11} className="quad">
          hand only
        </text>
        <text x={pad + inner - 2} y={pad + inner - 4} textAnchor="end" className="quad">
          omaha only
        </text>
        <text x={pad + 3} y={pad + inner - 4} className="quad">
          air
        </text>
          </>
        )}
      </svg>
  )
}
