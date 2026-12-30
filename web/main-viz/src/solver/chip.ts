/** "Solved by": the one place a different strategy can be chosen, kept small because a beginner never needs it. */
import { STRATEGIES, strategyMenu, type MenuEntry, type StrategyId } from '../core'
import { h } from './dom'

export interface ChipView { render(id: StrategyId): void }

/**
 * In: the element to fill and what to do when a strategy is chosen. Out: the view. Names and grades
 * are read from each strategy's own file through `strategyMenu`, so none is typed here.
 */
export function createChip(root: HTMLElement, onPick: (id: StrategyId) => void): ChipView {
  const name = h('b', { text: '\u00a0' })
  const button = h('button', { type: 'button', class: 'chip m-press', 'aria-haspopup': 'menu', 'aria-expanded': 'false' }, h('span', { text: 'Solved by' }), name, h('span', { 'aria-hidden': 'true', text: '▾' }))
  const list = h('div', { role: 'group' })
  const menu = h('div', { class: 'pop by-menu m-pop', role: 'menu', 'aria-label': 'Which solved strategy to show' }, list, h('p', { text: 'Exploitability: what a perfect opponent wins per hand. Lower is better ↓.' }))
  root.append(button, menu)
  let entries: MenuEntry[] = []
  let current: StrategyId = 'tabular'
  let loading: Promise<void> | null = null

  /** Out: the menu's rows as they stand, for the arrow keys. They are redrawn when a strategy is chosen, so they are never kept. */
  const rows = (): HTMLElement[] => [...list.querySelectorAll<HTMLElement>('[role=menuitemradio]')]
  /** Out: nothing. Writes the chosen strategy's name on the chip and rebuilds the three rows with the choice ticked. */
  const draw = (): void => {
    name.textContent = entries.find((e) => e.id === current)?.name ?? STRATEGIES.find((s) => s.id === current)!.label
    list.replaceChildren(...entries.map((e) => h('button', { type: 'button', class: 'pop-row by-row', role: 'menuitemradio', tabindex: -1, 'aria-checked': String(e.id === current), onclick: () => { close(true); if (e.id !== current) onPick(e.id) } },
      h('span', { class: 'tick', 'aria-hidden': 'true', text: e.id === current ? '✓' : '' }), h('span', {}, h('b', { text: e.name }), h('small', { text: e.plain })), h('span', { class: 'grade' }, h('b', { text: e.exploitability.toFixed(3) }), h('small', { text: 'chips/hand' })))))
  }
  /** Out: a promise for the three rows; asked for once, and again only if that failed. */
  const load = (): Promise<void> => (loading ??= strategyMenu().then((m) => { entries = m; draw() }).catch(() => { loading = null; list.replaceChildren(h('p', { text: "Couldn't load the list. Close this and try again." })) }))
  /** In: whether to put the keyboard back on the chip. Out: true if the menu was open. */
  const close = (refocus = false): boolean => {
    if (menu.dataset.open === undefined) return false
    delete menu.dataset.open
    button.setAttribute('aria-expanded', 'false')
    if (refocus) button.focus({ preventScroll: true })
    return true
  }
  /** Out: a promise for the menu being up with the chosen row focused. It opens at once and fills in when the names arrive. */
  const open = async (): Promise<void> => {
    menu.dataset.open = ''
    button.setAttribute('aria-expanded', 'true')
    await load()
    if (menu.dataset.open !== undefined) (rows().find((r) => r.getAttribute('aria-checked') === 'true') ?? rows()[0])?.focus({ preventScroll: true })
  }
  button.addEventListener('click', () => { if (!close(true)) void open() })
  root.addEventListener('keydown', (e) => {
    if (menu.dataset.open === undefined) return
    const all = rows()
    const i = all.indexOf(document.activeElement as HTMLElement)
    if (e.key === 'Escape') close(true)
    else if (e.key === 'ArrowDown') all[(i + 1) % all.length]?.focus()
    else if (e.key === 'ArrowUp') all[(i - 1 + all.length) % all.length]?.focus()
    else return
    e.preventDefault()
    e.stopPropagation()
  })
  root.addEventListener('focusout', (e) => { if (e.relatedTarget && !root.contains(e.relatedTarget as Node)) close() })
  document.addEventListener('pointerdown', (e) => { if (!root.contains(e.target as Node)) close() })
  void load()
  return { render(id) { if (id === current && name.textContent !== '\u00a0') return; current = id; draw() } }
}
