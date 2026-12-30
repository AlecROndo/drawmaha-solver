/**
 * Test helper: serves the real strategy files from web/solver-viz/public, so the tests
 * read exactly the bytes the pages read. Not used by any page.
 */
import { existsSync, readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import type { Fetcher } from '../../../solver-viz/src/mini/data'
import type { StrategyId } from '../../../solver-viz/src/mini/strategies'
import { EXPORTS_BASE, loadStrategy, type Strategy } from './strategy'

export const REPO = fileURLToPath(new URL('../../../../', import.meta.url))

/** In: an address under `/explorer/`. Out: the file as a Response, or a 404. Stands in for the server. */
export const disk: Fetcher = async (url) => {
  const path = `${REPO}web/solver-viz/public/${url.slice(EXPORTS_BASE.length)}`
  if (!url.startsWith(EXPORTS_BASE) || !existsSync(path)) return new Response(null, { status: 404, statusText: 'Not Found' })
  return new Response(new Uint8Array(readFileSync(path)))
}

const kept = new Map<StrategyId, Promise<Strategy>>()

/** In: a strategy id. Out: it, loaded from disk once and shared by every test in the file. */
export function strategy(id: StrategyId = 'tabular'): Promise<Strategy> {
  if (!kept.has(id)) kept.set(id, loadStrategy(id, { fetcher: disk }))
  return kept.get(id)!
}
