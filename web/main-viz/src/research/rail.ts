/**
 * The table of contents at the side of the research page: the five areas, each with its experiments, and
 * the list of terms. Names only, each area under a double rule like a thin sheet seen from the side, and one
 * mark that slides to wherever the reader is: ink for the area being read, blue for an open experiment.
 */
import { areas, type Experiment } from '../core/research'
import { h } from './dom'

/** Names short enough for the map. An experiment not listed here is shown by its full title. */
const SHORT: Record<string, string> = {
  convergence: 'Deep CFR vs LCFR', averages: 'Exact average vs Π', 'size-sweep': 'Width and depth', distill: 'Distilling the table',
  'rules-tabular': 'Tabular rules', 'rules-deep': 'Rules in Deep CFR', 'pot-targets': 'Pot-normalised targets', rtcfr: 'RTCFR+',
  targeted: 'Targeted sampling', pcs: 'Public chance', baselines: 'Baseline keying', 'vr-mccfr': 'VR-MCCFR', 'vr-targets': 'Baselined targets',
  'vr-deep': 'VR in Deep CFR',
}

/** In: an experiment. Out: its name short enough for the map. */
export const shortName = (e: Experiment): string => SHORT[e.id] ?? e.title

/** The rail. `mark` moves the mark to an entry: 'a:<area id>', 'e:<experiment id>' or 'terms'. */
export interface Rail {
  el: HTMLElement
  mark(key: string): void
}

/**
 * In: the experiments of an area in page order. Out: the rail. Area names link to their section, experiment
 * names open the experiment, and the last entry is the terms.
 */
export function createRail(inArea: (areaId: string) => Experiment[]): Rail {
  const dot = h('i', { class: 'rail-dot', 'aria-hidden': 'true' })
  const entries = new Map<string, HTMLElement>()
  /** In: a key, a class, where it leads, and its words. Out: that entry, remembered under its key. */
  const entry = (key: string, cls: string, href: string, words: string): HTMLElement => {
    const a = h('a', { class: cls, href, 'data-key': key }, h('span', {}, words))
    entries.set(key, a)
    return a
  }
  const list = h('nav', { class: 'rail-list', 'aria-label': 'On this page' }, dot,
    ...areas.map((a) => h('div', { class: 'rail-group' },
      entry(`a:${a.id}`, 'rail-area', `#area-${a.id}`, a.name),
      ...inArea(a.id).map((e) => entry(`e:${e.id}`, 'rail-item', `#e=${e.id}`, e.title)))),
    h('div', { class: 'rail-group' }, entry('terms', 'rail-area', '#terms-title', 'Words used')))
  let at = ''
  return {
    el: list,
    mark(key) {
      const to = entries.get(key)
      if (!to || key === at) return
      const was = entries.get(at)
      was?.removeAttribute('aria-current')
      was?.parentElement!.removeAttribute('data-here')
      to.setAttribute('aria-current', 'true')
      // the area's rule is lit while anything in it is being read
      to.parentElement!.dataset.here = ''
      const words = to.firstElementChild as HTMLElement
      dot.style.transform = `translateY(${words.offsetTop + words.offsetHeight / 2}px)`
      dot.dataset.on = key.startsWith('e:') ? 'open' : 'read'
      at = key
    },
  }
}
