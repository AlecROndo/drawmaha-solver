import type { Engine, HistoryPoint } from '../sim/engine'
import { exploitability } from '../sim/game'
import { averageStrategy, strategy } from '../sim/ledger'

/**
 * The run as the charts read it: the stored samples, then the round the page
 * is at. The history keeps one round in ten past a thousand, so without the
 * last point a chart would end a few rounds before the number printed above it.
 */
export function samples(engine: Engine): HistoryPoint[] {
  const { history, iteration, ledgers } = engine
  if (iteration === 0 || history.at(-1)?.t === iteration) return history
  const avg = averageStrategy(ledgers[0])
  return [...history, { t: iteration, avg, cur: strategy(ledgers[0]), exploit: exploitability(avg) }]
}
