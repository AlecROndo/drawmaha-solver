/** The panel beside the grid: the hands in view, the range by class, the two equities, and the deck that builds one hand. */

import { Fragment, useEffect, useMemo, useRef, useState } from 'react'

import { type Mix, type RibbonKey, deckStats, density, keyValue, percentileOf, ribbon } from '../../../../solver-viz/src/engine/aggregate'
import { drawOrder } from '../../../../solver-viz/src/mini/canonical'
import { miniGlyph } from '../../../../solver-viz/src/mini/cards'
import type { MiniModel } from '../../../../solver-viz/src/ui/useMiniRange'
import { DECK, type HandLine, handsIn, liftBars, mixPct, mixWords, sharePct } from '../../spot'
import { Bar, Face, MixBar, MixText, ROWS, Switch, columns } from './parts'
import type { Spot } from './useSpot'

export type Tab = 'hands' | 'class' | 'equities' | 'deck'
const TABS = [{ id: 'hands', label: 'Hands' }, { id: 'class', label: 'By class' }, { id: 'equities', label: 'Equities' }, { id: 'deck', label: 'Deck' }] as const
const THROWS = ['pat', 'low', 'mid', 'top']
const THROW_HUES = ['pat', 'draw d3', 'draw d2', 'draw']
const SLICES = 60
const PLANE = 12

/** In: a chance. Out: whole percents, a trace never printed as none. */
const whole = (x: number): string => (x > 0 && x < 0.005 ? '<1%' : `${Math.round(x * 100)}%`)

/** In: the model, the spot, the tab and what changes it. Out: the panel. Its size is the grid's, and a long list scrolls inside it. */
export function Panel({ model, spot, tab, onTab }: { model: MiniModel; spot: Spot | null; tab: Tab; onTab: (t: Tab) => void }) {
  return (
    <div className="panel">
      <Switch label="What the panel shows" choices={TABS} value={tab} onChange={onTab} />
      {spot && (tab === 'hands' ? <Hands model={model} spot={spot} /> : tab === 'class' ? <ByClass model={model} spot={spot} onOpen={() => onTab('hands')} /> : tab === 'equities' ? <Equities model={model} spot={spot} /> : <Deck model={model} spot={spot} />)}
    </div>
  )
}

/** In: the spot and the line's own row. Out: the hand's throws in real cards, "throws 2♥ 68%", most common first; null away from a draw. */
function throwsOf(spot: Spot, line: HandLine): { words: string; share: number; hue: string }[] | null {
  if (!spot.isDraw || !line.mix) return null
  const row = spot.model.current.mine.mix.subarray(line.at * 4, line.at * 4 + 4)
  const order = drawOrder({ hole: line.cards, thrown: [], board: [...spot.board] })
  return [{ words: 'stands pat', share: row[0], hue: 'pat' }, ...order.map((c, k) => ({ words: `throws ${miniGlyph(c)}`, share: row[k + 1], hue: 'draw' }))].filter((t) => t.share > 0).sort((a, b) => b.share - a.share)
}

/** In: the model and spot. Out: the opened region, or everything in view: its size, its mix, and every hand in it. */
function Hands({ model, spot }: { model: MiniModel; spot: Spot }) {
  const [sort, setSort] = useState<'push' | 'share'>('push')
  const { pin, setPin } = model
  const { cols } = columns(spot.board.length)
  const list = useRef<HTMLOListElement>(null)
  const region = pin && pin.row >= 0 ? pin : null
  const lines = useMemo(() => handsIn(spot.table, spot.model.mask, region, spot.board, sort), [spot, region, sort])
  useEffect(() => { if (list.current) list.current.scrollTop = 0 }, [region, sort])
  const cell = region ? (region.col < 0 ? spot.view.rows[region.row] : spot.view.cells[region.row][region.col]) : spot.view.all
  const push = spot.actions[0]
  return (
    <>
      <div className="pane-head">
        <div>
          <h2>{region ? <>{ROWS[region.row].label}{region.col >= 0 && <span> × {cols[region.col].label}</span>}</> : 'All hands in view'}</h2>
          <p>{cell.n} private states · {sharePct(cell.share)} of hands here</p>
        </div>
        {region && <button type="button" className="close" aria-label="Close this region" onClick={() => setPin(null)} />}
      </div>
      <div className="pane-mix"><MixBar mix={cell.share > 0 ? cell : null} actions={spot.actions} />{cell.share > 0 && <MixText mix={cell} actions={spot.actions} />}</div>
      <div className="sorts" role="group" aria-label="Sort the hands">
        <button type="button" aria-pressed={sort === 'push'} onClick={() => setSort('push')}>Most {push.slot === 'p' ? { bet: 'betting', raise: 'raising', draw: 'drawing' }[push.short] ?? push.short : 'common to call'}</button>
        <button type="button" aria-pressed={sort === 'share'} onClick={() => setSort('share')}>Most common</button>
      </div>
      <ol className="hands scroll" ref={list} tabIndex={0} aria-label="The hands">
        {lines.map((x) => {
          const throws = throwsOf(spot, x)
          return (
            <li key={x.key} data-never={!x.mix || undefined} title={x.twins.length > 1 ? `${x.twins.map((t) => t.map(miniGlyph).join(' ')).join('  and  ')}: the same hand in another suit, played the same` : undefined}>
              <span className="cards">{x.cards.map((c) => <Face key={c} card={c} />)}{x.twins.length > 1 && <small>×{x.twins.length}</small>}</span>
              <span className="plays">
                {x.mix ? (
                  <>
                    <MixBar mix={x.mix} actions={spot.actions} />
                    {throws ? <span className="mixtext">{throws.map((t) => <span key={t.words}>{t.words} <b>{sharePct(t.share)}</b></span>)}</span> : <MixText mix={x.mix} actions={spot.actions} />}
                    <small>inner {whole(x.inner)}{x.outer !== null && ` · outer ${whole(x.outer)}`}</small>
                  </>
                ) : <small>never gets here</small>}
              </span>
              <span className="share">{x.mix ? sharePct(x.share) : ''}</span>
            </li>
          )
        })}
      </ol>
      <p className="pane-note">Inner and outer: the hand's share of each half at a showdown now, against the other player's range.</p>
    </>
  )
}

