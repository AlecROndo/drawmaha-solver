/**
 * Mini-drawmaha's range vs range: the other seat's range at this spot beside
 * the actor's, with the hovered region's exact showdown equity against the
 * whole of the other range between them. Both the scrolling page and the
 * one-window layouts draw this one component, so the comparison reads the
 * same wherever it sits.
 */

import { count, pct0 } from './bars'
import type { MiniModel } from './useMiniRange'
import { Thumb } from './Versus'

/**
 * `model`: the page's model; its ranges must be loaded (`current`, `whole`
 * and `theirsView` not null), which the caller checks so it can print its
 * own waiting line otherwise.
 * Returns the three columns: their range by weight, the equity read-out for
 * the hovered region, the actor's range by weight and mix.
 */
export function MiniVersus({ model }: { model: MiniModel }) {
  const { game, whole, theirsView, current, held, hover, setHover, equityOf } = model
  if (!whole || !theirsView || !current) return null
  return (
    <div className="versus">
      <div className="vs">
        <div className="side">
          <div className="lbl">
            <span>Seat {1 - current.spot.player} · their range here</span>
            <span className="dimmer">{count(current.theirs.n)} states</span>
          </div>
          <Thumb game={game} view={theirsView} weight={(c) => c.share} plain />
          <p className="legend-line">Depth is how much of their range is here, given what they have done so far{held.length ? ' and the cards you hold' : ''}.</p>
        </div>
        <div className="mid">
          <div className="vsn">vs</div>
          <div className="eq">
            <span className="dimmer">{hover ? `${game.rows[hover.row].label} × ${game.cols[hover.col].label}` : 'Hover a cell on the side to act'}</span>
            {(() => {
              const e = hover ? equityOf(hover.row, hover.col) : null
              return (
                <>
                  <b>{e ? pct0(e.outer === null ? e.inner : (e.inner + e.outer) / 2) : '—'}</b>
                  <span className="dimmer">{current.spot.board.length === 2 ? 'showdown equity vs their range' : 'inner-half equity vs their range'}</span>
                  <div className="two">
                    <span>
                      inner <b>{e ? pct0(e.inner) : '—'}</b>
                    </span>
                    <span>
                      outer <b>{e && e.outer !== null ? pct0(e.outer) : '—'}</b>
                    </span>
                  </div>
                  <div className="two">
                    <span>
                      scoop <b>{e && e.scoop !== null ? pct0(e.scoop) : '—'}</b>
                    </span>
                    <span />
                  </div>
                </>
              )
            })()}
          </div>
          <span className="dimmer small">{current.spot.board.length === 2 ? 'Exact: both halves scored, pairs with a shared card skipped.' : 'One board card out: the outer half is not yet scorable.'}</span>
        </div>
        <div className="side">
          <div className="lbl">
            <span>Seat {current.spot.player} · to act · whole range</span>
            <span className="dimmer">colour = its mix</span>
          </div>
          <Thumb game={game} view={whole} weight={(c) => c.share} hover={hover} onHover={setHover} />
          <p className="legend-line">Depth is the share of the range; colour is what the region mostly does now.</p>
        </div>
      </div>
    </div>
  )
}
