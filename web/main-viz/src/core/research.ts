/**
 * The research page's content: 5 areas and 14 experiments, read from
 * web/research-studies/content-map.js when the app starts or builds. Nothing here is retyped.
 * These exploitabilities come from different runs than the solver's strategies; never pair the two.
 */
import map from 'virtual:content-map'

export interface Axis {
  label: string
  scale: 'log' | 'linear' | 'band'
  /** null when neither direction is better, as for a count of hands */
  better: 'lower' | 'higher' | null
}
export interface Series {
  name: string
  /** [x, y]; x is a category name on a band axis */
  points: [number | string, number][]
  /** the original's color slot; series sharing one belong together */
  tone: number
  /** [x, low, high] where a spread was measured; often empty */
  band: [number, number, number][]
}
export interface Figure {
  title: string
  kind: 'line' | 'bars'
  x: Axis
  y: Axis
  series: Series[]
  /** the result files it was computed from, as paths in the repo */
  sources: string[]
  note: string
}
export interface Citation {
  authors: string; year: number; title: string; venue: string
  /** arXiv id or '' */
  arxiv: string
  /** link or ''; build one from `arxiv` when empty */
  url: string
  cited_in: string
}
export interface Experiment {
  id: string
  title: string
  method: string
  what: string
  result: string
  status: 'SETTLED' | 'WIN' | 'NEGATIVE' | 'NULL'
  /** YYYY-MM-DD */
  date: string
  figures: Figure[]
  cites: Citation[]
  headline: string
  stats: { value: string; label: string }[]
  why: string[]
  seeds: number
  /** its area's id */
  angle: string
  /** experiments it grew out of */
  from: string[]
}
export interface Area { id: string; name: string; question: string; blurb: string }
export interface ResearchMap {
  root: { value: string; unit: string; note: string }
  angles: Area[]
  tests: Experiment[]
}

/** The 5 research areas in the site's order. */
export const areas: readonly Area[] = map.angles
/** All 14 experiments in the site's order. */
export const experiments: readonly Experiment[] = map.tests

/** In: an area's id. Out: its experiments, in order. For an area's section or list. */
export const experimentsIn = (areaId: string): Experiment[] => map.tests.filter((e) => e.angle === areaId)

/**
 * In: a chart axis. Out: its label with the better direction said, added only if the label does
 * not already say it. Every chart must tell the reader which way is good.
 */
export function axisLabel(axis: Axis): string {
  if (!axis.better || axis.label.includes(`${axis.better} is better`)) return axis.label
  return `${axis.label} (${axis.better} is better ${axis.better === 'lower' ? '↓' : '↑'})`
}

/** In: a citation. Out: where it links: its own address, else its arXiv page, else null. */
export const citationUrl = (c: Citation): string | null => c.url || (c.arxiv ? `https://arxiv.org/abs/${c.arxiv}` : null)

/**
 * In: a hash. Out: the same place as the research page writes it: the older map's `#regret` is `#a=regret` and its
 * `#pot-targets` is `#e=pot-targets`. Any other hash comes back unchanged.
 */
export function researchHash(hash: string): string {
  const id = hash.slice(1)
  if (areas.some((a) => a.id === id)) return `#a=${id}`
  return experiments.some((e) => e.id === id) ? `#e=${id}` : hash
}
