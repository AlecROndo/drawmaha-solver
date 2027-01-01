/**
 * The answer in large type: one filled block per legal action with how often these hands take it.
 * The blocks are the legend (their colours are the grid's) and the way forward through the hand.
 */
import type { SessionState } from '../core'
import { press, swapNumber } from '../motion/micro'
import { colourOf, h, hover, mixText, placeOf, together } from './dom'

export interface ActsView { render(s: SessionState): void; /** takes block k (0 is the leftmost), as the keys 1 2 3 do */ take(k: number): void }
export interface ActsActions { take(key: string): void; /** a place in the bars to preview in the grid, or null */ preview(place: number | null): void; back(): void; startOver(): void }

/**
 * In: the element to fill and what its controls do. Out: the view. The three buttons live as long as
 * the page, so keyboard focus survives a change of spot.
 */
export function createActs(root: HTMLElement, on: ActsActions): ActsView {
  let keys: string[] = [], places: number[] = [], slow = 0
  const blocks = [0, 1, 2].map((k) => {
    const name = h('span', { class: 'act-name' }), n = h('span', { class: 'act-n m-num', text: '–' })
    const el = h('button', { type: 'button', class: 'act m-press', 'aria-keyshortcuts': k + 1, onclick: () => take(k) }, name, n)
    press(el)
    hover(el, () => on.preview(places[k]), () => on.preview(null))
    el.addEventListener('focus', () => { if (el.matches(':focus-visible')) on.preview(places[k]) })
    el.addEventListener('blur', () => on.preview(null))
    return { el, name, n }
  })
  /** In: a block's index. Out: nothing; takes its action. The preview ends first, or the next spot would arrive faded under a resting pointer. */
  const take = (k: number): void => { if (!keys[k]) return; on.preview(null); on.take(keys[k]) }
  const row = h('div', { class: 'act-row' }, ...blocks.map((b) => b.el))
  const said = h('p'), whose = h('small')
  const buttons = h('div', { class: 'act-buttons' }, h('button', { type: 'button', class: 'btn m-press', onclick: on.back }, 'Back'), h('button', { type: 'button', class: 'btn m-press', onclick: on.startOver }, 'Start over'))
  const note = h('div', { class: 'act-note', hidden: true }, h('div', {}, said, whose), buttons)
  root.append(row, note)

  let drawn = false
  /**
   * In: a state. Out: nothing. Puts its actions and their totals on the blocks in one frame: names,
   * colours, how many blocks there are and every number. Without an answer the numbers are dashes.
   */
  function show(s: SessionState): void {
    const { spot, analysis } = s, deciding = spot.options.length > 0
    const text = analysis?.reached ? mixText(analysis.actions.map((x) => x.freq)) : null
    /** Out: nothing. Everything about the blocks except the numbers. */
    const change = (): void => {
      const lost = root.contains(document.activeElement)
      row.hidden = !deciding
      note.hidden = deciding
      buttons.hidden = spot.kind !== 'over'
      said.textContent = spot.kind === 'over' ? 'Hand over' : "The solver's play depends on this card."
      // at the end of a hand the grid keeps the last decision's answer, so the page says whose it is
      const last = spot.kind === 'over' ? s.timeline.findLast((x) => x.played && x.actor !== null) : undefined
      whose.textContent = last ? `Grid: Player ${last.actor}'s last decision.` : ''
      note.dataset.kind = spot.kind
      row.dataset.n = String(spot.options.length)
      blocks.forEach((b, k) => {
        const o = spot.options[k]
        b.el.hidden = !o
        // the share of hands that take this action, for the bar's strand (web/cover/drift.js), whose grains fall into the blocks in these proportions
        b.el.dataset.share = o && analysis?.reached ? analysis.actions[k].freq.toFixed(4) : ''
        if (!o) return
        b.el.dataset.a = colourOf(spot.kind, placeOf(o))
        b.name.replaceChildren(h('span', { text: o.name }), ...(o.chips ? [' ', h('span', { text: `· ${o.chips}` })] : []))
        b.el.setAttribute('aria-label', `${analysis ? analysis.actions[k].words.replace(' · ', ', ') : o.name}${text ? `: ${text[k]} of hands` : ''}`)
      })
      const now = document.activeElement as HTMLElement | null
      if (lost && (!now || now === document.body || !now.offsetParent)) (deciding ? blocks[0].el : spot.kind === 'over' ? buttons.querySelector('button')! : null)?.focus({ preventScroll: true })
    }
    if (drawn) together(change)
    else change()
    drawn = true
    spot.options.forEach((_, k) => swapNumber(blocks[k].n, text ? text[k] : '–'))
  }

  return {
    render(s) {
      keys = s.spot.options.map((o) => o.key)
      places = s.spot.options.map(placeOf)
      clearTimeout(slow)
      // the last spot's blocks stay whole until this one's numbers are in; a slow spot gets dashes
      if (s.analysis || !keys.length || !drawn) show(s)
      else slow = window.setTimeout(() => show(s), 120)
    },
    take,
  }
}
