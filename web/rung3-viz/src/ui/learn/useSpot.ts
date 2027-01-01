/**
 * One spot, read for Learn. `useMiniRange` (the range explorer's model) holds
 * the hand and every number; this adds what Learn draws differently: a draw
 * read as an action like any other, and the last whole answer kept on screen
 * while the next is worked out, so nothing blinks between two spots.
 */

import { useMemo, useRef } from 'react'

import { gridView } from '../../../../solver-viz/src/engine/aggregate'
import type { StrategyId } from '../../../../solver-viz/src/mini/strategies'
import { type MiniModel, useMiniRange } from '../../../../solver-viz/src/ui/useMiniRange'
import { actionsAt, asDrawTable } from '../../spot'

/** In: the model. Out: the answer at its spot, or null while there is none (loading, a card owed, the hand over). */
function read({ current, table: raw, mask, line, theirsView: theirs, equityOf }: MiniModel) {
  if (!current || !raw) return null
  const table = current.mine.point.draw ? asDrawTable(raw, current.mine.mix) : raw
  return { model: { current, mask, line }, table, view: gridView(table, mask), whole: gridView(table, null), actions: actionsAt(line), board: current.spot.board, isDraw: current.mine.point.draw, theirs: theirs!, equityOf }
}
export type Spot = NonNullable<ReturnType<typeof read>>

/** In: the strategy showing and where the exports are served. Out: the live model, the answer to draw, and whether that answer is an earlier spot's. */
export function useSpot(strategy: StrategyId, base: string): { model: MiniModel; spot: Spot | null; stale: boolean } {
  const model = useMiniRange(strategy, base)
  const { current, table, mask, line } = model
  // eslint-disable-next-line react-hooks/exhaustive-deps -- the rest `read` uses follows from these four
  const live = useMemo(() => read(model), [current, table, mask, line])
  const last = useRef<Spot | null>(null)
  if (live) last.current = live
  // After a failed load the last answer would sit under the new spot's name, so there is none.
  return { model, spot: model.loadError ? null : (live ?? last.current), stale: live === null }
}
