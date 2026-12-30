/** The board card picker: the whole deck, in the grid's place and at its size. Used for both board cards. */
import { deck, type Card } from '../core'
import { h, hideTag, hover, face, showTag } from './dom'

export interface PickerView { el: HTMLElement; /** deals a random card that is not on the board */ random(): void; focus(): void }

/**
 * In: which card is being picked, the card on the board already (it cannot come twice), the card now
 * in this place if it is being swapped, and what to do on a pick or a cancel. Out: the picker. It
 * shows no percentages: the deal is chance, and the data has no odds worth printing.
 */
export function createPicker(o: { which: 1 | 2; taken: Card | null; now: Card | null; onPick(label: string): void; onCancel: (() => void) | null }): PickerView {
  const open = deck().filter((c) => c.id !== o.taken?.id && c.id !== o.now?.id)
  /** In, out: nothing. Deals any card still in the deck. */
  const random = (): void => o.onPick(open[Math.floor(Math.random() * open.length)].label)
  const title = o.which === 1 ? 'Change the first board card.' : o.now ? 'Change the second board card.' : 'Deal the second board card.'
  const line = o.which === 1 ? "Only its rank changes the solver's play. The suit is cosmetic." : o.now ? 'The betting stays as it is.' : ''
  const dice = h('button', { type: 'button', class: 'btn m-press', 'aria-keyshortcuts': 'R', onclick: random }, 'Random card')
  const cards = deck().map((c) => {
    const off = c.id === o.taken?.id
    const now = c.id === o.now?.id
    const b = h('button', {
      type: 'button', class: 'pick m-press', 'data-card': c.label, 'data-off': off, 'data-now': now, 'aria-disabled': String(off), tabindex: off ? -1 : null,
      'aria-label': `${c.glyph}${off ? ', on the board' : now ? ', the card there now' : ''}`,
      onclick: () => { if (!off) { hideTag(); o.onPick(c.label) } },
    }, face(c))
    if (off) hover(b, () => showTag(b, [`${c.glyph} is on the board`]), hideTag)
    return b
  })
  // three rows of five, clubs, diamonds, hearts, low to high: the order the deck is always shown in
  const rows = ['c', 'd', 'h'].flatMap((s) => deck().filter((c) => c.suit === s).map((c) => cards[deck().indexOf(c)]))
  const el = h('div', { class: 'picker', role: 'group', 'aria-label': title },
    h('div', { class: 'picker-head' }, h('div', {}, h('h2', { text: title }), line ? h('p', { text: line }) : null), dice, o.onCancel ? h('button', { type: 'button', class: 'btn m-press', onclick: o.onCancel }, 'Cancel') : null),
    h('div', { class: 'picker-deck' }, ...rows))
  return { el, random, focus: () => dice.focus({ preventScroll: true }) }
}
