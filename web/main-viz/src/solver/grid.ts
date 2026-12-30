/**
 * The bucket grid: six kinds of hand down the side, how they fit the board across the top. A cell
 * says two things on two channels: its colours are the action mix, its height is how many hands.
 */
import { ROWS, ROW_TITLE, columns, type Analysis, type Bucket, type Cell } from '../core'
import { markChanged, press, swapNumber } from '../motion/micro'
import { byPlace, h, hideTag, hover, mixBar, mixLine, mixText, mixWords, paintBar, shareText, shortName, showTag, tinyName, together } from './dom'

const ROW_SHORT = ['High card', 'Pair', 'Straight', 'Flush', 'Str. flush', '3 of a kind']
const COL_SHORT: Record<number, string[]> = {
  5: ['No help', 'Str. draw', 'Flush draw', 'Pairs board', 'Trips board'],
  7: ['HC', 'P', 'St', '2P', '3K', 'Fl', 'SF'],
}
/** between the full names and the phone's: for a narrow column */
const COL_MID: Record<number, string[]> = {
  5: ['No help', 'Straight draw', 'Flush draw', 'Pairs board', 'Trips board'],
  7: ['High card', 'Pair', 'Straight', 'Two pair', '3 of a kind', 'Flush', 'Str. flush'],
}
const SWEEP = 18 // ms of delay per row when the strategy changes

export interface GridView {
  el: HTMLElement
  /** draws an answer; `switched` when only the strategy changed, which sweeps down and rings what moved */
  paint(a: Analysis, switched: boolean): void
  select(bucket: Bucket | null): void
  /** puts the pinned hand's mark in its bucket; null removes it */
  pin(at: Bucket | null): void
  /** keeps one action's colour, by its place in the bars, and fades the rest; null ends it */
  preview(place: number | null): void
  focus(): void
}

/**
 * In: a share of the hands here and the largest one in view. Out: how tall the coloured area is, 0 to
 * 1. The square root keeps a 40-to-1 spread readable; 22% keeps the rarest visible.
 */
const fillOf = (weight: number, largest: number): number => Math.max(0.22, Math.sqrt(weight / largest))

/**
 * In: how many board cards are out (5 columns with one, 7 with two), and
 * what to do when a bucket is opened. Out: the grid, empty. It is built once per betting round and
 * then only repainted, which is why nothing moves between spots except the colours.
 */
