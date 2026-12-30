/** The path: one tile per step of the hand, in order, each a click back; and the two buttons before it. */
import type { Option, SessionState, Step } from '../core'
import { arriveTile } from '../motion/micro'
import { colourOf, h, hover, placeOf, shortName } from './dom'

export interface PathActions { back(): void; startOver(): void; goTo(cursor: number): void; /** goes back to a decision and takes a different action there */ branch(before: number, key: string): void; /** opens the picker for the first or second board card */ card(which: 1 | 2): void }

interface Tile { id: string; who?: string; what: string; colour?: string; current?: boolean; label: string; go?: () => void; /** the step's other options, each with its colour */ others?: { o: Option; colour: string }[]; before?: number }

/** In: a past step. Out: what its tile says after "P0": "Check", "Bet 2", "drew one". */
function did(s: Step): string {
  if (s.spot.kind === 'draw') return s.key === '1' ? 'drew one' : 'stood pat'
  const o = s.spot.options.find((x) => x.key === s.key)!
  return o.chips > 0 ? `${shortName(o)} ${o.chips}` : shortName(o)
}

/**
 * In: the element to fill and what the tiles do. Out: `render(state)`. Tiles are kept between
 * renders, so only a new one enters and only a dropped one leaves. When the row would overflow, the
 * oldest rounds fold into one tile each, then into one together; past that it scrolls, newest in view.
 */
