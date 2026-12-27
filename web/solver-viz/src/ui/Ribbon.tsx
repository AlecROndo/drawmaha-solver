/**
 * The strength ribbon: the filtered range stood on end, strongest at the
 * top, every band split left to right by its mix. It has two readings,
 * chosen by the keys over it.
 *
 * "class" (the default) is the band stack: one band per inner class, its
 * height that class's share of the range in view, its bands the class's
 * mix, the strongest class on top and each band named at its right. It is
 * the grid's row headers drawn to scale, so the shape of the range — where
 * the weight sits, and how it plays — is one glance.
 *
 * The other four keys sort every holding by one number (total equity, the
 * inner half, the outer half, or the scoop proxy inner × outer — a feature,
 * not a scoop probability, since the two halves share the hand's cards) and
 * draw it as `bins` equal slices, weakest at the bottom. Polarisation is a
 * shape you can see: the pot band at both ends, the passive band in the
 * middle. When a whole hand is placed, its percentile under the key is an
 * ink line across the strip.
 */

import type { Cell, Mix, RibbonKey } from '../engine/aggregate'
import { pct } from './bars'
import { Measured } from './fit/Measured'

/** What the ribbon is showing: the class stack, or holdings sorted by a key. */
export type RibbonView = 'class' | RibbonKey

export const RIBBON_KEYS: { key: RibbonView; label: string }[] = [
  { key: 'class', label: 'class' },
  { key: 'total', label: 'total' },
  { key: 'inner', label: 'inner' },
  { key: 'outer', label: 'outer' },
  { key: 'scoop', label: 'scoop' },
]

/** The gap between the bands and a class's name, an 11.5 px Geist character's average advance, and the characters a share (" 6.2%") adds. */
const NAME_GAP = 8
const CHAR_W = 6.3
const SHARE_CHARS = 5

/** The drawing's size where the page gives it a column and lets it set its own height. */
const NATURAL = { w: 272, h: 300 } as const

export function Ribbon({
  bins,
  classes,
  rview,
  onView,
  percentile,
  fill,
}: {
  /** the sorted slices, weakest first, for the four sorting keys */
  bins: Mix[]
  /** the inner classes, weakest first, with their cells in the filtered view */
  classes: { label: string; cell: Cell }[]
  rview: RibbonView
  onView: (k: RibbonView) => void
  /** the held hand's percentile under the key, or null when no whole hand is placed */
  percentile: number | null
  /** draw at the size of the box the page gives it (the one-window layouts), not at its own */
  fill?: boolean
}) {
  return (
    <div className="ribbon">
      <span className="keys" role="tablist" aria-label="what the ribbon shows">
        {RIBBON_KEYS.map((k) => (
          <button key={k.key} type="button" role="tab" className={`key ${rview === k.key ? 'on' : ''}`} aria-selected={rview === k.key} onClick={() => onView(k.key)}>
            {k.label}
          </button>
        ))}
      </span>
      {fill ? <Measured>{(w, h) => <RibbonDrawing bins={bins} classes={classes} rview={rview} percentile={percentile} w={w} h={h} />}</Measured> : <RibbonDrawing bins={bins} classes={classes} rview={rview} percentile={percentile} w={NATURAL.w} h={NATURAL.h} />}
      <p className="legend-line">
        {rview === 'class'
          ? 'Each band is one inner class at its share of the range in view, split by its mix; the strongest class is on top.'
          : bins.length === 0
            ? 'Nothing left in the filter.'
            : `Every holding sorted by ${rview === 'scoop' ? 'inner × outer' : `${rview} equity`}, in ${bins.length} slices, weakest at the bottom.`}
      </p>
    </div>
  )
}

/**
 * `bins`, `classes`, `rview`, `percentile`: as `Ribbon` takes them; `w` and
 * `h`: the drawing's size in px, which is also its viewBox, so a label is
 * the same 11.5 px in a 300 px column and in a 150 px tile.
 * Returns the strip alone: the class stack (the bands in the left half, each
 * named at its right) or the sorted slices across the full width.
 * `Ribbon` draws it once, at its natural size or at the measured box.
 */
function RibbonDrawing({ bins, classes, rview, percentile, w: W, h: H }: { bins: Mix[]; classes: { label: string; cell: Cell }[]; rview: RibbonView; percentile: number | null; w: number; h: number }) {
  // The class names sit to the right of the bands, so the bands give up width to the longest
  // name (mini-drawmaha's fit beside half; the full game's "nothing · 4-straight" do not), down
  // to 30% of the drawing. A name that still does not fit loses its share, then its tail.
  const longest = Math.max(0, ...classes.map((c) => c.label.length))
  const BW = Math.max(W * 0.3, Math.min(W / 2, W - NAME_GAP - (longest + SHARE_CHARS) * CHAR_W))
  const room = Math.floor((W - BW - NAME_GAP) / CHAR_W)
  const fills = (m: Mix, y: number, h: number, w: number, key: string | number) => {
    const fw = m.f * w
    const cw = m.c * w
    return (
      <g key={key}>
        <rect x={0} y={y} width={fw} height={h} fill="var(--rx-f)" />
        <rect x={fw} y={y} width={cw} height={h} fill="var(--rx-c)" />
        <rect x={fw + cw} y={y} width={Math.max(0, w - fw - cw)} height={h} fill="var(--rx-p)" />
      </g>
    )
  }

  let body: React.ReactNode
  if (rview === 'class') {
    const total = classes.reduce((s, c) => s + c.cell.share, 0)
    let y = 0
    const bands: React.ReactNode[] = []
    // Strongest on top: walk the classes from the last.
    for (let i = classes.length - 1; i >= 0; i--) {
      const { label, cell } = classes[i]
      if (cell.share <= 0 || total <= 0) continue
      const h = (cell.share / total) * H
      const top = y
      y += h
      bands.push(
        <g key={label}>
          {fills(cell, top, Math.max(0, h - 1), BW, label)}
          {h >= 13 && (
            <text x={BW + NAME_GAP} y={top + Math.min(h / 2, 12) + 4} className="rx-band-name">
              {label.length > room ? `${label.slice(0, Math.max(1, room - 1))}…` : label}
              {label.length + SHARE_CHARS <= room && (
                <>
                  {' '}
                  <tspan className="rx-band-v">{pct(cell.share / total)}</tspan>
                </>
              )}
            </text>
          )}
        </g>,
      )
    }
    body = (
      <svg viewBox={`0 0 ${W} ${H}`} width={W} height={H} className="ribbon-svg" role="img" aria-label="the range in view by inner class, strongest at the top; each band's height is its share and its fills are its mix">
        {bands}
        {total <= 0 && (
          <text x={0} y={16} className="rx-band-name">
            nothing left in the filter
          </text>
        )}
      </svg>
    )
  } else {
    const n = bins.length
    const rowH = n ? H / n : 0
    body = (
      <svg viewBox={`0 0 ${W} ${H}`} width={W} height={H} className="ribbon-svg" role="img" aria-label="every holding sorted by strength, weakest at the bottom; each slice's fills are its mix">
        {bins.map((m, i) => fills(m, H - (i + 1) * rowH, rowH + 0.4, W, i))}
        {percentile !== null && (
          <g>
            <line x1={0} x2={W} y1={H - percentile * H} y2={H - percentile * H} stroke="var(--ink)" strokeWidth={2} />
            <text x={W - 4} y={H - percentile * H - 6} textAnchor="end" className="rx-band-name on-fill">
              your hand · {Math.round(percentile * 100)}th
            </text>
          </g>
        )}
      </svg>
    )
  }

  return body
}