export function createGrid(boardCards: number, onOpen: (b: Bucket) => void): GridView {
  const { title, cols } = columns(boardCards)
  const width = cols.length
  let shown: Analysis | null = null
  let at = { row: 0, col: 0 }

  /** In: a full name, a phone's name and one for a narrow column if there is room for more. Out: all of them, of which the stylesheet shows one. */
  const names = (long: string, short: string, mid = long): HTMLElement => h('b', {}, h('span', { class: 'wide', text: long }), h('span', { class: 'mid', text: mid, 'aria-hidden': 'true' }), h('span', { class: 'narrow', text: short, 'aria-hidden': 'true' }))
  const colHeads = cols.map((c, i) => {
    const bar = mixBar(), share = h('span', { text: '\u00a0' }), of = h('span', { class: 'of' })
    const el = h('div', { class: 'col-head' }, names(c.label, COL_SHORT[width][i], COL_MID[width][i]), h('small', {}, share, of), h('span', { class: 'track' }, bar))
    hover(el, () => showTag(el, [c.label, c.long]), hideTag)
    return { el, bar, share, of }
  })
  const rowHeads = ROWS.map((r, i) => {
    const mix = mixLine(), share = h('small', { text: '\u00a0' })
    const el = h('button', { type: 'button', class: 'row-head', tabindex: -1 }, names(r.label, ROW_SHORT[i]), share, mix.el)
    press(el)
    el.addEventListener('click', () => { hideTag(); onOpen({ row: i }) })
    el.addEventListener('focus', () => { at = { row: i, col: -1 }; rove() })
    hover(el, () => showTag(el, [r.label, r.long], i > 3), hideTag)
    return { el, mix, share }
  })
  const cells = ROWS.flatMap((_, row) => cols.map((_, col) => {
    const bar = mixBar(), word = h('span', { class: 'word' }), tiny = h('span', { class: 'word-s' }), num = h('span', { class: 'num' }), share = h('small'), ring = h('i', { class: 'ring' })
    const text = h('span', { class: 'cell-text', 'aria-hidden': 'true' }, h('b', {}, word, tiny, num), share)
    const el = h('button', { type: 'button', class: 'cell', 'data-kind': 'idle', 'data-row': row, 'data-col': col, tabindex: -1 }, bar, text, h('i', { class: 'pin' }), ring)
    press(el)
    el.addEventListener('click', () => { hideTag(); onOpen({ row, col }) })
    el.addEventListener('focus', () => { at = { row, col }; rove(); heads(row, col); if (el.matches(':focus-visible')) explain(row, col) })
    el.addEventListener('blur', () => { heads(null); hideTag() })
    hover(el, () => { heads(row, col); explain(row, col) }, () => { heads(null); hideTag() })
    return { el, bar, word, tiny, num, share, ring, says: '' }
  }))

  const el = h('div', { class: 'grid', role: 'group', 'aria-label': `${ROW_TITLE}, by ${title.toLowerCase()}. Arrow keys move, Enter opens.`, 'data-cols': width, style: `--cols:${width}` },
    h('div', { class: 'axis axis-row', text: ROW_TITLE }), h('div', { class: 'axis axis-col', text: title }), h('p', { class: 'tall-note', text: 'Taller bar, more hands' }),
    h('div', { class: 'corner' }), ...colHeads.map((c) => c.el),
    ...ROWS.flatMap((_, r) => [rowHeads[r].el, ...cells.slice(r * width, (r + 1) * width).map((c) => c.el)]))
  if (width === 7) el.append(h('p', { class: 'col-key', 'aria-hidden': 'true', text: cols.map((c, i) => `${COL_SHORT[7][i]} ${c.label.toLowerCase()}`).join(' · ') }))

  /** In: a place in the grid; column -1 is the row's head. Out: its button. */
  const target = (row: number, col: number): HTMLButtonElement => (col < 0 ? rowHeads[row].el : cells[row * width + col].el)
  /** Out: nothing. Leaves exactly one box in the Tab order, the last one visited, so Tab crosses the grid in one step. */
  function rove(): void {
    for (const x of [...cells, ...rowHeads]) x.el.tabIndex = -1
    target(at.row, at.col).tabIndex = 0
  }
  /** In: a row and column, or null. Out: nothing; inks the two heads that name the box in question. */
  function heads(row: number | null, col?: number): void {
    rowHeads.forEach((r, i) => r.el.toggleAttribute('data-lit', i === row))
    colHeads.forEach((c, i) => c.el.toggleAttribute('data-lit', row !== null && i === col))
  }
  /** In: a cell's place. Out: nothing; shows its full numbers in the ink tag, below its row, or above it near the bottom. */
  function explain(row: number, col: number): void {
    const c = shown?.grid.cells[row * width + col]
    if (!shown || !c || c.hands === 0) return
    showTag(cells[row * width + col].el, [
      `${ROWS[row].label} × ${cols[col].label}`,
      ...(c.mix ? shown.actions.map((o, k) => `${mixText(c.mix!)[k].padStart(4)}  ${shortName(o).toLowerCase()}`) : ['0%, never gets here']),
      `${c.hands} hands · ${shareText(c.weight)} of hands`,
    ], row > 3)
  }
  /** In: a cell's data. Out: its full accessible name, because its picture says nothing to a screen reader. */
  const nameOf = (c: Cell): string => {
    const where = `${ROWS[c.row].label}, ${cols[c.col].label.toLowerCase()}`
    return c.mix ? `${where}: ${shareText(c.weight)} of hands; ${mixWords(shown!.actions, c.mix)}` : `${where}: 0% of hands; never gets here`
  }

  /**
   * In: whether to write at once, for a new grid, or with the page's other numbers. Out: nothing.
   * Writes each cell's most common action with its frequency, and its share of all hands. The action
   * is written twice, in full and short; `measure` decides which one there is room for.
   */
  function words(atOnce: boolean): void {
    const a = shown!
    a.grid.cells.forEach((c, i) => {
      const v = cells[i], k = c.mix ? c.mix.indexOf(Math.max(...c.mix)) : -1
      const small = c.mix ? tinyName(a.actions[k]) : ''
      const [word, tiny, num, share] = c.mix ? [`${shortName(a.actions[k])} `, `${small[0].toUpperCase()}${small.slice(1)} `, mixText(c.mix)[k], `${shareText(c.weight)} of hands`] : ['', '', '', '']
      const says = [word, num, share].join('|')
      if (says === v.says) return
      v.says = says
      /** Out: nothing. Puts the action's name in, long and short. */
      const name = (): void => { v.word.textContent = word; v.tiny.textContent = tiny }
      if (atOnce) { name(); v.num.textContent = num; v.share.textContent = share; return }
      together(name)
      swapNumber(v.num, num)
      swapNumber(v.share, share)
    })
  }
  /**
   * Out: nothing. Marks what the boxes have room for: no share line in a small one, the action's word
   * over its number in a narrow one, shorter column names, closer row heads. No box ever drops the
   * word, because a bare number does not say which action it counts. Runs again when the grid is resized.
   */
  function measure(): void {
    const { clientHeight: tall, clientWidth: wide } = cells[0].el
    if (!tall) return
    el.toggleAttribute('data-short', tall < 80 || wide < 88)
    el.toggleAttribute('data-stack', wide < 92)
    el.toggleAttribute('data-tight', wide < 128)
    el.toggleAttribute('data-low', tall < 80)
  }
  new ResizeObserver(measure).observe(el)

  el.addEventListener('keydown', (e) => {
    const step = { ArrowUp: [-1, 0], ArrowDown: [1, 0], ArrowLeft: [0, -1], ArrowRight: [0, 1] }[e.key]
    if (!step) return
    e.preventDefault()
    for (let row = at.row + step[0], col = at.col + step[1]; row >= 0 && row < 6 && col >= -1 && col < width; row += step[0], col += step[1]) {
      if (target(row, col).disabled) continue
      target(row, col).focus()
      return
    }
  })
  rove()

  return {
    el,
    paint(a, switched) {
      const before = shown
      shown = a
      hideTag()
      const { kind } = a.spot
      const largest = Math.max(...a.grid.cells.map((c) => c.weight)) || 1
      /** In: a head's share line and its new words. Out: nothing; at once in a new grid, else with the other numbers. */
      const write = (at: HTMLElement, text: string): void => { if (before) swapNumber(at, text); else at.textContent = text }
      a.grid.cells.forEach((c, i) => {
        const v = cells[i], delay = switched ? c.row * SWEEP : 0
        const is = c.hands === 0 ? 'none' : c.mix ? 'live' : 'unreached'
        v.el.dataset.kind = is
        v.el.disabled = is === 'none'
        paintBar(v.bar, kind, c.mix && byPlace(a.actions, c.mix), c.mix ? fillOf(c.weight, largest) : 0, delay)
        if (is === 'none') { v.el.removeAttribute('aria-label'); v.el.setAttribute('aria-hidden', 'true') } else { v.el.removeAttribute('aria-hidden'); v.el.setAttribute('aria-label', nameOf(c)) }
        const old = switched ? before?.grid.cells[i].mix : null
        if (old && c.mix) { const lead = old.indexOf(Math.max(...old)); markChanged(v.ring, c.mix[lead] - old[lead]) }
      })
      words(before === null)
      a.grid.cols.forEach((c, i) => { write(colHeads[i].share, shareText(c.weight)); colHeads[i].of.textContent = ' of hands'; paintBar(colHeads[i].bar, kind, c.mix && byPlace(a.actions, c.mix)) })
      a.grid.rows.forEach((r, i) => {
        write(rowHeads[i].share, `${shareText(r.weight)} of hands`)
        rowHeads[i].mix.set(kind, a.actions, r.mix)
        rowHeads[i].el.setAttribute('aria-label', `${r.label}, all of them: ${shareText(r.weight)} of hands; ${r.mix ? mixWords(a.actions, r.mix) : 'never gets here'}`)
      })
      if (target(at.row, at.col).disabled) { at = { row: at.row, col: a.grid.cells.findIndex((c) => c.row === at.row && c.hands > 0) % width }; rove() }
    },
    select(b) {
      cells.forEach((c, i) => { const on = b !== null && Math.floor(i / width) === b.row && i % width === b.col; c.el.toggleAttribute('data-open', on); c.el.setAttribute('aria-pressed', String(on)) })
      rowHeads.forEach((r, i) => { r.el.toggleAttribute('data-open', b?.row === i); r.el.setAttribute('aria-pressed', String(b?.row === i && b.col === undefined)) })
      colHeads.forEach((c, i) => c.el.toggleAttribute('data-open', b?.col === i))
    },
    pin(p) { cells.forEach((c, i) => c.el.toggleAttribute('data-pinned', p !== null && Math.floor(i / width) === p.row && i % width === p.col)) },
    preview(place) {
      el.toggleAttribute('data-preview', place !== null)
      for (const s of el.querySelectorAll<HTMLElement>('.m-seg')) s.toggleAttribute('data-on', Number(s.dataset.place) === place)
    },
    focus: () => target(at.row, at.col).focus(),
  }
}
