/**
 * Mini-drawmaha's range vs range: the other seat's range at this spot beside
 * the actor's, with the picked region's exact showdown equity against the
 * whole of the other range over them.
 */

import type { MiniModel } from './useMiniRange'
import { SideBySide, Thumb, largestRegion } from './Versus'

/**
 * `model`: the page's model; its ranges must be loaded (`current`, `whole`
 * and `theirsView` not null), which the caller checks so it can print its
 * own waiting line otherwise.
 * Returns the equity read-out for the picked region over the two maps: their
 * range by weight, the actor's by weight and mix (by weight alone at a draw,
 * which has no betting mix to colour by).
 */
export function MiniVersus({ model }: { model: MiniModel }) {
  const { game, whole, theirsView, current, hover, setHover, equityOf, isDraw } = model
  if (!whole || !theirsView || !current) return null
  // A move along the line can empty the picked region; the comparison then returns to the largest.
  const region = hover && whole.cells[hover.row]?.[hover.col]?.n ? hover : largestRegion(whole)
  const e = equityOf(region.row, region.col)
  const both = current.spot.board.length === 2
  return (
    <div className="versus">
      <SideBySide
        game={game}
        region={region}
        figures={
          both
            ? [
                ['equity', e && e.outer !== null ? (e.inner + e.outer) / 2 : null],
                ['inner', e && e.inner],
                ['outer', e && e.outer],
                ['scoop', e && e.scoop],
              ]
            : [['inner half', e && e.inner]]
        }
        note={both ? 'Exact: both halves are scored.' : 'With one board card out, the outer half cannot be scored yet.'}
        left={{ title: `Seat ${1 - current.spot.player}, their range`, map: <Thumb game={game} view={theirsView} weight={(c) => c.share} plain /> }}
        right={{ title: `Seat ${current.spot.player}, ${isDraw ? 'to draw' : 'by action'}`, map: <Thumb game={game} view={whole} weight={(c) => c.share} plain={isDraw} picked={region} onPick={setHover} /> }}
      />
    </div>
  )
}
