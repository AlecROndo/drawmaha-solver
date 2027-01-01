/**
 * The detail panel: "Find a hand" (a field and the deck), the answer for that one hand, and the
 * hands inside an opened bucket. On a phone the same element is the bottom sheet.
 */
import { ROWS, card, columns, deck, explainMissing, handsIn, highFirst, lookup, parseHand, type Analysis, type Bucket, type Card, type HandRow, type SessionState } from '../core'
import { crossfade } from '../motion/micro'
import { byPlace, colourOf, face, h, hideTag, hover, mixBar, mixLine, mixText, paintBar, placeOf, shareText, shortName, showTag, together } from './dom'

export interface PanelView {
  /** `a` is the answer on screen, which at the end of a hand is the last decision's */
  render(s: SessionState, a: Analysis | null): void
  /** puts the cursor in the field; on a phone this opens the sheet first */
  focusField(): void
  field: HTMLInputElement
}
/** one part of a hand's play: "Throws 2♥", 68%, and the colour it is drawn in */
interface Part { words: string; text: string; colour: string }
export interface PanelActions { find(text: string): void; close(): void; goTo(cursor: number): void }

const CARD = /[2-6]\s*[cdh♣♦♥]/gi
/** In: whatever is in the field. Out: the whole cards in it, in the order they went in, and the thrown one if named. Half-typed text is ignored. */
function cardsIn(text: string): { held: string[]; threw: string | null } {
  const [held, threw = ''] = text.split(/\s*(?:threw|\/)\s*/i)
  const read = (t: string): string[] => [...new Set((t.match(CARD) ?? []).map((m) => card(m.replace(/\s/g, '').toLowerCase()).label))]
  return { held: read(held).slice(0, 3), threw: read(threw)[0] ?? null }
}
/** In: cards as labels. Out: the text the field shows for them, which is also what a person would type. */
const textOf = (held: string[], threw: string | null): string => held.join(' ') + (threw ? ` threw ${threw}` : '')

/** In: a hand and the board size. Out: "Flush, pairs the board", the name of the bucket it lives in. */
const bucketName = (row: number, col: number, board: number): string => `${ROWS[row].label}, ${columns(board).cols[col].label.toLowerCase()}`

/**
 * In: a hand at a draw, and how many parts there is room for (the most common are kept). Out: the
 * parts of its play in real cards, in the bar's order: what it throws, then "stands pat". The file's
 * own names for the thrown card's place stop here.
 */
function throwsOf(x: HandRow, room = 4): Part[] {
  const t = x.throws!
  return [...t.cards.map((c) => ({ words: `throws ${c.card.glyph}`, share: c.freq, colour: 'draw' })), { words: 'stands pat', share: t.standPat, colour: 'pat' }]
    .filter((p) => p.share > 0).sort((p, q) => q.share - p.share).slice(0, room).sort((p, q) => Number(p.colour === 'pat') - Number(q.colour === 'pat'))
    .map((p) => ({ ...p, text: shareText(p.share) }))
}

/**
 * In: the panel element and what its controls do. Out: the view. The field, deck and slots are
 * built once and only change state, so the pointer never loses the card it is over.
 */