/** In: the spot and a mask. Out: for each class of hand, and for all of them last, how often it stands pat or throws its low, mid or top card. */
function throwsByClass(spot: Spot): number[][] {
  const { table, model: { mask, current } } = spot
  const sums = Array.from({ length: 7 }, () => [0, 0, 0, 0, 0])
  for (let i = 0; i < table.n; i++) {
    if (mask !== null && mask[i] === 0) continue
    const w = table.weight![i]
    for (const at of [table.row[i], 6]) { sums[at][4] += w; for (let k = 0; k < 4; k++) sums[at][k] += w * current.mine.mix[i * 4 + k] }
  }
  return sums.map((s) => s.slice(0, 4).map((v) => (s[4] > 0 ? v / s[4] : 0)))
}

/** In: the model, the spot and what opening a region does. Out: the range by class, each opening into its fits with the board; at a draw, which card each class throws. */
function ByClass({ model, spot, onOpen }: { model: MiniModel; spot: Spot; onOpen: () => void }) {
  const { sort, setSort, setPin } = model
  const [open, setOpen] = useState<number | null>(null)
  const { cols } = columns(spot.board.length)
  const rows = spot.view.rows
  const largest = Math.max(...rows.map((r) => r.share)) || 1
  const order = ROWS.map((_, i) => i).filter((i) => rows[i].n > 0)
  if (sort) order.sort((a, b) => rows[b][sort] - rows[a][sort])
  const throws = useMemo(() => (spot.isDraw ? throwsByClass(spot) : null), [spot])
  const numbers = (mix: Mix) => { const t = mixPct(spot.actions.map((a) => mix[a.slot])); return spot.actions.map((a, k) => `${a.short} ${t[k].replace('%', '')}`).join(' · ') }
  const drawn = (t: number[]) => { const p = mixPct(t); const top = t.indexOf(Math.max(...t)); return p.map((v, k) => <span key={k} data-top={k === top || undefined}>{THROWS[k]} {v.replace('%', '')}{k < 3 && ' · '}</span>) }
  return (
    <div className="scroll classes" tabIndex={0} aria-label="The range by class">
      <div className="sorts" role="group" aria-label="Sort the classes">
        <button type="button" aria-pressed={sort === null} onClick={() => setSort(null)}>By strength</button>
        {spot.actions.map((a) => <button key={a.key} type="button" aria-pressed={sort === a.slot} onClick={() => setSort(a.slot)}>Most {a.short}</button>)}
      </div>
      {order.map((i) => {
        const r = rows[i]
        return (
          <Fragment key={i}>
            <button type="button" className="class" aria-expanded={open === i} aria-label={`${ROWS[i].label}: ${sharePct(r.share)} of hands; ${r.share > 0 ? mixWords(spot.actions, r) : 'never gets here'}`} title={ROWS[i].long} onClick={() => setOpen(open === i ? null : i)}>
              <span className="name">{ROWS[i].label}</span>
              <span className="long"><span style={{ width: `${Math.max(2, (r.share / largest) * 100)}%` }}>{throws ? <Bar parts={throws[i].map((share, k) => ({ hue: THROW_HUES[k], share }))} /> : <MixBar mix={r.share > 0 ? r : null} actions={spot.actions} />}</span></span>
              <span className="share">{sharePct(r.share)}</span>
              <small>{r.share === 0 ? 'never gets here' : throws ? drawn(throws[i]) : numbers(r)}</small>
            </button>
            {open === i && cols.map((c, j) => {
              const cell = spot.view.cells[i][j]
              return cell.n === 0 ? null : (
                <button key={j} type="button" className="fit" title={c.long} onClick={() => { setPin({ row: i, col: j }); onOpen() }}>
                  <span>{c.label}</span><small>{cell.share > 0 ? numbers(cell) : 'never gets here'}</small><span className="share">{sharePct(cell.share)}</span>
                </button>
              )
            })}
          </Fragment>
        )
      })}
      {throws && <p className="class all"><span className="name">All hands</span><span className="long"><Bar parts={throws[6].map((share, k) => ({ hue: THROW_HUES[k], share }))} /></span><span className="share">{sharePct(spot.view.all.share)}</span><small>{drawn(throws[6])}</small></p>}
      <p className="pane-note">
        Each bar is one class at its share of the range in view, split by its mix. {throws && 'Pat, or which of the hand’s three cards by rank it throws. '}{model.words && `${model.words.detail}. `}Every number is this strategy's, enumerated exactly and weighted by reach.
      </p>
      <details><summary>One map per action</summary><Maps spot={spot} /></details>
    </div>
  )
}

