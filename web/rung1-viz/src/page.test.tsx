/**
 * What the page must still say and offer in each view, read off the markup
 * React renders (no DOM): the solve, a hand against it, and every state of
 * the exploit view, before a run, after one, after an edit, after a failure.
 */
import { renderToStaticMarkup } from 'react-dom/server'
import { beforeAll, describe, expect, test, vi } from 'vitest'
import App from './App'
import { ExploitView } from './ui/ExploitTab'
import { HandTable, dealHand, play } from './ui/PlayPanel'
import { SEAT_SPOTS, equilibriumBet, type Exploit, type ExploitRun } from './ui/useExploit'
import { SOLVE } from './ui/useSolve'

/** The words of a piece of markup, tags dropped and spaces closed up. */
const words = (el: React.ReactElement) =>
  renderToStaticMarkup(el)
    .replace(/<[^>]+>/g, ' ')
    .replace(/&#x27;/g, "'")
    .replace(/\s+/g, ' ')

const seat1 = Object.fromEntries(SEAT_SPOTS[1].map((k) => [k, equilibriumBet(k)]))

/** Two checkpoints of a run against a locked P1, in the shape the server answers with. */
const RUN: ExploitRun = {
  exploiter: 0,
  iterations: [1, 20000],
  bet: Object.fromEntries(Object.keys(SOLVE.bet).map((k) => [k, [0.5, SOLVE.closedForm[k]]])),
  locked: seat1,
  ceiling: -0.05,
  achieved: -0.0504,
  gap: 0.0004,
  evSeat: 0,
  ev: [-0.2, -0.0504],
  bestResponse: SOLVE.closedForm,
  nashValue: -0.0556,
}

/** The exploit view's state with nothing locked and nothing run, then what a test changes. */
const state = (over: Partial<Exploit>): Exploit => {
  const nothing = () => {}
  return {
    locked: {}, fullSeat: null, stale: false, busy: false, error: null, run: null, index: 0, last: 0, playing: false,
    toggleLock: nothing, setLockValue: nothing, lockSeat: nothing, clearLocks: nothing,
    solve: async () => {}, toggle: nothing, scrub: nothing, ...over,
  }
}

beforeAll(() => {
  // reduced motion: the page opens on the finished solve
  vi.stubGlobal('matchMedia', () => ({ matches: true }))
})

describe('the solve', () => {
  test('opens on the grade the export holds, with both views and the way back', () => {
    const html = renderToStaticMarkup(<App />)
    expect(html).toContain('<h1>Kuhn poker:<span>exploitable by 0.00063.</span></h1>')
    expect(html).toContain('href="https://drawmaha.app/benchmarks"')
    expect(html).toMatch(/aria-pressed="true">Solve.*aria-pressed="false">Exploit/)
    expect(html).toContain('id="play"')
  })
  test('says what every number is, which way is better, and what it is checked against', () => {
    const text = words(<App />)
    for (const w of [
      'Exploitability ↓', 'times as exploitable', 'iteration 100,000 of 100,000', 'chips per hand, lower is better',
      '−0.05555 against the exact −1/18', 'The bluff is discovered, not supplied', 'anywhere in [0, ⅓]',
      'Only the average converges', 'both axes log', '1/√T', 'Only the average carries a guarantee',
      'All twelve spots end within 0.003 of the closed form', 'Largest gap now', 'by construction',
      'You against the equilibrium', 'never adapts to you', 'Seats alternate', 'deterministic: no seed',
    ])
      expect(text).toContain(w)
  })
})

describe('a hand against the equilibrium', () => {
  test('the bot’s card stays face down until the hand is over, then turns', () => {
    const hand = dealHand(0)
    expect(words(<HandTable hand={hand} number={1} onAct={() => {}} onNext={() => {}} />)).toMatch(/You to act.*check.*bet 1/)
    expect(renderToStaticMarkup(<HandTable hand={hand} number={1} onAct={() => {}} onNext={() => {}} />)).toContain('face down')
    const bet = play(hand, 'b')
    expect(bet.result).not.toBeNull()
    const text = words(<HandTable hand={bet} number={1} onAct={() => {}} onNext={() => {}} />)
    expect(text).toMatch(/(You win|The bot wins) [12]/)
    expect(text).toContain('Next hand')
  })
  test('the pot is both antes and every chip bet since', () => {
    const hand = { ...dealHand(1), history: 'b' }
    expect(words(<HandTable hand={hand} number={1} onAct={() => {}} onNext={() => {}} />)).toMatch(/Pot 3 .*fold.*call 1/)
  })
})

describe('the exploit view', () => {
  test('before a run: how to lock, what a run gives, and no run without a lock', () => {
    const text = words(<ExploitView x={state({})} />)
    for (const w of ['A locked spot never learns', 'Lock all of P1', 'Lock all of P0', 'Nothing is locked', 'all 64 pure strategies', 'Runs need the Python solver on your own computer'])
      expect(text).toContain(w)
    expect(renderToStaticMarkup(<ExploitView x={state({})} />)).toMatch(/disabled="">Run CFR/)
  })
  test('locks: a slider and a way out for each, and what a partial or whole seat means', () => {
    const part = renderToStaticMarkup(<ExploitView x={state({ locked: { Kb: 0.4 } })} />)
    expect(part).toContain('aria-label="P(bet) at Kb"')
    expect(part).toContain('aria-label="Unlock Kb"')
    expect(part).toContain('1 spot is locked')
    expect(words(<ExploitView x={state({ locked: seat1, fullSeat: 1 })} />)).toContain("All six of P1's spots are locked")
  })
  test('after a whole-seat run: the gap Nash leaves, and CFR graded against the exact answer', () => {
    const text = words(<ExploitView x={state({ locked: seat1, fullSeat: 1, run: RUN, index: 1, last: 1 })} />)
    for (const w of [
      'Nash leaves 0.00560 chips a hand on the table', 'higher is better ↑', 'Equilibrium play earns −0.05560',
      'The exact best response earns −0.05000', 'CFR still short of the ceiling by 0.000400', 'P1 is held at your strategy',
      'never imported the solver', 'iteration 20,000 of 20,000',
    ])
      expect(text).toContain(w)
  })
  test('a partial run has no ceiling, an edit marks the run old, a failure says why', () => {
    const partial = { ...RUN, exploiter: null, ceiling: null, gap: null, bestResponse: null, nashValue: null }
    expect(words(<ExploitView x={state({ locked: { Kb: 1 }, run: partial, last: 1 })} />)).toContain('no exact ceiling to grade it against')
    expect(words(<ExploitView x={state({ locked: { Kb: 1 }, run: RUN, stale: true, last: 1 })} />)).toContain('previous run')
    expect(words(<ExploitView x={state({ error: 'No solver reachable.' })} />)).toContain('No solver reachable.')
  })
})
