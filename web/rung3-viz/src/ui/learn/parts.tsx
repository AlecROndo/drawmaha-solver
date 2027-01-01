/** The small marks Learn is drawn with: a card, a mix bar with its numbers, a switch, and the names of the grid's axes. */

import { ROWS, columns } from '../../../../main-viz/src/core/labels'
import type { Mix } from '../../../../solver-viz/src/engine/aggregate'
import { type MiniCard, miniGlyph } from '../../../../solver-viz/src/mini/cards'
import { type Action, mixPct } from '../../spot'

export { ROWS, columns }

/** In: a card, or nothing for an empty slot. Out: the theme's card face, one labelled image to a screen reader. */
export function Face({ card }: { card?: MiniCard }) {
  if (card === undefined) return <span className="cardface empty" aria-hidden="true" />
  const label = miniGlyph(card)
  const suit = 'cdh'['♣♦♥'.indexOf(label.slice(-1))]
  return (
    <span className={`cardface su-${suit}`} role="img" aria-label={label}>
      <b aria-hidden="true">{label.slice(0, -1)}</b>
      <i aria-hidden="true">{label.slice(-1)}</i>
    </span>
  )
}

/**
 * In: parts of a whole in order, each with its colour, and how much of the bar's height they fill.
 * Out: the bar. Each part fills the bar and is cut to its place, so a change of mix slides and a
 * part never drawn leaves no sliver.
 */
export function Bar({ parts, fill = 1 }: { parts: readonly { hue: string; share: number }[]; fill?: number }) {
  let from = 0
  return (
    <span className="bar" aria-hidden="true">
      {parts.map(({ hue, share }, k) => {
        const to = from + share
        const left = `calc(${(from * 100).toFixed(2)}% + ${from > 0 ? 0.5 : 0}px)`
        const right = `calc(${((1 - to) * 100).toFixed(2)}% + ${to < 0.9999 ? 0.5 : 0}px)`
        from = to
        return <i key={k} data-a={hue} style={{ clipPath: `inset(${((1 - fill) * 100).toFixed(1)}% ${right} 0 ${left})` }} />
      })}
    </span>
  )
}

/** In: a mix, or null for none, and the actions on offer. Out: its bar, in the actions' order. */
export function MixBar({ mix, actions, fill }: { mix: Mix | null; actions: readonly Action[]; fill?: number }) {
  return <Bar parts={actions.map((a) => ({ hue: a.hue, share: mix ? mix[a.slot] : 0 }))} fill={mix ? fill : 0} />
}

/** In: a mix and its actions. Out: "bet 36% check 64%" with the numbers in ink; an action never taken is left out. */
export function MixText({ mix, actions }: { mix: Mix; actions: readonly Action[] }) {
  const text = mixPct(actions.map((a) => mix[a.slot]))
  return (
    <span className="mixtext">
      {actions.map((a, k) => (mix[a.slot] > 0 ? <span key={a.key}>{a.short} <b>{text[k]}</b></span> : null))}
    </span>
  )
}

export interface Choice<T extends string> { id: T; label: string; disabled?: boolean }

/** In: the choices, the one showing and what a press does. Out: a row of buttons, the chosen one filled with ink. */
export function Switch<T extends string>({ label, choices, value, onChange }: { label: string; choices: readonly Choice<T>[]; value: T; onChange: (id: T) => void }) {
  return (
    <div className="switch" role="group" aria-label={label}>
      {choices.map((c) => (
        <button key={c.id} type="button" aria-pressed={c.id === value} disabled={c.disabled} onClick={() => onChange(c.id)}>
          {c.label}
        </button>
      ))}
    </div>
  )
}