/** In: the spot. Out: a small map of the grid for each action, shaded by how often it is taken, with the five regions that take it most. */
function Maps({ spot }: { spot: Spot }) {
  const { cols } = columns(spot.board.length)
  return spot.actions.map((a) => {
    const tops = spot.view.cells.flatMap((row, i) => row.map((c, j) => ({ name: `${ROWS[i].label} × ${cols[j].label.toLowerCase()}`, v: c[a.slot], share: c.share }))).filter((t) => t.share > 0.002).sort((x, y) => y.v - x.v).slice(0, 5)
    return (
      <div key={a.key} className="map" data-a={a.hue}>
        <p><b>{a.name}</b> {whole(spot.view.all[a.slot])} of the range in view</p>
        <div className="map-cells" aria-hidden="true" style={{ gridTemplateColumns: `repeat(${cols.length}, 1fr)` }}>
          {spot.view.cells.flatMap((row, i) => row.map((c, j) => <i key={`${i}-${j}`}><u style={{ opacity: c.share > 0 ? 0.06 + 0.88 * c[a.slot] : 0 }} /></i>))}
        </div>
        <ol>{tops.map((t) => <li key={t.name}><span>{t.name}</span><b>{whole(t.v)}</b></li>)}</ol>
      </div>
    )
  })
}

/** In: the model and spot. Out: the table's row of the hand held in the deck, or -1 when it is not whole or not here. */
const heldRow = ({ held, handRow }: MiniModel): number => (held.length === 3 ? handRow : -1)

/** In: the model and spot. Out: the range in view sorted by equity, split by its mix, and the two equities against each other. */
function Equities({ model, spot }: { model: MiniModel; spot: Spot }) {
  const { table, actions, model: { mask } } = spot
  const both = table.eqO !== null
  const [asked, setAsked] = useState<RibbonKey>('total')
  const key: RibbonKey = both ? asked : 'inner'
  const slices = useMemo(() => ribbon(table, mask, key, SLICES), [table, mask, key])
  const plane = useMemo(() => (both ? density(table, mask, PLANE) : null), [table, mask, both])
  const deepest = plane ? Math.max(1e-9, ...plane.map((c) => c.share)) : 1
  const at = heldRow(model)
  const mark = at >= 0 && at < table.n ? percentileOf(table, key, keyValue(table, key, at)) : null
  return (
    <div className="scroll equities" tabIndex={0} aria-label="Equities">
      <Switch label="Sort the range by" value={key} onChange={setAsked} choices={[{ id: 'total', label: 'Total', disabled: !both }, { id: 'inner', label: 'Inner' }, { id: 'outer', label: 'Outer', disabled: !both }, { id: 'scoop', label: 'Scoop', disabled: !both }]} />
      <div className="strip" role="img" aria-label={`The range in view sorted by ${key} equity, weakest at left; each slice's colours are its mix`}>
        {slices.map((m, i) => <span key={i}>{[...actions].reverse().map((a) => <i key={a.key} data-a={a.hue} style={{ flexGrow: m[a.slot] }} />)}</span>)}
        {mark !== null && <em style={{ left: `${mark * 100}%` }} />}
      </div>
      <p className="ends"><span>weakest</span>{mark !== null && <b>your hand · {Math.round(mark * 100)}th</b>}<span>strongest</span></p>
      <p className="pane-note">{slices.length === 0 ? 'Nothing left in view.' : `Every holding sorted by ${key === 'scoop' ? 'inner × outer' : `${key} equity`}, in ${slices.length} slices.`}{key === 'scoop' && ' It stands in for a scoop; it is not the chance of one.'}</p>
      {plane ? (
        <>
          <div className="plane" role="img" aria-label="Holdings placed by outer equity across and inner equity up; depth is how many, colour is what most do" style={{ gridTemplateColumns: `repeat(${PLANE}, 1fr)` }}>
            {Array.from({ length: PLANE * PLANE }, (_, k) => {
              const c = plane[(PLANE - 1 - Math.floor(k / PLANE)) * PLANE + (k % PLANE)]
              const top = actions.reduce((a, b) => (c[b.slot] > c[a.slot] ? b : a))
              return <i key={k} data-a={top.hue}><u style={{ opacity: c.share > 0 ? 0.1 + 0.9 * (c.share / deepest) ** 0.45 : 0 }} /></i>
            })}
            <span className="nw">Inner only</span><span className="ne">Scoop</span><span className="sw">Air</span><span className="se">Outer only</span>
            {at >= 0 && at < table.n && <em style={{ left: `${table.eqO![at] * 100}%`, bottom: `${table.eqI[at] * 100}%` }} />}
          </div>
          <p className="ends"><span>inner equity ↑</span><span>outer equity →</span></p>
          <p className="pane-note">Depth is how many hands, colour what most of them do.{at >= 0 && ' The ring is your hand.'}</p>
        </>
      ) : <p className="pane-note">With one board card out only the inner half can be scored, so the plane of inner against outer waits for the second.</p>}
    </div>
  )
}

