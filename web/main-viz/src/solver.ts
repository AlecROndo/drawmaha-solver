/**
 * The solver page. This file only connects things: core's session holds the hand and the
 * answers, each file in solver/ draws one region, and motion/ owns how changes move.
 */
import { analyse, createSession, goTo, lookup, play, type Analysis, type Bucket, type SessionState } from './core'
import { crossfade, dealCard, pageLinks, swapNumber } from './motion/micro'
import { createActs } from './solver/acts'
import { createChip } from './solver/chip'
import { face, h, hideTag, mixText, mixWords, rest, shareText, shortName, together } from './solver/dom'
import { createGrid, type GridView } from './solver/grid'
import { createPanel } from './solver/panel'
import { createPath } from './solver/path'
import { createPicker, type PickerView } from './solver/picker'
import { createSheet } from './solver/sheet'
import { createTrail } from './solver/trail'
import { explorerAddress, leaveFor } from './old-links'

// the range explorer had this address before; a link into it goes on to where it lives now
pageLinks()
await leaveFor(explorerAddress(location.hash))
addEventListener('hashchange', (e) => void leaveFor(explorerAddress(new URL(e.newURL).hash)))

/** In: an element's id. Out: that element, which solver.html always has. */
const at = (id: string): HTMLElement => document.getElementById(id)!
const main = at('solver'), region = at('region'), spotHead = at('spot'), live = at('live'), findOpen = at('find-open')

const session = createSession({ from: location.hash })
const trail = createTrail(session)
/** which board card the visitor asked to change; null when the grid should show */
let picking: 1 | 2 | null = null

/** In: a move through the hand. Out: nothing; puts the card picker away first, because choosing an action means the visitor is done with it. */
const move = (go: () => void): void => { picking = null; go() }
/** In, out: nothing. One step back along the hand. */
const back = (): void => move(session.back)
/** In, out: nothing. Back to the first decision, same board card. */
const startOver = (): void => move(session.startOver)

const path = createPath(at('path'), {
  back, startOver,
  goTo: (cursor) => move(() => session.goTo(cursor)),
  branch: (before, k) => move(() => { session.goTo(before); session.play(k) }),
  card: (which) => { picking = which; draw() },
})
const acts = createActs(at('acts'), { take: (k) => move(() => session.play(k)), preview: (place) => grid?.preview(place), back, startOver })
const panel = createPanel(at('panel'), { find: session.find, close: () => closeBucket(), goTo: (c) => { sheet.close(); move(() => session.goTo(c)) } })
const sheet = createSheet(at('panel'), at('scrim'), () => { if (session.get().bucket) session.selectBucket(null) })
const chip = createChip(at('by'), session.setStrategy)
findOpen.addEventListener('click', () => { if (session.get().bucket) session.selectBucket(null); sheet.open(findOpen) })
// a line that travels under the path while a spot is slow, and the two sentences that can stand in the grid's place
const waiting = main.appendChild(h('div', { class: 'waiting', 'aria-hidden': 'true' }))
const failed = h('div', { class: 'failed', role: 'alert' }, h('span', { text: "Couldn't load the strategy." }), h('button', { type: 'button', class: 'btn m-press', onclick: session.retry }, 'Retry'))
const never = h('p', { class: 'failed', text: 'The solver never plays into this spot. Step back, or take another action.' })

/** Out: nothing. Closes the open bucket and gives the keyboard back to the grid if it was inside the panel. */
function closeBucket(): void {
  const inside = at('panel').contains(document.activeElement)
  if (sheet.close()) return
  session.selectBucket(null)
  if (inside) grid?.focus()
}

let grid: GridView | null = null
let picker: PickerView | null = null
/** what stands in the grid's place: the grid with 5 or 7 columns, or the picker and what it picks */
let mode = ''
let fading = false
let painted: Analysis | null = null
/** the answer the grid and panel show: this spot's, or at the end of a hand the last decision's */
let shown: Analysis | null = null

/** In: a bucket the visitor clicked. Out: nothing; opens it, or closes it if it was open. On a phone the sheet comes up with it. */
function openBucket(b: Bucket): void {
  const now = session.get().bucket
  if (now && now.row === b.row && now.col === b.col) return closeBucket()
  session.selectBucket(b)
  sheet.open(document.activeElement as HTMLElement)
}

