/**
 * The page's address: which tab, and for the Learn tab which view of the
 * range interface and which strategy. The tab is the path (`/mini-drawmaha`,
 * `/learn`, `/play`, which Vercel rewrites to this app) or the hash
 * (`#research`, `#play`, `#learn/versus/deep-pi`, the form `/rung3` uses);
 * the hash wins when it names a tab. The Research tab is the write-up
 * "Mini-drawmaha, solved". Its path was `/research` until 2026-12-23, when
 * the site's Research tab became the research map
 * (`web/research-studies/a.html`), a different page: `/research` no longer
 * reaches this app, and nothing here may write it.
 *
 * Parsed leniently, written strictly: a segment that names nothing falls
 * back to the default rather than throwing, so an old `#play` link and a
 * typo both still open the page; and a view or strategy after a tab that is
 * not Learn is dropped, since only Learn has them, so what `parseHash`
 * returns is always what `formatHash` of it parses back to. The Learn tab's
 * view and strategy are the same ids `/solver` uses in its own hash
 * (`solver-viz/src/ui/hash.ts`), so a spot found here can be opened there by
 * swapping the prefix.
 */

import { DEFAULT_STRATEGY, type StrategyId, isStrategyId } from '../../solver-viz/src/mini/strategies'
import { type TabId as LearnView, isTabId as isLearnView } from '../../solver-viz/src/ui/hash'

export type { LearnView }

const TAB_IDS = ['research', 'play', 'learn'] as const
export type TabId = (typeof TAB_IDS)[number]

export interface PageView {
  tab: TabId
  /** the Learn tab's view: your range, or range vs range */
  view: LearnView
  strategy: StrategyId
}

export const isTabId = (v: string): v is TabId => (TAB_IDS as readonly string[]).includes(v)

/**
 * The product path each tab is served at, without its slash: the first
 * segment of the address Vercel rewrites to this app for that tab. Learn and
 * Play are at their own names; the Research tab is at `mini-drawmaha`,
 * since `/research` is the research map. `tests/test_vercel_config.py` reads
 * this table and fails if a path in it has no rewrite to this app, which
 * would be an address the page writes and a reload cannot open.
 */
const PATH_OF: Record<TabId, string> = { research: 'mini-drawmaha', learn: 'learn', play: 'play' }

/**
 * The tab a path is the product path of, or undefined for any other path.
 * In: `location.pathname` (`/play`, `/mini-drawmaha/`, `/rung3/`). Out: the
 * tab whose `PATH_OF` entry is the path's first segment. `parseLocation`
 * reads the tab through it and `addressOf` asks it whether the page was
 * opened at a product path, so the two agree on what one is.
 */
function tabOfPath(pathname: string): TabId | undefined {
  const first = pathname.replace(/^\/+/, '').split('/')[0]
  return TAB_IDS.find((tab) => PATH_OF[tab] === first)
}

/**
 * The view a hash names, with or without its leading `#`: every unknown
 * segment is the default, and the view and strategy are read only after
 * `learn`, the one tab that has them.
 */
export function parseHash(hash: string): PageView {
  const [t = '', v = '', s = ''] = hash.replace(/^#/, '').split('/')
  const tab = isTabId(t) ? t : 'research'
  const learn = tab === 'learn'
  return {
    tab,
    view: learn && isLearnView(v) ? v : 'range',
    strategy: learn && isStrategyId(s) ? s : DEFAULT_STRATEGY,
  }
}

/**
 * The view a whole address names. Vercel serves this app at `/rung3` and
 * rewrites `/mini-drawmaha`, `/learn` and `/play` to the same page, so the
 * path's first segment picks the tab when the hash names none; a hash that
 * does name a tab wins, so an old `/rung3#play` link still opens Play. A hash
 * that names no tab, such as the contents rail's `#ch-03`, leaves the path's
 * tab in place. Any other path is the research tab.
 */
export function parseLocation(pathname: string, hash: string): PageView {
  const fromHash = hash.replace(/^#/, '').split('/')[0]
  if (isTabId(fromHash)) return parseHash(hash)
  return parseHash(tabOfPath(pathname) ?? '')
}

/**
 * The address to write when the page switches to `page`, given the path it
 * was opened at. Opened at one of the product paths, it moves between them
 * (`/mini-drawmaha`, `/play`, `/learn` with Learn's view and strategy in the
 * hash), so the address bar names the page a reload opens; opened anywhere
 * else, which on the site is `/rung3`, it writes only the hash, as the old
 * links do.
 */
export function addressOf(pathname: string, page: PageView): string {
  if (!tabOfPath(pathname)) return formatHash(page)
  return page.tab === 'learn' ? `/learn${formatHash(page)}` : `/${PATH_OF[page.tab]}`
}

/** The hash for a view: the tab alone, plus `/view/strategy` for the Learn tab, which has both. */
export function formatHash(page: PageView): string {
  return page.tab === 'learn' ? `#learn/${page.view}/${page.strategy}` : `#${page.tab}`
}