export function createPath(root: HTMLElement, act: PathActions): { render(s: SessionState): void } {
  const back = h('button', { type: 'button', class: 'btn m-press', 'aria-keyshortcuts': 'Backspace [', onclick: act.back }, h('span', { 'aria-hidden': 'true', class: 'arrow' }), 'Back')
  const over = h('button', { type: 'button', class: 'btn m-press start-over', 'aria-keyshortcuts': 'Home', 'aria-label': 'Start over', onclick: act.startOver }, h('span', { 'aria-hidden': 'true', class: 'arrow first' }), h('span', { text: 'Start over' }))
  const list = h('ol', { class: 'tiles' })
  const menu = h('div', { class: 'pop others m-pop', role: 'group', 'aria-label': 'Other actions here' })
  root.append(back, over, list, menu)
  /** Out: nothing. Softens the left edge of the row while older tiles are scrolled out past it. */
  const fade = (): void => { list.toggleAttribute('data-more', list.scrollLeft > 6) }
  list.addEventListener('scroll', fade, { passive: true })
  const live = new Map<string, HTMLElement>()
  const phone = matchMedia('(max-width: 959px)') // there the row scrolls sideways instead of folding
  let timer = 0
  let openFor: HTMLElement | null = null

  /** In: a tile's button and its step's other options. Out: nothing; lists them under the tile, so a branch can be switched in one click. */
  const open = (from: HTMLElement, t: Tile): void => {
    menu.replaceChildren(...t.others!.map(({ o, colour }) => h('button', { type: 'button', class: 'pop-row', tabindex: -1, 'data-a': colour, onclick: () => { close(); act.branch(t.before!, o.key) } }, h('i', { class: 'dot' }), o.words)))
    menu.style.left = `${from.getBoundingClientRect().left - root.getBoundingClientRect().left}px`
    menu.dataset.open = ''
    openFor = from
  }
  /** Out: nothing. Hides the list of other actions and forgets any timer about to show or hide it. */
  const close = (): void => { clearTimeout(timer); delete menu.dataset.open; openFor = null }
  /** In: what to do and how long to wait. Out: nothing. One timer for opening and closing, so crossing from a tile to its list does not close it. */
  const later = (fn: () => void, ms: number): void => { clearTimeout(timer); timer = window.setTimeout(fn, ms) }
  menu.addEventListener('pointerenter', () => clearTimeout(timer))
  menu.addEventListener('pointerleave', () => later(close, 120))
  menu.addEventListener('focusout', (e) => { if (!menu.contains(e.relatedTarget as Node)) close() })
  menu.addEventListener('keydown', (e) => {
    const rows = [...menu.children] as HTMLElement[]
    const i = rows.indexOf(document.activeElement as HTMLElement)
    if (e.key === 'ArrowDown') rows[(i + 1) % rows.length].focus()
    else if (e.key === 'ArrowUp' && i > 0) rows[i - 1].focus()
    else if (e.key === 'ArrowUp' || e.key === 'Escape') { openFor?.focus(); close() } else return
    e.preventDefault()
    e.stopPropagation()
  })

  /** In: the state and how many of the oldest rounds to fold. Out: the tiles, in order, as plain data. */
  const tilesOf = (s: SessionState, folded: number): Tile[] => {
    /** In: a folded round's steps. Out: the round in a few words, "check, bet, call". */
    const says = (steps: Step[]): string => steps.map((x) => (x.spot.kind === 'draw' ? (x.key === '1' ? 'one' : 'pat') : did(x).replace(/ \d+$/, '').toLowerCase())).join(', ')
    const played = s.timeline.filter((x) => x.played)
    const tiles: Tile[] = [{ id: `b${s.hand.board1.label}`, what: `Board ${s.hand.board1.glyph}`, label: `Board ${s.hand.board1.glyph}: change this card`, go: () => act.card(1) }]
    const rounds = ['First bet', 'Draw'].slice(0, folded)
    const early = played.filter((x) => rounds.includes(x.street))
    if (folded === 3 && early.length) tiles.push({ id: 'fAll', what: 'First round', label: `First round: ${says(early)}. Back to its start.`, go: () => act.goTo(0) })
    else for (const street of rounds) {
      const steps = played.filter((x) => x.street === street)
      if (steps.length) tiles.push({ id: `f${street}`, who: street, what: says(steps), label: `Back to the start of the ${street.toLowerCase()}`, go: () => act.goTo(steps[0].before) })
    }
    for (const x of played) {
      if (rounds.includes(x.street)) continue
      if (x.actor === null) { tiles.push({ id: `c${x.key}`, what: x.words.replace('Dealt ', ''), who: '2nd card', label: `Second board card ${x.words.slice(6)}: change it`, go: () => act.card(2) }); continue }
      tiles.push({
        id: `${x.before}${x.key}`, who: `P${x.actor}`, what: did(x), colour: colourOf(x.spot.kind, placeOf(x.spot.options.find((o) => o.key === x.key)!)), before: x.before,
        label: `Player ${x.actor} ${did(x).toLowerCase()}: go back to this decision`, go: () => act.goTo(x.before), others: x.spot.options.filter((o) => o.key !== x.key).map((o) => ({ o, colour: colourOf(x.spot.kind, placeOf(o)) })),
      })
    }
    const { spot } = s
    const now = spot.kind === 'over' ? (spot.endedBy === 'fold' ? 'Fold: hand over' : 'Showdown') : spot.kind === 'board2' ? '2nd board card' : spot.kind === 'draw' ? `P${spot.actor!} to draw` : `P${spot.actor!} to act`
    tiles.push({ id: `now${s.hand.cursor}`, what: now, current: true, label: now })
    return tiles
  }

  /** In: one tile's data. Out: its list item, wired up. A current tile is not a button: there is nowhere to go. */
  const make = (t: Tile): HTMLElement => {
    const inner = [t.who ? h('span', { class: 'who', text: t.who }) : null, h('span', { class: 'did', text: t.what })]
    if (t.current) return h('li', {}, h('span', { class: 'tile', 'aria-current': 'step', tabindex: -1 }, ...inner))
    const b = h('button', { type: 'button', class: 'tile m-press', 'data-a': t.colour, 'aria-label': t.label, onclick: () => { close(); t.go!() } }, ...inner)
    if (t.others?.length) {
      hover(b, () => later(() => open(b, t), 150), () => later(close, 120))
      b.addEventListener('focus', () => { if (b.matches(':focus-visible')) open(b, t) })
      b.addEventListener('blur', (e) => { if (!menu.contains(e.relatedTarget as Node)) close() })
      b.addEventListener('keydown', (e) => { if (e.key === 'ArrowDown') { e.preventDefault(); (menu.firstElementChild as HTMLElement).focus() } })
    }
    return h('li', {}, b)
  }

  return {
    render(s) {
      close()
      back.toggleAttribute('disabled', s.hand.cursor === 0)
      over.toggleAttribute('disabled', s.hand.cursor === 0)
      const before = new Set(live.keys())
      const hadFocus = list.contains(document.activeElement)
      for (let folded = 0; folded <= 3; folded++) {
        const tiles = tilesOf(s, folded)
        const keep = new Set(tiles.map((t) => t.id))
        for (const [id, li] of live) if (!keep.has(id)) { li.remove(); live.delete(id) }
        for (const t of tiles) {
          let li = live.get(t.id)
          if (!li) { li = make(t); live.set(t.id, li) }
          if (list.children[tiles.indexOf(t)] !== li) list.insertBefore(li, list.children[tiles.indexOf(t)] ?? null)
        }
        const last = list.lastElementChild as HTMLElement
        if (phone.matches || last.offsetLeft + last.offsetWidth <= list.clientWidth) break
      }
      if (hadFocus && !list.contains(document.activeElement)) list.querySelector<HTMLElement>('[aria-current]')!.focus({ preventScroll: true })
      list.scrollLeft = list.scrollWidth
      fade()
      if (before.size) for (const [id, li] of live) if (!before.has(id)) arriveTile(li)
    },
  }
}