/** In: the state. Out: what should stand in the grid's place now. While an answer is on its way, whatever is there stays. */
function modeFor(s: SessionState): string {
  if (picking === 1) return 'pick first'
  if (picking === 2 && s.spot.board.length === 2) return 'pick swap'
  if (s.spot.kind === 'board2') return 'pick second'
  if (s.busy && mode.startsWith('grid')) return mode
  if (s.busy && mode === 'pick second') return mode
  return `grid ${s.spot.board.length}`
}

/** Out: nothing. Fills the grid's place for the present mode, reading the state afresh because a cross-fade may have delayed it. */
function fill(): void {
  const s = session.get(), next = modeFor(s)
  if (next === mode) return
  const had = region.contains(document.activeElement) || document.activeElement === document.body
  mode = next
  grid = picker = null
  hideTag()
  const pickingNow = !next.startsWith('grid')
  // one deck at a time: the panel's own steps back while a board card is chosen
  at('panel').inert = pickingNow
  if (!pickingNow) {
    grid = createGrid(Number(next.slice(5)), openBucket)
    region.replaceChildren(grid.el)
    painted = null
    paintGrid(s)
    if (had && usedKeys && document.activeElement === document.body && s.strategy) grid.focus()
    return
  }
  const first = s.spot.board[0], second = s.spot.board[1] ?? null
  /** In: the picked card. Out: nothing; deals it or swaps it in, or just closes the picker if it is the card already there. */
  const deal = (label: string): void => {
    const which = picking
    picking = null
    if (label === (which === 1 ? first : second)?.label) draw()
    else if (which === 1) session.setBoard1(label)
    else session.setBoard2(label)
  }
  const one = next === 'pick first'
  picker = createPicker({ which: one ? 1 : 2, taken: one ? second : first, now: one ? first : second, onPick: deal, onCancel: next === 'pick second' ? null : () => { picking = null; draw() } })
  region.replaceChildren(picker.el)
  picker.focus()
}

/** In: the state. Out: nothing. Repaints the grid if its answer changed, then marks the open bucket and the pinned hand. */
function paintGrid(s: SessionState): void {
  if (!grid) return
  if (shown && shown !== painted && shown.grid.cols.length === Number(grid.el.dataset.cols)) {
    // only a strategy switch sweeps and rings: the same spot, answered by somebody else
    const switched = painted !== null && painted.strategyId !== shown.strategyId
    grid.paint(shown, switched)
    painted = shown
  }
  grid.select(s.bucket)
  const found = shown && s.findText ? lookup(shown, s.findText) : null
  grid.pin(found?.ok ? found.hand : null)
  main.toggleAttribute('data-over', s.spot.kind === 'over')
}

const potN = h('b'), callN = h('b')
const toCall = h('span', {}, h('i', { text: '· ' }), callN, ' to call')
const pot = h('p', { class: 'pot' }, h('span', {}, 'Pot ', potN), toCall)
/** In: the state. Out: nothing. Writes the sentence, board and pot above the grid; the board cards are buttons that open the picker. */
function drawSpot(s: SessionState): void {
  const { spot } = s
  // the amount to call is printed beside the pot, so the sentence keeps only what is faced
  const facing = /facing an? (bet|raise|all-in)/.exec(spot.detail)?.[1]
  const detail = facing === 'bet' ? `facing a bet of ${spot.toCall}` : facing ? `facing ${facing === 'all-in' ? 'an' : 'a'} ${facing}` : spot.detail
  const now = [spot.headline, detail, spot.pot, spot.toCall, ...spot.board.map((c) => c.label)].join()
  if (spotHead.dataset.now === now) return
  const first = !spotHead.dataset.now
  spotHead.dataset.now = now
  // what has just arrived under a resting pointer is not being pointed at
  if (!first) { rest(); grid?.preview(null); hideTag() }
  if (first) { potN.textContent = String(spot.pot); callN.textContent = String(spot.toCall); headFor(spot, detail); return }
  together(() => headFor(spot, detail))
  swapNumber(potN, String(spot.pot))
  if (spot.toCall) swapNumber(callN, String(spot.toCall))
}