export function createPanel(root: HTMLElement, on: PanelActions): PanelView {
  let sort: 'push' | 'share' = 'push'
  let slotThrown = false // the next deck card goes to the "card thrown" slot
  let state: SessionState
  let answer: Analysis | null = null
  let openKey = ''
  let listed: { a: Analysis | null; key: string } = { a: null, key: '' }

  const field = h('input', { type: 'text', id: 'find', class: 'field', placeholder: '6c 4c 3c', autocomplete: 'off', autocapitalize: 'off', spellcheck: 'false', 'aria-describedby': 'find-says', 'aria-keyshortcuts': '/' })
  const clear = h('button', { type: 'button', class: 'text-btn m-press', hidden: true, onclick: () => { slotThrown = false; on.find(''); field.value = ''; field.focus({ preventScroll: true }) } }, 'Clear')
  const says = h('p', { class: 'says', id: 'find-says', role: 'status' })
  const keys = deck().map((c) => {
    const b = h('button', { type: 'button', class: 'pick m-press', 'data-card': c.label, onclick: () => pick(c) }, face(c))
    hover(b, () => { if (b.dataset.off !== undefined) showTag(b, [`${c.glyph} is on the board`]) }, hideTag)
    return b
  })
  const pad = h('div', { class: 'deck', role: 'group', 'aria-label': 'Pick three cards' }, ...['c', 'd', 'h'].flatMap((s) => deck().map((c, i) => [c, keys[i]] as const).filter(([c]) => c.suit === s).map(([, b]) => b)))

  const slots = h('div', { class: 'slots' })
  const title = h('p', { class: 'hand-title' })
  const big = h('div', { class: 'hand-mix' })
  const bar = mixBar()
  const barBox = h('div', { class: 'track hand-bar' }, bar)
  const note = h('p', { class: 'hand-note' })
  const by = h('div', { class: 'by-thrown' })
  const result = h('section', { class: 'result', 'aria-label': 'This hand', 'aria-live': 'polite' }, h('div', { class: 'result-head' }, slots, title), barBox, big, note, by)

  const bTitle = h('h2')
  const bCount = h('p')
  const bMix = mixLine(true)
  const shut = h('button', { type: 'button', class: 'x m-press', 'aria-label': 'Close this bucket', onclick: on.close })
  const sorts = (['push', 'share'] as const).map((k) => h('button', { type: 'button', class: 'sort m-press', 'data-sort': k, onclick: () => { sort = k; list() } }))
  const lines = h('div', { class: 'lines' })
  const bucket = h('section', { class: 'bucket', hidden: true }, h('div', { class: 'bucket-head' }, h('div', {}, bTitle, bCount), shut), bMix.el, h('div', { class: 'sorts', role: 'group', 'aria-label': 'Sort the hands' }, ...sorts), lines)

  const body = h('div', { class: 'panel-body' }, pad, result, bucket)
  root.append(
    h('div', { class: 'grab', 'aria-hidden': 'true' }),
    h('div', { class: 'find' }, h('div', { class: 'find-top' }, h('label', { for: 'find', text: 'Find a hand' }), clear, h('button', { type: 'button', class: 'x sheet-x m-press', 'aria-label': 'Close' })), field, says),
    body,
  )
  /** Out: nothing. Fades the foot of the panel while part of the answer is still below it. */
  const more = (): void => { body.toggleAttribute('data-more', !root.hasAttribute('data-bucket') && body.scrollHeight - body.scrollTop - body.clientHeight > 8) }
  body.addEventListener('scroll', more, { passive: true })
  new ResizeObserver(more).observe(body)
  /** Out: how the panel may scroll itself: smoothly, or in one step for a visitor who asked for less motion. */
  const pace = (): ScrollBehavior => (matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth')
  const phone = matchMedia('(max-width: 959px)')
  let scrolledFor = ''
  /** Out: nothing. When a hand has a list of what it threw and under two of its lines are in view, brings the answer to the top, once per hand and spot; the deck is a short scroll back up. A cleared hand brings the deck back. */
  function showThrown(): void {
    const key = by.childElementCount && !root.hasAttribute('data-bucket') ? `${field.value} ${state.hand.cursor}` : ''
    if (key && key !== scrolledFor) {
      const box = body.getBoundingClientRect()
      if (by.getBoundingClientRect().top + 90 > box.bottom) body.scrollTo({ top: body.scrollTop + result.getBoundingClientRect().top - box.top, behavior: pace() })
    } else if (!key && scrolledFor) body.scrollTo({ top: 0, behavior: pace() })
    scrolledFor = key
    more()
  }
  field.addEventListener('input', () => { slotThrown = false; on.find(field.value) })

  /** In: a deck card that was clicked. Out: nothing. Adds it, takes it back out, or, when three are held, lets it replace the oldest. */
  function pick(c: Card): void {
    if (state.spot.board.some((b) => b.id === c.id)) return
    let { held, threw } = cardsIn(field.value)
    if (slotThrown && !held.includes(c.label)) { threw = threw === c.label ? null : c.label; slotThrown = false } else if (threw === c.label) threw = null
    else if (held.includes(c.label)) { held = held.filter((x) => x !== c.label); threw = null } else { held = [...held, c.label].slice(-3); threw = null }
    field.value = textOf(held, threw)
    on.find(field.value)
  }

  /** Out: nothing. Draws the three slots (four once the player has thrown a card) from the cards in the field, so picking shows its progress. */
  function drawSlots(held: string[], threw: string | null, mayThrow: boolean): void {
    const key = [...held, '|', threw, mayThrow, slotThrown].join()
    if (slots.dataset.key === key) return
    slots.dataset.key = key
    const three = held.length === 3 ? highFirst(held.map(card)) : held.map(card)
    slots.replaceChildren(...[0, 1, 2].map((i) => (three[i] ? face(three[i]) : h('span', { class: 'card slot' }))))
    if (!mayThrow || held.length < 3) return
    slots.append(h('button', { type: 'button', class: 'thrown m-press', 'data-on': slotThrown, 'aria-pressed': String(slotThrown), 'aria-label': threw ? `Card thrown: ${card(threw).glyph}. Remove it.` : 'Card thrown: pick one, if you know it', onclick: () => {
      if (threw) on.find(field.value = textOf(held, null))
      else { slotThrown = !slotThrown; paint() }
    } }, threw ? face(card(threw)) : h('span', { class: 'card slot' }), h('small', { text: 'card thrown' })))
  }

  /** In: parts of a play. Out: nothing; prints them as the largest type in the panel. */
  const bigMix = (parts: Part[]): void => big.replaceChildren(...parts.map((p) => h('span', { 'data-a': p.colour }, h('em', { text: p.words }), ' ', h('b', { text: p.text }))))
  /** In: an answer and a mix over its actions. Out: the same as parts: "Bet" 69%, "Check" 31%. */
  const partsOf = (a: Analysis, mix: readonly number[]): Part[] => mixText(mix).map((text, k) => ({ words: shortName(a.actions[k]), text, colour: colourOf(a.spot.kind, placeOf(a.actions[k])) }))

  /** Out: nothing. Answers "what does the player to act do with this hand here?", or says plainly why there is no answer. */
  function hand(s: SessionState, a: Analysis | null): void {
    const parsed = parseHand(s.findText)
    const { held, threw } = cardsIn(s.findText)
    const mayThrow = a !== null && a.spot.kind === 'bet' && a.spot.thrown[a.actor] === 1
    drawSlots(held, threw, mayThrow)
    const found = parsed.ok && a ? lookup(a, s.findText) : null
    const problem = !parsed.ok ? parsed : found && !found.ok ? found : null
    const wrong = problem !== null && problem.code !== 'incomplete' && problem.code !== 'unreached' && s.findText !== ''
    says.textContent = s.notice ?? (slotThrown ? 'Pick the card it threw.' : wrong ? problem.message : s.findText !== '' && held.length > 0 && problem?.code === 'incomplete' ? problem.message : '')
    says.toggleAttribute('data-wrong', wrong && !s.notice && !slotThrown)
    field.setAttribute('aria-invalid', String(wrong))
    big.replaceChildren(); by.replaceChildren(); note.textContent = ''; title.replaceChildren()
    paintBar(bar, 'bet', null)
    result.dataset.state = 'empty'
    if (wrong && held.length === 3) return // three cards are there; the line under the field says what is wrong with them
    if (!parsed.ok || wrong) { title.replaceChildren(h('span', { text: held.length === 0 ? 'Pick or type three cards.' : `Pick ${['', 'two more', 'one more'][held.length] ?? 'three cards'}.` }), h('span', { class: 'hint', text: 'Or click any box to see its hands.' })); return }
    result.dataset.state = 'found'
    if (s.spot.kind === 'board2') { title.textContent = "Deal the card to see this hand's play."; return }
    if (!found) return
    if (!found.ok) { note.textContent = found.message; return }
    const x = found.hand
    title.replaceChildren(h('b', { text: ROWS[x.row].label }), h('span', { text: columns(a!.spot.board.length).cols[x.col].label + (a!.spot.board.length === 2 ? ' with the board' : '') }))
    title.setAttribute('aria-label', `${x.cards.map((c) => c.glyph).join(' ')}: ${bucketName(x.row, x.col, a!.spot.board.length)}`)
    if (!x.reached) {
      result.dataset.state = 'never'
      note.append(h('b', { text: 'The solver never reaches this spot with this hand.' }), ' ')
      bigMix(partsOf(a!, x.stored!))
      big.append(h('small', { text: 'not trained here' }))
      paintBar(bar, a!.spot.kind, byPlace(a!.actions, x.stored!))
      void whyMissing(s, x)
      return
    }
    paintBar(bar, a!.spot.kind, byPlace(a!.actions, x.mix!))
    bigMix(x.throws ? throwsOf(x).map((p) => ({ ...p, words: p.words[0].toUpperCase() + p.words.slice(1) })) : partsOf(a!, x.mix!))
    if (x.byThrown && !threw) {
      note.textContent = 'Averaged over what it threw:'
      by.append(...x.byThrown.map((t) => {
        const line = mixLine(true)
        line.set(a!.spot.kind, a!.actions, t.mix)
        return h('button', { type: 'button', class: 'line m-press', disabled: t.mix === null, onclick: () => on.find(field.value = textOf(held, t.card.label)) },
          h('span', { class: 'line-cards' }, h('small', { text: 'threw' }), face(t.card)), t.mix ? line.el : h('span', { class: 'never', text: 'never gets here' }), h('span', { class: 'line-share', text: t.mix ? shareText(t.weight / x.weight) : '' }))
      }))
    }
  }

  /** In: the state and a hand that never arrives. Out: nothing; adds the earlier decision that rules it out, as a link to it, once worked out. */
  async function whyMissing(s: SessionState, x: HandRow): Promise<void> {
    const why = s.strategy && await explainMissing(s.strategy, s.hand, x.cards).catch(() => null)
    if (!why || state !== s || note.querySelector('button')) return
    note.append(h('button', { type: 'button', class: 'text-btn', onclick: () => on.goTo(why.step) }, `${why.words.replace(' here.', ' earlier')}: see where`))
  }

  /** Out: nothing. Lists the open bucket's hands, twins on one line. Rebuilt only when the bucket, the order or the answer changed. */
  function list(): void {
    const a = answer
    const b = state.bucket
    if (!b || !a) return
    const push = shortName(a.actions[0]).toLowerCase()
    sorts[0].textContent = a.spot.kind === 'draw' ? 'Most drawing' : a.actions[0].tone === 'push' ? `Most ${{ bet: 'betting', raise: 'raising', 'all-in': 'all-in' }[push] ?? push}` : `Most ${push}`
    sorts[1].textContent = 'Most common'
    sorts.forEach((x) => x.setAttribute('aria-pressed', String(x.dataset.sort === sort)))
    const pinned = parseHand(state.findText)
    const pinnedKey = pinned.ok ? pinned.cards.map((c) => c.label).join('') : ''
    const key = `${b.row}.${b.col}.${sort}`
    if (listed.a !== a || listed.key !== key) {
      if (listed.key !== key) lines.scrollTop = 0
      listed = { a, key }
      lines.replaceChildren(...handsIn(a, b, { mergeSuits: true, sort }).map((x) => row(a, x)))
      if (!lines.childElementCount) lines.append(h('p', { class: 'never', text: 'The solver never plays into this spot.' }))
    }
    for (const l of lines.children) l.toggleAttribute('data-pinned', pinnedKey !== '' && (l as HTMLElement).dataset.hands!.split(' ').includes(pinnedKey))
  }

  /** In: an answer and one hand in it. Out: its line: three cards, its mix (named cards at a draw), and its part of all hands here. A click pins it. */
  function row(a: Analysis, x: HandRow): HTMLElement {
    const mix = mixLine(true)
    if (x.mix) mix.set(a.spot.kind, a.actions, x.mix)
    if (x.mix && x.throws) mix.el.querySelector('.mix-words')!.replaceChildren(...throwsOf(x, 2).map((p) => h('span', {}, h('em', { text: p.words }), ' ', h('b', { text: p.text }))))
    const all = [x.cards, ...x.twins]
    const spelled = all.map((cs) => cs.map((c) => c.glyph).join(' '))
    const el = h('button', { type: 'button', class: 'line m-press', 'data-hands': all.map((cs) => cs.map((c) => c.label).join('')).join(' '), 'data-never': !x.reached, onclick: () => on.find(field.value = textOf(x.cards.map((c) => c.label), null)) },
      h('span', { class: 'line-cards' }, ...x.cards.map(face), x.twins.length ? h('small', { text: `×${all.length}`, 'aria-label': `and ${spelled.slice(1).join(', ')}` }) : null),
      x.mix ? mix.el : h('span', { class: 'never', text: 'never gets here' }),
      h('span', { class: 'line-share', text: x.mix ? shareText(x.weight) : '' }))
    if (x.twins.length) {
      hover(el, () => showTag(el, [spelled.join('  and  '), 'Same hand in another suit: played the same.']), hideTag)
    }
    return el
  }

  /** Out: nothing. Draws the open bucket's name, size and mix above its hands. */
  function head(a: Analysis, b: Bucket): void {
    const { cols } = columns(a.spot.board.length)
    const cells = a.grid.cells.filter((c) => c.row === b.row && (b.col === undefined || c.col === b.col))
    const weight = cells.reduce((n, c) => n + c.weight, 0)
    bTitle.replaceChildren(ROWS[b.row].label, ...(b.col === undefined ? [] : [h('span', { text: ' × ' }), cols[b.col].label]))
    bCount.textContent = `${cells.reduce((n, c) => n + c.hands, 0)} hands · ${shareText(weight)} of hands here`
    bMix.set(a.spot.kind, a.actions, b.col === undefined ? a.grid.rows[b.row].mix : cells[0].mix)
  }

  /** Out: nothing. Brings every part of the panel up to the present state. */
  function paint(): void {
    const s = state
    const a = answer
    const typed = s.findText
    if (document.activeElement !== field) field.value = typed.replace(/([2-6][cdh])(?=[2-6])/gi, '$1 ')
    clear.hidden = typed === ''
    const { held, threw } = cardsIn(typed)
    if (held.length < 3 || threw) slotThrown = false
    deck().forEach((c, i) => {
      const off = s.spot.board.some((b) => b.id === c.id)
      const inHand = held.includes(c.label)
      keys[i].toggleAttribute('data-off', off)
      keys[i].toggleAttribute('data-now', inHand)
      keys[i].toggleAttribute('data-gone', c.label === threw)
      keys[i].setAttribute('aria-pressed', String(inHand))
      keys[i].setAttribute('aria-disabled', String(off))
      keys[i].setAttribute('aria-label', `${c.glyph}${off ? ', on the board' : ''}`)
      keys[i].tabIndex = off ? -1 : 0
    })
    const open = s.bucket !== null && a !== null
    root.toggleAttribute('data-bucket', open)
    bucket.hidden = !open
    pad.hidden = open
    hand(s, a)
    result.hidden = open && !parseHand(typed).ok
    if (open) { head(a, s.bucket!); list() }
    showThrown()
  }

  return {
    field,
    render(s, a) {
      state = s
      // while the next answer is on its way the old one stays; the numbers change once
      if (s.busy && a === null && answer) { field.setAttribute('aria-busy', 'true'); return }
      field.removeAttribute('aria-busy')
      const spotChanged = answer !== null && a !== answer
      answer = a
      const key = s.bucket && a ? `${s.bucket.row}.${s.bucket.col}` : ''
      const swapped = key !== openKey
      openKey = key
      // typing must answer at once; a new spot changes in the same frame as the page's other numbers; a new bucket fades over
      if (document.activeElement === field) paint()
      else if (spotChanged) together(paint)
      else if (swapped) void crossfade(body, () => {
        paint()
        // a box opened on a phone with a hand chosen shows its hands first; the chosen hand is a scroll above
        if (phone.matches && key) body.scrollTop += bucket.getBoundingClientRect().top - body.getBoundingClientRect().top
      })
      else paint()
    },
    focusField: () => field.focus({ preventScroll: true }),
  }
}
