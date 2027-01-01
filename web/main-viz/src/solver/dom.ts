/** The solver page's small parts: elements, drawn cards, mix bars, the ink tag, and how numbers are written. */
import { percents, type Card, type Option, type Spot } from '../core'
import { paintCell, swapNumber } from '../motion/micro'

type Props = Record<string, string | number | boolean | null | undefined | ((e: never) => void)>

/**
 * In: a tag, its attributes (`text` sets the text, a function is a listener named "on…", true or
 * false an empty attribute) and children. Out: the element. All markup on the page is built with
 * this, so nothing a visitor types ever passes through HTML parsing.
 */
export function h<K extends keyof HTMLElementTagNameMap>(tag: K, props: Props = {}, ...kids: (Node | string | null)[]): HTMLElementTagNameMap[K] {
  const el = document.createElement(tag)
  for (const [name, v] of Object.entries(props)) {
    if (v === null || v === undefined || v === false) continue
    if (name === 'text') el.textContent = String(v)
    else if (typeof v === 'function') el.addEventListener(name.slice(2), v as EventListener)
    else el.setAttribute(name, v === true ? '' : String(v))
  }
  el.append(...kids.filter((k) => k !== null))
  return el
}

/**
 * In: a card. Out: its face: the rank over its suit, sized by the `--card` width of whatever holds it.
 * Used for the board, both decks, hand lines and slots, so a card is one drawing everywhere.
 */
export const face = (c: Card): HTMLElement =>
  h('span', { class: 'card', 'data-suit': c.suit, role: 'img', 'aria-label': c.glyph }, h('b', { 'aria-hidden': 'true', text: c.rank }), h('i', { 'aria-hidden': 'true', text: c.suitGlyph }))

/**
 * In: a share, 0 to 1. Out: "22%", "2.7%" or "<0.1%". One decimal under 10%, because most buckets
 * are small and rounding them all to 3% would hide which is bigger. For shares of hands only.
 */
export function shareText(share: number): string {
  const p = share * 100
  if (p > 0 && p < 0.05) return '<0.1%'
  return p >= 9.95 || p === 0 ? `${Math.round(p)}%` : `${p.toFixed(1).replace(/\.0$/, '')}%`
}

/**
 * In: a mix. Out: one printed percentage per action. The whole numbers add up to 100; an action played now and
 * then, which would round to 0, prints "<1%" instead of a false 0, so a line can read "draw 100%, pat <1%". Every action frequency on the page is written by this.
 */
export function mixText(mix: readonly number[]): string[] {
  return percents(mix).map((p, k) => (p === 0 && mix[k] > 0 ? '<1%' : `${p}%`))
}

/**
 * In: an option. Out: its name without the price: "Bet", "All-in", "Stand pat". The same word the
 * action block uses, so a reader matches the two without a key.
 */
export const shortName = (o: Option): string => (o.allIn && o.tone === 'push' ? 'All-in' : o.verb[0].toUpperCase() + o.verb.slice(1))

/**
 * In: an option. Out: its shortest name, lower case, for places where "draw one 24% stand pat 76%"
 * would not fit: cells and row heads.
 */
export const tinyName = (o: Option): string => ({ 'draw one': 'draw', 'stand pat': 'pat' } as Record<string, string>)[o.verb] ?? shortName(o).toLowerCase()

/**
 * In: options and a mix in their order. Out: "bet 36%, check 64%", the sentence a screen reader or a
 * tooltip gets in place of a coloured bar.
 */
export const mixWords = (options: readonly Option[], mix: readonly number[]): string => mixText(mix).map((t, k) => `${shortName(options[k]).toLowerCase()} ${t}`).join(', ')

/**
 * In: an option. Out: its fixed place in every bar: 0 bet or raise, 1 check or call, 2 fold. Facing an
 * all-in only call and fold are on offer, and call must still be teal and fold still last.
 */
export const placeOf = (o: Option): number => ({ push: 0, passive: 1, fold: 2 })[o.tone]

const COLOURS = { bet: ['bet', 'check', 'fold'], draw: ['draw', 'pat', 'fold'] }
/**
 * In: the kind of step and a place in the bar. Out: the colour's name as micro.css and solver.css
 * know it ("bet", "pat"…). The one mapping from action to colour for cells, blocks, path and lists.
 */
export const colourOf = (kind: Spot['kind'], place: number): string => COLOURS[kind === 'draw' ? 'draw' : 'bet'][place]

/**
 * In: options and a mix in their order. Out: the same shares by place, with 0 for an action not on
 * offer. What `paintBar` takes.
 */
export function byPlace(options: readonly Option[], mix: readonly number[]): number[] {
  const out = [0, 0, 0]
  options.forEach((o, k) => { out[placeOf(o)] = mix[k] })
  return out
}

/**
 * Out: an empty mix bar in the shape the motion helpers paint: three segments in the fixed order and
 * the two gaps between them. Every bar on the page is this element, so an action has one colour and
 * one position everywhere.
 */
export function mixBar(): HTMLElement {
  const bar = h('span', { class: 'm-bar', 'aria-hidden': 'true' })
  for (let k = 0; k < 3; k++) bar.append(h('i', { class: 'm-seg', 'data-a': colourOf('bet', k), 'data-place': k }))
  for (let k = 0; k < 2; k++) bar.append(h('b', { class: 'm-gap' }))
  return bar
}

/**
 * In: a bar, the kind of step, three shares by place (null empties it), how much of the height to
 * fill, a delay in ms. Out: nothing. Sets the colours for this kind of step, then hands the movement
 * to the motion lead's `paintCell`.
 */
