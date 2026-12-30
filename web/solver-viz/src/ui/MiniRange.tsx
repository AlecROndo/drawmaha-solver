/**
 * Mini-drawmaha's range explorer, over a frozen strategy, in one window: the
 * model (`useMiniRange.ts`) drawn by `fit/MiniFit.tsx`. Learn (`rung3-viz`)
 * reads the same model and draws its own page.
 *
 * Which strategy is the select in the page's bar (`mini/strategies.ts`): the
 * tabular LCFR average, or Deep CFR at iteration 500 as Π, the policy net,
 * or as the exact average. The switch changes one thing, the export the
 * ranges are read from; the line, the held cards, the filters, the pin and
 * the sort are view state and stay put, which is honest because the three
 * exports enumerate the same states at every spot and differ only in each
 * state's mix. "This spot" quotes the strategy's graded exploitability, read
 * from the loaded manifest.
 */

import type { StrategyId } from '../mini/strategies'
import { MiniFit } from './fit/MiniFit'
import type { TabId } from './hash'
import { useMiniRange } from './useMiniRange'

/**
 * `tab`: your range or range vs range; `strategy`: the export showing, which
 * the page's hash owns.
 * Returns the tool, its exports read from under this app's own base URL.
 */
export function MiniRange({ tab, strategy }: { tab: TabId; strategy: StrategyId }) {
  return <MiniFit tab={tab} model={useMiniRange(strategy, import.meta.env.BASE_URL)} />
}
