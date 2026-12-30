import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { formatHash, GAME_IDS, TAB_IDS } from '../../solver-viz/src/ui/hash'
import { STRATEGIES } from '../../solver-viz/src/mini/strategies'
import { areas, experiments, researchHash } from './core/research'
import { REPO } from './core/disk'
import { START, writeUrl } from './core/url'
import { explorerAddress, writeUpAddress } from './old-links'

describe('a link shared before the new pages', () => {
  it('sends every hash the range explorer writes to /explorer, unchanged', () => {
    for (const game of GAME_IDS) for (const tab of TAB_IDS) for (const { id: strategy } of STRATEGIES) {
      const hash = formatHash({ game, tab, strategy })
      expect(explorerAddress(hash)).toBe(`/explorer${hash}`)
    }
    expect(explorerAddress('#full')).toBe('/explorer#full')
  })
  it('keeps the solver page’s own hashes, and no hash, on the solver page', () => {
    for (const hash of ['', '#', `#${writeUrl(START)}`]) expect(explorerAddress(hash)).toBeNull()
  })
  it('opens every area and experiment of the research map under its new name', () => {
    for (const a of areas) expect(researchHash(`#${a.id}`)).toBe(`#a=${a.id}`)
    for (const e of experiments) expect(researchHash(`#${e.id}`)).toBe(`#e=${e.id}`)
    for (const hash of ['', '#', '#a=regret', '#e=vr-mccfr', '#nothing']) expect(researchHash(hash)).toBe(hash)
  })
  it('sends the write-up’s chapters and tabs on, and nothing of the research page', () => {
    const chapters = [...readFileSync(`${REPO}web/rung3-viz/src/ui/contents.ts`, 'utf8').matchAll(/id: '(ch-\d+)'/g)].map((m) => `#${m[1]}`)
    expect(chapters.length).toBeGreaterThan(5)
    for (const hash of [...chapters, '#research', '#play', '#learn', '#learn/versus/deep-pi']) expect(writeUpAddress(hash)).toBe(`/mini-drawmaha${hash}`)
    for (const { id } of [...areas, ...experiments]) for (const hash of [`#${id}`, `#a=${id}`, `#e=${id}`]) expect(writeUpAddress(hash)).toBeNull()
    expect(writeUpAddress('')).toBeNull()
  })
})