export function paintBar(bar: HTMLElement, kind: Spot['kind'], mix: readonly number[] | null, fill = 1, delay = 0): void {
  bar.querySelectorAll<HTMLElement>('.m-seg').forEach((s, k) => { s.dataset.a = colourOf(kind, k) })
  paintCell(bar, { mix: mix ?? [0, 0, 0], fill }, delay)
}

export interface MixLine { el: HTMLElement; set(kind: Spot['kind'], options: readonly Option[], mix: readonly number[] | null, delay?: number): void }

/**
 * Out: a mix bar with its numbers written under it ("bet 36% check 64%"), and a `set` that moves
 * both to a new mix. Row heads, the open bucket and every hand line use it, so reading one teaches all.
 * In: `plain` when whatever holds the line already changes in one go, as the panel does.
 */
export function mixLine(plain = false): MixLine {
  const bar = mixBar()
  const parts = [0, 1, 2].map(() => { const name = h('em'), n = h('b', { class: 'm-num' }); return { name, n, el: h('span', { hidden: true }, name, ' ', n) } })
  const el = h('span', { class: 'mix' }, h('span', { class: 'track' }, bar), h('span', { class: 'mix-words' }, ...parts.map((p) => p.el)))
  let drawn = false
  return {
    el,
    set(kind, options, mix, delay = 0) {
      paintBar(bar, kind, mix && byPlace(options, mix), 1, delay)
      const text = mix && mixText(mix)
      const atOnce = plain || !drawn
      drawn = true
      /** Out: nothing. Writes the names and numbers, all in one frame, so no name ever stands beside another's number. */
      const names = (): void => parts.forEach((p, k) => {
        // an action never taken is left out: "raise 100%" says it all
        p.el.hidden = !text || !options[k] || mix![k] === 0
        if (options[k]) p.name.textContent = tinyName(options[k])
      })
      if (atOnce) names()
      else together(names)
      parts.forEach((p, k) => {
        if (!text || !options[k]) return
        if (atOnce) p.n.textContent = text[k]
        else swapNumber(p.n, text[k])
      })
    },
  }
}

const waiting: (() => void)[] = []
const tick = document.createElement('i')
new MutationObserver(() => { for (const change of waiting.splice(0)) change() }).observe(tick, { childList: true })
let ticks = 0
/**
 * In: a change to labels, colours or what is hidden. Out: nothing. Runs it in the same frame that
 * `swapNumber` puts the new numbers in, so an old number never stands beside a new label. It works by
 * swapping a number nobody sees along with the real ones, and acting when that one changes.
 */
export function together(change: () => void): void {
  waiting.push(change)
  swapNumber(tick, String(++ticks))
}

let armed = true, x = -1, y = -1
addEventListener('pointermove', (e) => {
  if (e.clientX === x && e.clientY === y) return // the browser's own "move" after a layout change
  ;[x, y] = [e.clientX, e.clientY]
  if (!armed) { armed = true; delete document.documentElement.dataset.still }
}, true)
/**
 * Out: nothing. Called when the spot changes: whatever has arrived under a resting pointer stays
 * quiet, with no preview, tag or menu, until the pointer really moves.
 */
export function rest(): void { armed = false; document.documentElement.dataset.still = '' }

/**
 * In: an element, what to do when a mouse is really over it, and when it leaves. Out: nothing.
 * Every hover on the page goes through this, so none answers a pointer that has not moved.
 */
export function hover(el: HTMLElement, on: () => void, off: () => void): void {
  let over = false
  /** In: a pointer arriving. Out: nothing; answers a mouse once, and only after it has really moved. */
  const enter = (e: PointerEvent): void => { if (armed && !over && e.pointerType === 'mouse') { over = true; on() } }
  el.addEventListener('pointerenter', enter)
  el.addEventListener('pointermove', enter)
  el.addEventListener('pointerleave', () => { over = false; off() })
}

let tag: HTMLElement | null = null
let tagTimer = 0
/**
 * In: the element being explained, its lines (the first one strong), and whether to sit above it.
 * Out: nothing. One ink tag serves the whole page; it sits outside the element's own row and never
 * takes the pointer. The first one waits 180 ms for the pointer to rest, so crossing the grid does not
 * flash tags over it; while one is up, the next replaces it at once.
 */
export function showTag(of: HTMLElement, lines: string[], above = false): void {
  clearTimeout(tagTimer)
  tagTimer = window.setTimeout(() => placeTag(of, lines, above), tag?.dataset.on === undefined ? 180 : 0)
}

/** In: as `showTag`. Out: nothing; fills the tag and puts it beside the element, kept inside the window. */
function placeTag(of: HTMLElement, lines: string[], above: boolean): void {
  if (!of.isConnected) return
  tag ??= document.body.appendChild(h('div', { class: 'tag', 'aria-hidden': 'true' }))
  tag.replaceChildren(...lines.map((t, i) => h(i ? 'span' : 'b', { text: t })))
  const r = of.getBoundingClientRect(), { offsetWidth: w, offsetHeight: tall } = tag
  const top = above || r.bottom + 6 + tall > innerHeight ? r.top - 6 - tall : r.bottom + 6
  tag.style.left = `${Math.max(8, Math.min(r.left, innerWidth - w - 8))}px`
  tag.style.top = `${Math.max(8, top)}px`
  tag.dataset.on = ''
}

/** Out: nothing; the ink tag fades. Called on leave, on scroll, and whenever what it described has changed or gone. */
export function hideTag(): void {
  clearTimeout(tagTimer)
  tagTimer = window.setTimeout(() => { delete tag?.dataset.on }, 40)
}
