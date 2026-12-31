/**
 * The research page: a table of contents at the side, the 14 experiments as charts grouped by area, and a
 * sheet that opens one experiment beside them (over them on a narrow screen). All words and numbers come
 * from core/research.ts; this file only places them. The address says what is open: #e=<experiment id> or
 * #a=<area id>.
 */
import { areas, citationUrl, experiments, experimentsIn, researchHash, type Area, type Experiment, type Figure } from './core/research'
import { crossfade, pageLinks } from './motion/micro'
import { createChart, followPointer, sharesHands, stepMark, titleOf, valueText, type Chart } from './research/chart'
import { gather, spots, type Spot } from './research/dots'
import { h, s } from './research/dom'
import { createHead } from './research/head'
import { createRail, shortName } from './research/rail'
import { terms } from './research/terms'
import { leaveFor, writeUpAddress } from './old-links'

pageLinks()
await leaveFor(writeUpAddress(location.hash))

/** In: an element id. Out: that element. The page's markup is ours, so a missing one is a bug and throws. */
const $ = <T extends HTMLElement = HTMLElement>(id: string): T => {
  const el = document.getElementById(id)
  if (!el) throw new Error(`no #${id} on the page`)
  return el as T
}

const STATUS: Record<Experiment['status'], { word: string; mark: string }> = {
  SETTLED: { word: 'Settled', mark: 'M1.5 1.5h7v7h-7z' },
  WIN: { word: 'Win', mark: 'M5 1L9.5 9H.5z' },
  NULL: { word: 'Null', mark: 'M5 1.6a3.4 3.4 0 1 0 0 6.8a3.4 3.4 0 1 0 0-6.8z' },
  NEGATIVE: { word: 'Negative', mark: 'M5 9L.5 1h9z' },
}
/** The wall's order: areas as the data has them, newest experiment first inside each. Previous and next follow it. */
const inWall = (areaId: string): Experiment[] => experimentsIn(areaId).sort((a, b) => b.date.localeCompare(a.date))
const wallOrder: Experiment[] = areas.flatMap((a) => inWall(a.id))

/** In: a status. Out: its mark and word together, because colour alone must never carry it. */
const statusOf = (status: Experiment['status']): HTMLElement =>
  h('span', { class: 'status', 'data-status': status }, s('svg', { width: 10, height: 10, viewBox: '0 0 10 10', 'aria-hidden': 'true' }, s('path', { d: STATUS[status].mark })), STATUS[status].word)

/** In: a status. Out: its mark alone, named for screen readers and on hover: for the map. */
const statusMark = (status: Experiment['status']): HTMLElement => {
  const mark = statusOf(status)
  mark.lastChild!.remove()
  mark.title = STATUS[status].word
  mark.setAttribute('role', 'img')
  mark.setAttribute('aria-label', STATUS[status].word)
  return mark
}

/** Plays a chart's entrance as it first comes on screen, so that it is drawn by the time it is fully in view. */
const entrances = new IntersectionObserver((entries) => {
  for (const e of entries) if (e.isIntersecting) { waiting.get(e.target)?.enter(); entrances.unobserve(e.target) }
}, { threshold: 0.02 })
const waiting = new WeakMap<Element, Chart>()

/** In: a chart just placed on the page. Out: nothing; its lines will draw once when it comes into view. */
function enterOnSight(chart: Chart): void {
  waiting.set(chart.el, chart)
  entrances.observe(chart.el)
}

// ---- the wall ------------------------------------------------------------------------------------

const tiles = new Map<string, { el: HTMLAnchorElement; chart: Chart; words: string }>()
const synced: Chart[] = []
let handsMark: number | null = null

/**
 * In: a number of hands per seat, or null. Out: nothing.
 * Moves the crosshair on every tile whose chart runs over hands per seat, so eight experiments read out at one budget.
 */
function markHands(x: number | null): void {
  handsMark = x
  for (const chart of synced) chart.setMark(x)
}

