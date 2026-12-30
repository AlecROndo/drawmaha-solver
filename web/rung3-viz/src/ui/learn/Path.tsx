/** The row over the tool: back, start over, one tile a step of the hand, and the strategy the numbers come from. */

import { useEffect, useRef, useState } from 'react'

import { STRATEGIES, type StrategyId, describeStrategy, strategyChoice } from '../../../../solver-viz/src/mini/strategies'
import type { MiniModel } from '../../../../solver-viz/src/ui/useMiniRange'
import { tilesOf } from '../../spot'

/** In: the model. Out: the path. Every step played is a press back to it, a board card opens the deck to change it. */
export function Path({ model }: { model: MiniModel }) {
  const { line, onLine, picking, setPicking } = model
  const tiles = tilesOf(line)
  const played = tiles.filter((t) => t.back)
  const list = useRef<HTMLOListElement>(null)
  // a long hand scrolls inside its row; the newest step is the one in view
  useEffect(() => {
    const row = list.current!
    row.scrollLeft = row.scrollWidth
    row.toggleAttribute('data-more', row.scrollLeft > 0)
  }, [line])
  const go = (next: typeof line | undefined) => { if (next) { setPicking(null); onLine(next) } }
  return (
    <nav className="path" aria-label="The hand so far">
      <button type="button" className="btn" disabled={played.length === 0} onClick={() => go(played.at(-1)?.back)}><span aria-hidden="true">‹</span>Back</button>
      <button type="button" className="btn" disabled={played.length === 0} onClick={() => go(played[0]?.back)}>Start over</button>
      <ol ref={list}>
        {tiles.map((t) => {
          const words = <>{t.who && <span className="who">{t.who} </span>}{t.what}</>
          return (
            <li key={t.id}>
              {t.now ? <span className="tile" aria-current="step">{words}</span> : (
                <button type="button" className="tile" data-a={t.hue} aria-expanded={t.pick ? picking === t.pick : undefined}
                  aria-label={t.pick ? `${t.who ?? ''} ${t.what}: change this card`.trim() : `${t.who} ${t.what}: go back to this decision`}
                  onClick={() => (t.pick ? setPicking(picking === t.pick ? null : t.pick) : go(t.back))}>
                  {words}
                </button>
              )}
            </li>
          )
        })}
      </ol>
    </nav>
  )
}

/** In: the manifests read so far, the strategy and what a choice does. Out: the "Solved by" button and its list of three, each with its grade. */
export function SolvedBy({ manifests, strategy, onStrategy }: { manifests: MiniModel['manifests']; strategy: StrategyId; onStrategy: (s: StrategyId) => void }) {
  const [open, setOpen] = useState(false)
  const root = useRef<HTMLDivElement>(null)
  const button = useRef<HTMLButtonElement>(null)
  useEffect(() => {
    if (!open) return
    root.current?.querySelector<HTMLElement>('[aria-checked="true"]')?.focus()
    const away = (e: PointerEvent) => { if (!root.current?.contains(e.target as Node)) setOpen(false) }
    document.addEventListener('pointerdown', away)
    return () => document.removeEventListener('pointerdown', away)
  }, [open])
  /** Out: nothing. Shuts the list and gives the keyboard back to its button. */
  const shut = () => { setOpen(false); button.current?.focus() }
  const onKey = (e: React.KeyboardEvent) => {
    if (!open) return
    const rows = [...root.current!.querySelectorAll<HTMLElement>('[role="menuitemradio"]')]
    const at = rows.indexOf(document.activeElement as HTMLElement)
    if (e.key === 'Escape') shut()
    else if (e.key === 'ArrowDown') rows[(at + 1) % rows.length].focus()
    else if (e.key === 'ArrowUp') rows[(at - 1 + rows.length) % rows.length].focus()
    else return
    e.preventDefault()
  }
  const words = (id: StrategyId) => { const m = manifests[id]; return m ? describeStrategy(m) : null }
  const grade = words(strategy)?.grade
  return (
    <div className="by" ref={root} onKeyDown={onKey} onBlur={(e) => { if (e.relatedTarget && !root.current?.contains(e.relatedTarget)) setOpen(false) }}>
      <button ref={button} type="button" className="btn" aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen(!open)}>
        <span className="who">Solved by</span> {strategyChoice(strategy).label}{grade && ` · ${grade}`} <span aria-hidden="true">▾</span>
      </button>
      {open && (
        <div className="menu">
          <div role="menu" aria-label="Which solved strategy to show">
            {STRATEGIES.map((s) => {
              const w = words(s.id)
              return (
                <button key={s.id} type="button" role="menuitemradio" tabIndex={-1} aria-checked={s.id === strategy} onClick={() => { onStrategy(s.id); shut() }}>
                  <span><b>{s.label}</b><small>{w?.detail ?? s.blurb}</small></span>
                  <span className="grade"><b>{w ? (w.grade ?? 'ungraded') : '—'}</b><small>chips/hand</small></span>
                </button>
              )
            })}
          </div>
          <p>Exploitability: what a perfect opponent wins per hand. Lower is better ↓. The spot, your cards and the filters stay; only the strategy under them changes.</p>
        </div>
      )}
    </div>
  )
}