/** In: a spot and its detail in words. Out: nothing. Puts the sentence, the cards and "to call" in the head; the pot's own number is swapped by `drawSpot`. */
function headFor(spot: SessionState['spot'], detail: string): void {
  toCall.hidden = !spot.toCall
  const had = [...spotHead.querySelectorAll('.board-card')].map((c) => c.textContent)
  const focused = (document.activeElement as HTMLElement | null)?.dataset?.board
  const cards = spot.board.map((c, i) => h('button', { type: 'button', class: 'board-card m-press', 'data-board': i + 1, 'aria-label': `Board card ${c.glyph}: change it`, onclick: () => { picking = (i + 1) as 1 | 2; draw() } }, face(c)))
  const who = spot.headline.replace(/^(Player \d)('s draw)?.*/, '$1$2')
  spotHead.replaceChildren(
    h('p', { class: 'says-who' }, h('b', { text: who }), spot.headline.slice(who.length), h('span', { class: 'detail' }, h('i', { text: ' · ' }), detail)),
    h('div', { class: 'board', role: 'group', 'aria-label': 'Board' }, h('small', { class: 'board-label', text: 'Board' }), ...cards, ...(spot.board.length === 1 ? [h('span', { class: 'card slot' }), h('small', {}, 'after', h('br'), 'the draw')] : [])),
    pot)
  if (had.length) cards.forEach((c) => { if (!had.includes(c.textContent)) dealCard(c) })
  if (focused) spotHead.querySelector<HTMLElement>(`[data-board="${focused}"]`)?.focus({ preventScroll: true })
}

let spoken = ''
/** In: the state. Out: nothing. Tells a screen reader about each new spot once its numbers are in, in one sentence. */
function speak(s: SessionState): void {
  if (s.busy) return
  const a = s.analysis
  const text = `${s.spot.headline}, ${s.spot.detail}. Board ${s.spot.board.map((c) => c.glyph).join(' ')}. Pot ${s.spot.pot}.${a?.reached ? ` ${mixWords(a.actions, a.actions.map((x) => x.freq))}.` : ''}`
  if (text !== spoken) live.textContent = spoken = text
}

/** In: the state. Out: nothing. On a phone the "Find a hand" button carries the pinned hand's answer, so it can be followed with the sheet closed. */
function drawFindButton(s: SessionState): void {
  const found = shown && s.findText ? lookup(shown, s.findText) : null
  if (!shown || !found?.ok) { findOpen.textContent = 'Find a hand'; return }
  const x = found.hand
  const does = !x.mix ? 'never gets here' : x.throws
    ? [...x.throws.cards.map((t) => [`throws ${t.card.glyph}`, t.freq] as const), ['stands pat', x.throws.standPat] as const].sort((p, q) => q[1] - p[1]).slice(0, 2).map(([w, f]) => `${w} ${shareText(f)}`).join(' · ')
    : mixText(x.mix).map((t, k) => `${shortName(shown!.actions[k]).toLowerCase()} ${t}`).join(' · ')
  findOpen.replaceChildren(h('b', { text: x.cards.map((c) => c.glyph).join(' ') }), h('span', { text: does }))
}

let slow = 0
/** Out: nothing. Brings the whole page up to the session's state. Everything above the grid changes at once; the grid waits for its answer. */
function draw(): void {
  const s = session.get()
  if (s.analysis) shown = s.analysis
  else if (!s.busy && s.spot.kind !== 'over') shown = null
  if (s.spot.kind === 'over' && !s.busy && s.strategy) void lastDecision(s)
  chip.render(s.strategyId)
  at('path').style.setProperty('--by', `${at('by').offsetWidth}px`)
  path.render(s)
  acts.render(s)
  drawSpot(s)
  if (modeFor(s) !== mode && !fading) {
    if (!mode) fill()
    else { fading = true; void crossfade(region, fill).then(() => { fading = false; if (modeFor(session.get()) !== mode) draw() }) }
  }
  paintGrid(s)
  panel.render(s, s.busy ? null : shown)
  if (findOpen.childElementCount) together(() => drawFindButton(session.get()))
  else drawFindButton(s)
  speak(s)
  trail.sync()

  clearTimeout(slow)
  if (s.busy) slow = window.setTimeout(() => { main.dataset.slow = ''; waiting.classList.add('m-loading') }, 300)
  else { delete main.dataset.slow; waiting.classList.remove('m-loading') }
  main.setAttribute('aria-busy', String(s.busy))
  if (s.error) region.append(failed)
  else failed.remove()
  if (s.analysis && !s.analysis.reached) region.append(never)
  else never.remove()
  if (!s.busy && !s.error) ahead(s)
}

/** In: the state at the end of a hand. Out: nothing; puts the last decision's answer back on the grid, also when the page was opened at the end from a link. */
async function lastDecision(s: SessionState): Promise<void> {
  const a = await analyse(s.strategy!, goTo(s.hand, s.hand.cursor - 1)).catch(() => null)
  if (!a || a === shown || session.get().hand !== s.hand) return
  shown = a
  paintGrid(session.get())
  panel.render(session.get(), a)
}

let aheadOf: unknown = null
/** In: the state. Out: nothing. Works out the next spots while the reader is reading this one, so taking an action is answered in the same frame even on a slow line. */
function ahead(s: SessionState): void {
  if (aheadOf === s.hand || !s.strategy) return
  aheadOf = s.hand
  const { strategy, hand, spot } = s
  const idle = window.requestIdleCallback ?? ((fn: () => void) => setTimeout(fn, 60))
  const next = [...spot.options]
  /** Out: nothing. Works out one spot in an idle moment, then asks for the next, stopping once the hand has moved on. */
  const one = (): void => {
    const o = next.shift()
    if (o && aheadOf === hand) void analyse(strategy, play(hand, o.key)).catch(() => null).then(() => idle(one))
  }
  setTimeout(() => idle(one), 600)
}

let queued = false
session.subscribe(() => {
  if (queued) return
  queued = true
  // one click can change the session twice (go back, then branch): draw once, at the end
  queueMicrotask(() => { queued = false; draw() })
})

/** whether the last thing used was the keyboard, so focus is only moved for people who use it */
let usedKeys = false
addEventListener('pointerdown', () => { usedKeys = false }, true)
addEventListener('scroll', hideTag, { passive: true, capture: true })
addEventListener('keydown', (e) => {
  usedKeys = true
  if (e.metaKey || e.ctrlKey || e.altKey || e.defaultPrevented) return
  if (e.key === 'Escape') {
    if (picking) { picking = null; draw() } else if (sheet.close()) return
    else if (session.get().bucket) closeBucket()
    else if (document.activeElement === panel.field) panel.field.blur()
    return
  }
  // the phone's sheet is a dialog: while it is up, no key plays an action on the page behind it
  if (sheet.isOpen() || (e.target as Element).closest?.('input')) return
  const s = session.get()
  if (e.key === '1' || e.key === '2' || e.key === '3') acts.take(Number(e.key) - 1)
  else if ((e.key === 'Backspace' || e.key === '[') && s.hand.cursor > 0) back()
  else if (e.key === 'Home' && s.hand.cursor > 0) startOver()
  else if (e.key === '/') { sheet.open(findOpen); panel.focusField() } else if (e.key.toLowerCase() === 'r' && picker) picker.random()
  else return
  e.preventDefault()
})

let lastClick = { time: -1e9, x: 0, y: 0 }
/**
 * In: any click on the page's controls. Out: nothing. Drops the second click of a double click, or
 * of a double tap: the next spot's control is already under the pointer, so it would be taken
 * unread. Back stays put, so fast clicks on it all count; so do keys, whose clicks have no detail.
 */
function onceOnly(e: MouseEvent): void {
  if (e.detail === 0 || !(e.target as Element).closest('button') || (e.target as Element).closest('.path > .btn')) return
  const near = Math.hypot(e.clientX - lastClick.x, e.clientY - lastClick.y) < 12
  if (near && e.timeStamp - lastClick.time < 300) { e.stopPropagation(); e.preventDefault(); return }
  lastClick = { time: e.timeStamp, x: e.clientX, y: e.clientY }
}
main.addEventListener('click', onceOnly, true)

draw()
// a link to an open bucket opens its sheet too
if (session.get().bucket) sheet.open(findOpen)