/** In: an experiment. Out: its tile, a link to its sheet: status, date, title, headline, first chart: what was found, then the evidence. */
function tile(e: Experiment): HTMLAnchorElement {
  const chart = createChart(e.figures[0], true)
  const el = h('a', { class: 'tile m-press', href: `#e=${e.id}`, 'data-id': e.id, 'aria-label': `${e.title}. ${STATUS[e.status].word}, ${e.date}. ${e.headline}` },
    h('p', { class: 'tile-meta' }, statusOf(e.status), h('time', { datetime: e.date }, e.date)),
    h('h3', {}, e.title), h('p', { class: 'tile-line' }, e.headline), chart.el)
  el.style.viewTransitionName = `tile-${e.id}`
  const area = areas.find((a) => a.id === e.angle)!
  tiles.set(e.id, { el, chart, words: [e.title, e.headline, e.method, e.what, e.result, area.name, ...e.why].join(' ').toLowerCase() })
  if (sharesHands(e.figures[0])) {
    synced.push(chart)
    followPointer(chart, el, markHands)
    el.addEventListener('focus', () => { if (el.matches(':focus-visible')) markHands(handsMark ?? chart.marks.at(-1)!) })
    el.addEventListener('blur', () => markHands(null))
    el.addEventListener('keydown', (ev) => {
      if (ev.key !== 'ArrowLeft' && ev.key !== 'ArrowRight') return
      ev.preventDefault()
      markHands(stepMark(chart, handsMark, ev.key === 'ArrowLeft' ? -1 : 1))
      $('say').textContent = chart.say()
    })
  }
  return el
}

const rail = createRail(inWall)
const head = createHead(inWall, statusMark, shortName)
const wide = matchMedia('(min-width: 1100px)')
const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches

/** In: an area's id. Out: its section on the wall. */
const sectionOf = (areaId: string): HTMLElement => $(`area-${areaId}`).closest<HTMLElement>('.area')!

/** Moves the rail's dot to where the reader is: the open experiment or area, else the area at the top of the screen. */
function spy(): void {
  const [, kind, id] = /^#([ea])=(.+)$/.exec(shown) ?? []
  if (kind) { head.mark(`${kind}:${id}`); return rail.mark(`${kind}:${id}`) }
  let key = `a:${areas[0].id}`
  for (const a of areas) if (sectionOf(a.id).getBoundingClientRect().top < 220) key = `a:${a.id}`
  if ($('terms-title').getBoundingClientRect().top < innerHeight * 0.6) key = 'terms'
  rail.mark(key)
  head.mark(key)
}

/**
 * In: an element. Out: nothing. Brings its top to its scroll margin, clear of whatever sticks above it, in 480 ms, by our own steps, not the
 * browser's smooth scroll (which a capture taken mid-scroll shows with the fixed header and sheet out of place).
 */
function glide(to: Element): void {
  const clear = parseFloat(getComputedStyle(to).scrollMarginTop) || 72
  const goal = Math.max(0, Math.min(document.documentElement.scrollHeight - innerHeight, scrollY + to.getBoundingClientRect().top - clear))
  const from = scrollY, began = performance.now()
  if (reduced() || Math.abs(goal - from) < 2) { scrollTo({ top: goal, behavior: 'instant' }); return }
  const run = ++gliding
  const step = (now: number) => {
    if (run !== gliding) return
    const t = Math.min(1, (now - began) / 480), e = 1 - (1 - t) ** 3
    scrollTo({ top: from + (goal - from) * e, behavior: 'instant' })
    if (t < 1) requestAnimationFrame(step)
  }
  requestAnimationFrame(step)
}
let gliding = 0
addEventListener('wheel', () => { gliding++ }, { passive: true })
addEventListener('touchstart', () => { gliding++ }, { passive: true })

