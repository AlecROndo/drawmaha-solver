import { afterEach, expect, test, vi } from 'vitest'
import { askLocalSolver } from './localSolver'

/** Stubs `fetch` with one answer. */
const answer = (body: string, status = 200) => vi.stubGlobal('fetch', async () => new Response(body, { status }))

afterEach(() => vi.unstubAllGlobals())

test('a run is handed back as the solver sent it', async () => {
  answer('{"ev":[1]}')
  expect(await askLocalSolver('kuhn-exploit-server', {})).toEqual({ ev: [1] })
})

test('a web page, an empty 404 and a dead port all say that no solver answered, and how to start one', async () => {
  const absent = /No solver answered.*uv run kuhn-exploit-server/
  answer('<!DOCTYPE html>', 501)
  await expect(askLocalSolver('kuhn-exploit-server', {})).rejects.toThrow(absent)
  // what Vite's proxy answers under `npm run dev` when nothing listens on the solver's port
  answer('', 502)
  await expect(askLocalSolver('kuhn-exploit-server', {})).rejects.toThrow(absent)
  answer('', 404)
  await expect(askLocalSolver('kuhn-exploit-server', {})).rejects.toThrow(absent)
  vi.stubGlobal('fetch', () => Promise.reject(new TypeError('Failed to fetch')))
  await expect(askLocalSolver('kuhn-exploit-server', {})).rejects.toThrow(absent)
})

test("the solver's own error is shown as it is", async () => {
  answer('{"error":"unknown spot Zb"}', 400)
  await expect(askLocalSolver('kuhn-exploit-server', {})).rejects.toThrow('unknown spot Zb')
})
