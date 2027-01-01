/**
 * What the page must still say and offer in every mode, read off the markup
 * React renders (no DOM): the controls, the numbers, the honest captions.
 */
import { renderToStaticMarkup } from 'react-dom/server'
import { beforeAll, describe, expect, test, vi } from 'vitest'
import App from './App'
import { Engine, type Mode } from './sim/engine'
import { Console } from './ui/Controls'
import { ConvergenceChart } from './ui/ConvergenceChart'
import { ExploitChart } from './ui/ExploitChart'
import { LastTen, Numbers } from './ui/Scoreboard'
import { TracePanel } from './ui/TracePanel'
import { samples } from './ui/samples'
import type { Simulation } from './ui/useSimulation'

/** The words of a piece of markup, tags dropped and spaces closed up. */
const words = (el: React.ReactElement) =>
  renderToStaticMarkup(el)
    .replace(/<[^>]+>/g, ' ')
    .replace(/&#x27;/g, "'")
    .replace(/\s+/g, ' ')

/** A finished stretch of play in one mode, as the page's hook would hold it. */
function simOf(mode: Mode, rounds: number): Simulation {
  const engine = new Engine({ mode, seed: 42, fixedDist: [0.5, 0.25, 0.25] })
  if (mode === 'vs-you') for (let i = 0; i < rounds; i++) engine.playUserAction((i % 3) as 0 | 1 | 2)
  else engine.step(rounds)
  const nothing = () => {}
  return {
    engine, mode, seed: 42, fixedDist: [0.5, 0.25, 0.25], running: false, speed: 1000, version: 1,
    setMode: nothing, setSeed: nothing, setFixedDist: nothing, setRunning: nothing, setSpeed: nothing,
    stepN: nothing, playUserAction: nothing, reset: nothing,
  }
}

beforeAll(() => {
  vi.stubGlobal('matchMedia', () => ({ matches: true }))
})

test('the page opens on the headline, the grade, and the way back to Benchmarks', () => {
  const html = renderToStaticMarkup(<App />)
  expect(html).toContain('<h1>Rock-paper-scissors,<span>by regret matching.</span></h1>')
  expect(html).toContain('0.0009 chips per round')
  expect(html).toContain('href="https://drawmaha.app/benchmarks"')
  expect(html).toContain('No rounds played yet')
})

describe('the controls of each mode', () => {
  test('self-play runs, steps and resets, with a speed and a seed', () => {
    const text = words(<Console sim={simOf('self-play', 0)} />)
    for (const w of ['Run', 'Step ×1', '×100', '×10k', 'Reset', 'Self-play', 'Vs a fixed mix', 'Vs you', '1.0k rounds / s', 'Seed'])
      expect(text).toContain(w)
    expect(text).not.toContain('The opponent throws')
  })
  test('a fixed mix adds the three weights', () => {
    const text = words(<Console sim={simOf('vs-fixed', 0)} />)
    expect(text).toContain('The opponent throws rock 50% paper 25% scissors 25%')
  })
  test('against you there are three throws and nothing to run', () => {
    const text = words(<Console sim={simOf('vs-you', 0)} />)
    expect(text).toContain('Rock Paper Scissors Reset')
    expect(text).not.toContain('Speed')
  })
})

describe('the numbers', () => {
  test('self-play: the round, the average now, the grade', () => {
    const text = words(<Numbers engine={simOf('self-play', 3943).engine} />)
    expect(text).toContain('Round 3 943')
    expect(text).toContain('Exploitability ↓')
    expect(text).toContain('Graded run ↓ 0.0009 in Python, 100,000 rounds')
  })
  test('a scored mode: chips, chips a round, and the best reply they are measured against', () => {
    const { engine } = simOf('vs-fixed', 500)
    const text = words(<Numbers engine={engine} />) + words(<LastTen engine={engine} />)
    expect(text).toContain("The learner's chips")
    expect(text).toContain('Per round')
    expect(text).toContain('pure paper, earns +0.250 a round')
    expect(text.match(/won|lost|tied/g)!.length).toBeGreaterThanOrEqual(10)
  })
  test('against you the last round is said in words', () => {
    expect(words(<Numbers engine={simOf('vs-you', 3).engine} />)).toMatch(/You threw scissors, the bot threw \w+/)
  })
})

test('a sample of now follows the stored history, so the charts end on the round the page prints', () => {
  const { engine } = simOf('self-play', 3943)
  expect(engine.history.at(-1)!.t).toBe(3940)
  expect(samples(engine).at(-1)!.t).toBe(3943)
  expect(samples(simOf('self-play', 1000).engine)).toHaveLength(1000)
})

test('both charts say the measure, which way is better, and their mode', () => {
  const self = simOf('self-play', 2000).engine
  expect(words(<ExploitChart engine={self} />)).toMatch(/chips\/round · lower is better ↓ · both axes log.*1\/√T.*falls like 1\/√T/)
  expect(words(<ExploitChart engine={simOf('vs-fixed', 2000).engine} />)).not.toContain('1/√T')
  expect(words(<ConvergenceChart engine={self} />)).toMatch(/the dash is ⅓.*Round 2 000: rock 0\.\d{3} , paper 0\.\d{3} , scissors 0\.\d{3}/)
})

test('past nine million rounds the exploitability axis names each decade once', () => {
  const { engine } = simOf('self-play', 2000)
  engine.iteration = 9_100_000
  const html = renderToStaticMarkup(<ExploitChart engine={engine} />)
  expect(html.match(/>1e−\d</g)).toEqual(['>1e−4<', '>1e−5<'])
})

test('a chart the arrow keys read has a live region, silent until a key is pressed', () => {
  const html = renderToStaticMarkup(<ExploitChart engine={simOf('self-play', 2000).engine} />)
  expect(html).toContain('<p class="c-said" aria-live="polite" aria-atomic="true"></p>')
})

test('the last round is one line while it runs and every step of its arithmetic when paused', () => {
  const { engine } = simOf('self-play', 50)
  const line = words(<TracePanel engine={engine} running />)
  const full = words(<TracePanel engine={engine} running={false} />)
  expect(line).toMatch(/round 50 .* ⟨σ, u⟩ = .* ΔR = .* avg = /)
  expect(line).not.toContain('new cumulative R')
  for (const w of ['utility u = PAYOFF[:, b]', 'acting strategy σ', 'new cumulative R', 'next σ = R⁺ / ΣR⁺', 'over n = 50'])
    expect(full).toContain(w)
})