/** Puts the contents where the screen has room for them: at the side, or in the fold above the wall. */
function placeRail(): void {
  $(wide.matches ? 'rail' : 'contents').append(rail.el)
}

/** Fills the head line, the wall's five areas and the list of terms from the data. */
function buildWall(): void {
  const number = ['No', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine', 'Ten', 'Eleven', 'Twelve', 'Thirteen', 'Fourteen', 'Fifteen'][experiments.length] ?? String(experiments.length)
  $('lede').textContent = `${number} experiments on solving mini-drawmaha, each with its finding above its chart. A win beat what it was compared with, a null made no difference beyond noise, a negative was worse, and settled is a measurement with no winner to name.`
  $('wall').append(...areas.map((a) => h('section', { class: 'area', 'aria-labelledby': `area-${a.id}` },
    h('div', { class: 'area-head' }, h('h2', { id: `area-${a.id}` }, a.name), h('a', { class: 'm-link to-contents', href: '#contents' }, 'Contents'), h('a', { class: 'm-link', href: `#a=${a.id}`, 'aria-label': `About ${a.name}` }, 'About')),
    h('p', { class: 'area-ask' }, a.question),
    h('div', { class: 'tiles' }, ...inWall(a.id).map(tile)))))
  for (const { chart } of tiles.values()) enterOnSight(chart)
  $('terms').append(...terms.map((t) => h('div', {}, h('dt', {}, t.word), h('dd', {}, t.means))))
  placeRail()
  $('map').append(head.el)
}

// ---- filters -------------------------------------------------------------------------------------

const on = new Set<Experiment['status']>()

/** Dims the tiles that miss the chosen statuses or words and takes them out of the tab order. Nothing moves. */
function filter(): void {
  const words = $<HTMLInputElement>('words').value.toLowerCase().split(/\s+/).filter(Boolean)
  let kept = 0
  for (const e of experiments) {
    const t = tiles.get(e.id)!
    const keep = (!on.size || on.has(e.status)) && words.every((w) => t.words.includes(w))
    t.el.toggleAttribute('data-out', !keep)
    t.el.tabIndex = keep ? 0 : -1
    if (keep) kept++
  }
  $('count').textContent = on.size || words.length ? `${kept} of ${experiments.length}` : ''
}

/** Builds one chip per status with its count from the data, and wires both filters. */
function buildFilters(): void {
  for (const status of Object.keys(STATUS) as Experiment['status'][]) {
    const n = experiments.filter((e) => e.status === status).length
    if (!n) continue
    const chip = h('button', { class: 'chip m-press', type: 'button', 'aria-pressed': 'false', 'data-status': status }, statusOf(status), h('span', { class: 'chip-n' }, String(n)))
    chip.addEventListener('click', () => {
      if (!on.delete(status)) on.add(status)
      chip.setAttribute('aria-pressed', String(on.has(status)))
      filter()
    })
    $('chips').append(chip)
  }
  $('words').addEventListener('input', filter)
  $('words').addEventListener('keydown', (e) => { if (e.key === 'Escape') { $<HTMLInputElement>('words').value = ''; filter() } })
}

// ---- the sheet -----------------------------------------------------------------------------------

/** In: text from the data. Out: it with the one character no font here has, a small raised-down o, written as a real subscript. */
const plain = (text: string): (string | Node)[] => text.split('ₒ').flatMap((part, k) => k ? [h('sub', {}, 'o'), part] : [part])

/**
 * In: one long paragraph. Out: the same words as shorter ones, cut only where a sentence ends.
 * A new paragraph starts once the last holds about 40 words; the space between sentences is kept, so the text is unchanged.
 */
function short(text: string): string[] {
  const out = ['']
  for (const sentence of text.split(/(?<=[.?!]\s)(?<!\b(?:al|Eq|vs|Fig|cf)\.\s)(?=[^a-z\d])/)) {
    if (out.at(-1)!.length > 240) out.push(sentence)
    else out[out.length - 1] += sentence
  }
  return out
}

/** In: paragraphs from the data. Out: them in the reading measure, in short pieces. */
const prose = (...paragraphs: string[]): HTMLElement => h('div', { class: 'prose' }, ...paragraphs.flatMap(short).map((p) => h('p', {}, ...plain(p))))

/** In: a heading and paragraphs. Out: a row that opens to show them, so the first read is result and chart. */
const fold = (title: string, ...paragraphs: string[]): HTMLElement => h('details', { class: 'fold' }, h('summary', { class: 'm-press' }, title), prose(...paragraphs))

/** In: a figure. Out: its points as a table, one row per x and one column per series, for reading exact values. */
function numbers(f: Figure): HTMLElement {
  const xs = [...new Set(f.series.flatMap((q) => q.points.map((p) => p[0])))]
  if (f.kind === 'line') xs.sort((a, b) => Number(a) - Number(b))
  return h('div', { class: 'table' }, h('table', {},
    h('thead', {}, h('tr', {}, h('th', { scope: 'col' }, f.x.label), ...f.series.map((q) => h('th', { scope: 'col' }, q.name)))),
    h('tbody', {}, ...xs.map((x) => h('tr', {}, h('th', { scope: 'row' }, typeof x === 'number' ? (Number.isInteger(x) ? x.toLocaleString('en-US') : valueText(x)) : x),
      ...f.series.map((q) => { const p = q.points.find((o) => o[0] === x); return h('td', {}, p ? valueText(p[1]) : '–') }))))))
}

/** The chart at the top of the sheet's present contents, or null for an area. Its entrance is the dots' (see `fill`). */
let leadChart: Chart | null = null

/** In: a figure. Out: it at full width with its title, note, and a disclosure holding its numbers and result files. */
function figure(f: Figure, lead = false): HTMLElement {
  const chart = createChart(f, false)
  if (chart.marks.length) {
    let mark: number | null = null
    const set = (x: number | null) => { mark = x; chart.setMark(x) }
    chart.el.tabIndex = 0
    chart.el.setAttribute('role', 'group')
    chart.el.setAttribute('aria-label', `${f.title}. ${titleOf(f.y)} by ${f.x.label}. Left and right arrows read the values.`)
    followPointer(chart, chart.el, set)
    chart.el.addEventListener('blur', () => set(null))
    chart.el.addEventListener('keydown', (ev) => {
      if (ev.key !== 'ArrowLeft' && ev.key !== 'ArrowRight') return
      ev.preventDefault()
      ev.stopPropagation()
      set(stepMark(chart, mark, ev.key === 'ArrowLeft' ? -1 : 1))
      $('say').textContent = chart.say()
    })
  }
  if (lead) leadChart = chart
  else enterOnSight(chart)
  return h('figure', { class: lead && 'lead-figure' }, h('h3', {}, f.title), chart.el, h('figcaption', {}, ...plain(f.note)),
    h('details', { class: 'numbers' }, h('summary', { class: 'm-press' }, 'Numbers and sources'), numbers(f),
      h('p', { class: 'files-title' }, 'Computed from'), h('ul', { class: 'files' }, ...f.sources.map((path) => h('li', {}, path)))))
}

/** In: experiment ids. Out: links to their sheets, or null when there are none. */
function links(label: string, ids: string[]): HTMLElement | null {
  const found = ids.flatMap((id) => experiments.filter((e) => e.id === id))
  return found.length ? h('p', { class: 'line' }, h('span', {}, label), ...found.map((e) => h('a', { class: 'textlink', href: `#e=${e.id}` }, e.title))) : null
}

/** In: an experiment. Out: everything the sheet shows for it, top to bottom. */
function experimentView(e: Experiment): Node[] {
  const area = areas.find((a) => a.id === e.angle)!
  const text = [e.title, e.method, e.what, e.result, e.headline, ...e.why].join(' ')
  const used = terms.filter((t) => t.find.test(text))
  const cell = (name: string, value: Node | string) => h('div', {}, h('dt', {}, name), h('dd', {}, value))
  const parts: (Node | false)[] = [
    h('dl', { class: 'strip' }, cell('Area', h('a', { class: 'textlink', href: `#a=${area.id}` }, area.name)), cell('Status', statusOf(e.status)), cell('Date', e.date), cell('Seeds', String(e.seeds))),
    h('h1', { id: 'sheet-title', tabindex: -1 }, e.title),
    h('p', { class: 'headline' }, e.headline),
    figure(e.figures[0], true),
    h('dl', { class: 'stats' }, ...e.stats.map((x) => h('div', {}, h('dd', {}, x.value), h('dt', {}, x.label)))),
    h('section', { class: 'open' }, h('h2', {}, 'Result'), prose(e.result)),
    h('section', { class: 'open' }, h('h2', {}, 'Method'), prose(e.method)),
    h('div', { class: 'folds' }, fold('What was tested', e.what), fold('Why it matters', ...e.why)),
    e.figures.length > 1 && h('section', { class: 'charts' }, h('h2', {}, e.figures.length > 2 ? 'More charts' : 'Second chart'), ...e.figures.slice(1).map((f) => figure(f))),
    h('section', { class: 'refs' }, h('h2', {}, 'References'),
      h('ol', {}, ...e.cites.map((c) => {
        const url = citationUrl(c)
        return h('li', {}, `${c.authors} (${c.year}). `, url ? h('a', { class: 'textlink', href: url, target: '_blank', rel: 'noreferrer' }, c.title) : c.title, `. ${c.venue}.`, h('small', {}, `Used in ${c.cited_in}`))
      })),
      links('Grew out of', e.from), links('Led to', experiments.filter((o) => o.from.includes(e.id)).map((o) => o.id))),
    h('section', { class: 'terms in-sheet' }, h('h2', {}, 'Words used here'), h('dl', {}, ...used.map((t) => h('div', {}, h('dt', {}, t.word), h('dd', {}, t.means))))),
  ]
  return parts.filter((p) => p !== false)
}

/** In: an area. Out: the sheet's view of it: its question, its summary, and its experiments as links. */
const areaView = (a: Area): Node[] => [
  h('dl', { class: 'strip' }, h('div', {}, h('dt', {}, 'Area'), h('dd', {}, `${areas.indexOf(a) + 1} of ${areas.length}`)), h('div', {}, h('dt', {}, 'Experiments'), h('dd', {}, String(experimentsIn(a.id).length)))),
  h('h1', { id: 'sheet-title', tabindex: -1 }, a.name),
  h('p', { class: 'headline' }, a.question),
  prose(a.blurb),
  h('ul', { class: 'area-list' }, ...inWall(a.id).map((e) => h('li', {}, h('a', { class: 'm-press', href: `#e=${e.id}` }, h('span', { class: 'tile-meta' }, statusOf(e.status), h('time', { datetime: e.date }, e.date)), h('b', {}, e.title), h('span', {}, e.headline))))),
]

const sheet = $('sheet'), body = $('sheet-body'), scroller = $('sheet-scroll')
let shown = ''          // the hash the sheet shows, '' when closed
let opener: HTMLElement | null = null
let pushed = false      // whether closing can go back in history, or must rewrite the address

/** In: the address. Out: the area or experiment it names, or null; an unknown id opens nothing. */
function named(): { e?: Experiment; a?: Area } | null {
  const [, kind, id] = /^#([ea])=(.+)$/.exec(location.hash) ?? []
  const e = kind === 'e' ? wallOrder.find((x) => x.id === id) : undefined
  const a = kind === 'a' ? areas.find((x) => x.id === id) : undefined
  return e || a ? { e, a } : null
}

/** In: a bar button, its word, and the experiment it leads to. Out: nothing; with no neighbour it is disabled. */
function neighbour(button: HTMLButtonElement, word: string, to: Experiment | undefined): void {
  button.disabled = !to
  button.replaceChildren(h('span', {}, word), ...(to ? [h('small', {}, shortName(to))] : []))
  button.dataset.to = to?.id ?? ''
}

/**
 * Sets every open-or-closed state from two facts: whether something is shown, and whether the screen is wide.
 * Wide: the sheet stands beside the wall, which stays usable. Narrow: it covers the page, which goes inert.
 */
function dress(): void {
  const open = !!shown, side = open && wide.matches
  document.documentElement.classList.toggle('is-side', side)
  document.documentElement.classList.toggle('is-open', open && !side)
  $('page').inert = open && !side
  sheet.inert = !open
  sheet.setAttribute('aria-modal', String(!side))
  sheet.toggleAttribute('data-open', open)
  $('scrim').toggleAttribute('data-open', open && !side)
  const id = /^#e=(.+)$/.exec(shown)?.[1]
  for (const [key, t] of tiles) t.el.toggleAttribute('aria-current', key === id)
  spy()
}

/**
 * In: the tile the reader chose (or none) and a change that makes the wall wider or narrower.
 * Out: nothing. Runs the change with every tile gliding to its new place (a view transition), redraws the
 * tiles' charts at their new width in the same frame, and keeps the chosen tile where it was on screen; one that was cut off moves only as far as it must.
 */
function relayout(anchor: HTMLElement | null | undefined, change: () => void): void {
  const run = () => {
    const before = anchor?.getBoundingClientRect().top ?? 0
    change()
    if (!wide.matches) return
    for (const t of tiles.values()) t.chart.redraw()
    if (!anchor) return
    scrollBy({ top: anchor.getBoundingClientRect().top - before, behavior: 'instant' })
    anchor.scrollIntoView({ block: 'nearest', behavior: 'instant' })
  }
  if (wide.matches && !reduced() && 'startViewTransition' in document) {
    // a transition cut short by the next choice rejects these; the change itself has still been made
    const moving = document.startViewTransition(run)
    moving.ready.catch(() => {})
    moving.finished.catch(() => {})
  } else run()
}

/**
 * In: where the lead chart's dots leave from, and whether the sheet is only now opening.
 * Out: nothing. Puts the address's experiment or area in the sheet and plays its lead chart's entrance:
 * the dots travel to the recorded values, except in a sheet still sliding in, where the chart draws on sight.
 */
function fill(from: Spot[], first: boolean): void {
  const now = named()
  if (!now || shown !== location.hash) return
  leadChart = null
  body.replaceChildren(...(now.e ? experimentView(now.e) : areaView(now.a!)))
  scroller.scrollTop = 0
  $('sheet-title').focus({ preventScroll: true })
  const chart = leadChart as Chart | null
  if (!chart) return
  if (first && !wide.matches) { enterOnSight(chart); return }
  chart.enter(from.length ? 560 : 120, false)
  gather(chart.el, from)
}

/** Makes the page match the address: opens the sheet, changes what it shows, or closes it. */
function sync(): void {
  const hash = researchHash(location.hash)
  if (hash !== location.hash) history.replaceState(history.state, '', hash)
  const to = named()
  if (!to) return shut()
  if (shown === location.hash) return
  const first = !shown
  const from = first ? spots(wide.matches && to.e ? tiles.get(to.e.id)!.el : null) : spots(body.querySelector('.lead-figure'))
  shown = location.hash
  const at = to.e ? wallOrder.indexOf(to.e) : -1
  neighbour($<HTMLButtonElement>('prev'), '← Previous', to.e && wallOrder[at - 1])
  neighbour($<HTMLButtonElement>('next'), 'Next →', to.e ? wallOrder[at + 1] : inWall(to.a!.id)[0])
  document.title = `${to.e?.title ?? to.a!.name} · Research · drawmaha`
  const tileEl = to.e && tiles.get(to.e.id)!.el
  if (!first) {
    dress()
    if (wide.matches && tileEl && (tileEl.getBoundingClientRect().top < 110 || tileEl.getBoundingClientRect().bottom > innerHeight)) glide(tileEl)
    void crossfade(body, () => fill(from, false))
    return
  }
  opener = document.activeElement instanceof HTMLElement && document.activeElement !== document.body ? document.activeElement : null
  markHands(null)
  if (innerWidth <= 720) sheet.dataset.from = 'bottom'
  else delete sheet.dataset.from
  void sheet.offsetWidth // settle the closed position first, so a covering sheet enters from its own side
  relayout(tileEl, () => { dress(); fill(from, true) })
}

/** Closes the sheet if it is open and puts focus back on the tile of the experiment last shown. */
function shut(): void {
  if (!shown) return
  const last = /^#e=(.+)$/.exec(shown)?.[1]
  shown = ''
  pushed = false
  document.title = 'Research · drawmaha'
  const back = (last && tiles.get(last)?.el) || opener
  relayout(last ? tiles.get(last)?.el : null, dress)
  history.scrollRestoration = 'auto'
  back?.focus({ preventScroll: true })
}

/** The Close button, Esc and the scrim: Back when the sheet was opened from this page, else a rewritten address. */
function close(): void {
  if (pushed) { history.back(); return }
  history.replaceState(null, '', location.pathname + location.search)
  sync()
}

/** In: an experiment id. Out: nothing. Shows it in the open sheet without a new history entry, so Back still closes. */
function show(id: string | undefined): void {
  if (!id) return
  history.replaceState(null, '', `#e=${id}`)
  sync()
}

buildWall()
buildFilters()

// Links inside the sheet swap its contents in place; the first link opens it and adds the one history entry.
document.addEventListener('click', (e) => {
  const a = (e.target as Element).closest<HTMLAnchorElement>('a[href^="#"]')
  if (!a || e.metaKey || e.ctrlKey || e.shiftKey) return
  e.preventDefault()
  const contents = $<HTMLDetailsElement>('contents')
  if (a.hash === '#contents') { contents.open = true; glide(contents); contents.querySelector('summary')!.focus({ preventScroll: true }); return }
  if (/^#(area-|terms-)/.test(a.hash)) {
    contents.open = false
    const to = a.hash === '#terms-title' ? $('terms-title') : sectionOf(a.hash.slice(6))
    glide(to)
    return
  }
  // a second click on the chosen experiment closes it, where the wall is still in reach beside the sheet
  if (shown === a.hash && wide.matches && !a.closest('#sheet')) { close(); return }
  if (shown) history.replaceState(null, '', a.hash)
  else {
    // closing is a step back, and the browser would put the page where it was in a layout that has since changed
    history.scrollRestoration = 'manual'
    history.pushState(null, '', a.hash)
    pushed = true
  }
  sync()
})
addEventListener('popstate', sync)
addEventListener('hashchange', sync)
$('prev').addEventListener('click', () => show($('prev').dataset.to))
$('next').addEventListener('click', () => show($('next').dataset.to))
$('close').addEventListener('click', close)
$('scrim').addEventListener('click', close)
document.addEventListener('keydown', (e) => {
  if (!shown || e.metaKey || e.ctrlKey || e.altKey) return
  if (e.key === 'Escape') { e.preventDefault(); close() }
  if (!sheet.contains(document.activeElement)) return
  if (e.key === 'ArrowLeft') show($('prev').dataset.to)
  if (e.key === 'ArrowRight') show($('next').dataset.to)
})
sync()
spy()
let spying = 0
addEventListener('scroll', () => { spying ||= requestAnimationFrame(() => { spying = 0; spy() }) }, { passive: true })
wide.addEventListener('change', () => { placeRail(); dress() })
