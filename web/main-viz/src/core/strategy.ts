/**
 * Loads one of the three solved strategies from the range explorer's exports, which are the site's one
 * copy of them. A strategy's grade is read from its own manifest, so none is typed on a page.
 */
import { MiniData, type Fetcher } from '../../../solver-viz/src/mini/data'
import { strategyChoice, type StrategyId } from '../../../solver-viz/src/mini/strategies'

/** Where the exports are served: `web/solver-viz/public/` under the explorer's own address. */
export const EXPORTS_BASE = '/explorer/'

export interface Strategy {
  id: StrategyId
  /** exploitability in chips per hand to three significant digits, "0.0613"; lower is better */
  grade: string
  data: MiniData
}

export interface LoadOptions {
  /** where the strategy folders are served, with a trailing slash; the site's own address when left out */
  base?: string
  fetcher?: Fetcher
}

const GZIP = [0x1f, 0x8b]

/** In: how to fetch. Out: the same, but a `.gz` file that arrives already unzipped is refused by name, because the loader unzips it itself. */
const zipped = (fetcher: Fetcher): Fetcher => async (url) => {
  const res = await fetcher(url)
  if (!res.ok || !url.endsWith('.gz')) return res
  const bytes = new Uint8Array(await res.arrayBuffer())
  if (!GZIP.every((b, i) => bytes[i] === b)) throw new Error(`${url} arrived already unzipped. The server must send .gz files without a Content-Encoding: gzip header.`)
  return new Response(bytes)
}

/** In: an exploitability. Out: it to three significant digits, "0.108". */
const gradeText = (exploitability: number): string => exploitability.toPrecision(3)

/**
 * In: a strategy id and options. Out: the strategy, ready for `analyse`. Waits for what the first
 * decision needs (three small files) and starts the later key tables behind it; every other
 * decision is fetched when first visited.
 */
export async function loadStrategy(id: StrategyId, options: LoadOptions = {}): Promise<Strategy> {
  const { base = EXPORTS_BASE, fetcher = (url: string) => fetch(url) } = options
  const data = await MiniData.open(base + strategyChoice(id).dir, zipped(fetcher))
  const { grade, points, shapes } = data.index
  if (grade === null) throw new Error(`the ${id} strategy carries no grade`)
  await data.point(points[0].id)
  // if one of these fails, the decision that needs it asks again
  for (const name of Object.keys(shapes)) data.table(name).catch(() => undefined)
  return { id, grade: gradeText(grade.exploitability), data }
}

export interface MenuEntry { id: StrategyId; name: string; plain: string; exploitability: number; grade: string }

const MENU: readonly [StrategyId, string, string][] = [
  ['tabular', 'Tabular LCFR', 'the reference answer'],
  ['deep-exact', 'Deep CFR, exact average', 'the neural run, averaged exactly'],
  ['deep-pi', 'Deep CFR, network', 'what the policy network itself plays'],
]

/**
 * In: where the data is served. Out: the three strategies with a plain line each and the measured
 * exploitability (chips per hand, lower is better), read from their manifests. For the home page's
 * grades and the solver's "Solved by" menu.
 */
export async function strategyMenu({ base = EXPORTS_BASE, fetcher }: LoadOptions = {}): Promise<MenuEntry[]> {
  return Promise.all(MENU.map(async ([id, name, plain]) => {
    const { grade } = await MiniData.manifest(base + strategyChoice(id).dir, fetcher)
    if (grade === null) throw new Error(`the ${id} strategy carries no grade`)
    return { id, name, plain, exploitability: grade.exploitability, grade: gradeText(grade.exploitability) }
  }))
}
