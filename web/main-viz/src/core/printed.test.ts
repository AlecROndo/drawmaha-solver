/** The numbers typed in the homepage's HTML, each held to the code it describes. */
import { readFileSync } from 'node:fs'
import { expect, it } from 'vitest'
import { MINI_DECK } from '../../../solver-viz/src/mini/cards'
import { PARAMS } from '../motion/net'
import { REPO } from './disk'

const home = readFileSync(`${REPO}web/main-viz/index.html`, 'utf8')

it("says how many weights the demonstration's network has", () => {
  expect(home).toContain(`That was a ${PARAMS.toLocaleString('en-US')}-weight demonstration`)
})

it('says how many cards the game has, each time it says it', () => {
  const said = [...home.matchAll(/(\d+)[- ]cards?\b/g)].map((m) => Number(m[1]))
  expect(said.length).toBeGreaterThan(2)
  expect(new Set(said)).toEqual(new Set([MINI_DECK.length]))
})