/** In: the model and spot. Out: the deck. Cards held narrow every view to the hands that hold them; three held is one hand, and its answer is printed. */
function Deck({ model, spot }: { model: MiniModel; spot: Spot }) {
  const { held, toggleHeld } = model
  const bars = useMemo(() => liftBars(deckStats(spot.table, spot.model.mask).potLift, spot.board), [spot])
  const push = spot.actions.find((a) => a.slot === 'p')
  const full = held.length === 3
  return (
    <div className="scroll deckpane" tabIndex={0} aria-label="Build a hand">
      <div className="deck">
        {DECK.map((c) => {
          const on = held.includes(c)
          const board = spot.board.includes(c)
          return (
            <button key={c} type="button" className="pick" aria-pressed={on} disabled={board || (full && !on)} data-board={board || undefined} aria-label={`${miniGlyph(c)}${board ? ', on the board' : on ? ', held' : ''}`} onClick={() => toggleHeld(c)}>
              <Face card={c} />
              <span className="lift" data-a={push?.hue}><i style={{ transform: `scaleX(${bars[c].toFixed(3)})` }} /></span>
            </button>
          )
        })}
      </div>
      <div className="holding">
        <span className="cards">{[0, 1, 2].map((k) => <Face key={k} card={held[k]} />)}</span>
        <p><b>{sharePct(spot.view.all.share)}</b> of hands · {spot.view.all.n} of {spot.whole.all.n} private states</p>
        {held.length > 0 && <button type="button" className="textbtn" onClick={() => held.forEach(toggleHeld)}>Clear</button>}
      </div>
      {full ? <Answer model={model} spot={spot} /> : <p className="pane-note">{push ? `The bar under a card is how over-represented it is among the hands that ${push.slot === 'p' && push.short === 'draw' ? 'draw' : push.short === 'raise' ? 'raise' : push.short === 'bet' ? 'bet the pot' : 'go all-in'}; a full bar is the most. ` : ''}Pick up to three cards: every view narrows to the hands that hold them.</p>}
    </div>
  )
}

/** In: the model with three cards held, and the spot. Out: what this one hand does, at a draw card by card, and its two equities. */
function Answer({ model, spot }: { model: MiniModel; spot: Spot }) {
  const { all } = spot.view
  if (all.n === 0) return <p className="pane-note">No hand with these three cards is left in view. Untick the filters to see it.</p>
  if (all.share === 0) return <p className="pane-note"><b>The strategy never brings this hand here.</b> At an earlier decision it took another action every time, so its reach is zero.</p>
  const at = heldRow(model)
  const throws = model.handThrow
  const text = mixPct(spot.actions.map((a) => all[a.slot]))
  return (
    <div className="answer" aria-live="polite">
      <MixBar mix={all} actions={spot.actions} />
      <p className="big">{spot.actions.map((a, k) => <span key={a.key} data-a={a.hue}>{a.short} <b>{text[k]}</b></span>)}</p>
      {throws && <p className="pane-note">{throws.cards.map((c, k) => `throws ${miniGlyph(c)} ${sharePct(throws.perCard[k])}`).join(' · ')}</p>}
      {at >= 0 && at < spot.table.n && <p className="pane-note">inner equity <b>{whole(spot.table.eqI[at])}</b>{spot.table.eqO && <> · outer <b>{whole(spot.table.eqO[at])}</b></>}</p>}
    </div>
  )
}
