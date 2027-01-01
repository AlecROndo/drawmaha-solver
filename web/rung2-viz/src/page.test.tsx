/**
 * What the page must still say and offer in each view, read off the markup
 * React renders (no DOM): the line and both seats, the locks and the runs
 * they produce, and a hand against the solver with its grades.
 */
import { renderToStaticMarkup } from 'react-dom/server'
import { beforeAll, describe, expect, test, vi } from 'vitest'
import App from './App'
import type { Strategy } from './leduc'
import { freshSession, playAct, type Session } from './play'
import { SOLVE } from './solve'
import type { Step, Walk } from './timeline'
import { PlayPanel } from './ui/PlayPanel'
import { ResponsePanel } from './ui/ResponsePanel'
import { SeatPanel } from './ui/SeatPanel'
import { Path } from './ui/Timeline'
import type { Exploit, ExploitRun } from './ui/useExploit'

/** The words of a piece of markup, tags dropped and spaces closed up. */
const words = (el: React.ReactElement) =>
  renderToStaticMarkup(el)
    .replace(/<[^>]+>/g, ' ')
    .replace(/&#x27;/g, "'")
    .replace(/\s+/g, ' ')

const nothing = () => {}

/** The exploit state with nothing locked and nothing run, then what a test changes. */
const state = (over: Partial<Exploit>): Exploit => ({
  locked: {}, lockedCount: 0, run: null, busy: false, error: null, stale: false, fullSeat: null,
  toggleLock: nothing, setLockValue: nothing, lockSeat: nothing, clearLocks: nothing, solve: async () => {}, ...over,
})

/** A walk along actions and board cards, in the page's own shorthand: `ccJc`. */
const walkOf = (line: string, cur = line.length): Walk => ({
  path: [...line].map((v) => ({ k: 'JQK'.includes(v) ? 'b' : 'a', v }) as Step),
  cur,
})

const RUN: ExploitRun = {
  exploiter: 0, iterations: [200], ev: [0.1], evSeat: 0, strategy: SOLVE.strategy, locked: {},
  ceiling: 0.5, achieved: 0.49, gap: 0.01, bestResponse: null, nashValue: 0.2,
}

beforeAll(() => {
  vi.stubGlobal('location', { hash: '' })
})

describe('the band', () => {
  test('the grade, the game value against the exact one, and where they come from', () => {
    const html = renderToStaticMarkup(<App />)
    expect(html).toContain('<h1>Leduc poker:<span>exploitable by 0.011.</span></h1>')
    expect(html).toContain('href="https://drawmaha.app/benchmarks"')
    const text = words(<App />)
    for (const w of ['288 information sets', 'Runs need the Python solver on your own computer', 'Exploitability ↓', '−0.0874', '−0.0856', 'linear-program', 'committed 2,000-iteration solve', 'No CFR runs in TypeScript'])
      expect(text).toContain(w)
  })
})

describe('the line so far', () => {
  test('one station per event with the pot where it moves, and who acts next', () => {
    const text = words(<Path walk={walkOf('crcJ')} setWalk={nothing} />)
    expect(text).toMatch(/Back.*Start over.*Deal pot 2.*P0 check.*P1 bet pot 4.*P0 call pot 6.*Board J.*P0 to act/)
  })
  test('rewound, the stations ahead stay and the current one is marked', () => {
    const html = renderToStaticMarkup(<Path walk={walkOf('ccJc', 1)} setWalk={nothing} />)
    expect(html).toContain('ahead')
    expect(html).toMatch(/aria-current="step"[^>]*>P0 check/)
    expect(html).toContain('Rewinding keeps the stations ahead')
    expect(html).not.toContain('to act')
  })
})

describe('the seats', () => {
  test('the acting seat holds the actions, with how often each is reached in round 1', () => {
    const text = words(<SeatPanel seat={1} walk={walkOf('c')} setWalk={nothing} x={state({})} />)
    expect(text).toMatch(/P1 is to act.*check \d+%.*bet \d+%.*Likely holding/)
  })
  test('round 2 carries no reach, a fork says what it replaces', () => {
    const text = words(<SeatPanel seat={0} walk={walkOf('ccJcc', 3)} setWalk={nothing} x={state({})} />)
    expect(text).toMatch(/check bet A different choice here replaces the 2 steps ahead/)
  })
  test('the waiting seat shows what it did; a locked row off Nash keeps the baseline beneath it', () => {
    const locked: Strategy = { 'J:': { c: 0, r: 1 } }
    const html = renderToStaticMarkup(<SeatPanel seat={0} walk={walkOf('c')} setWalk={nothing} x={state({ locked, lockedCount: 1 })} />)
    expect(html).toContain('P0 is waiting')
    expect(html).toContain('took')
    expect(html).toContain('the Nash baseline before your edit')
    expect(html).toMatch(/aria-label="Lock J at this spot" aria-pressed="true"/)
  })
})

describe('locks and runs', () => {
  test('nothing locked: how to start, and no run', () => {
    expect(renderToStaticMarkup(<ResponsePanel x={state({})} />)).toMatch(/disabled="">Run the solver/)
    expect(words(<ResponsePanel x={state({})} />)).toContain('Nothing is locked')
  })
  test('a whole seat is graded exactly; a partial lock says it cannot be', () => {
    const graded = words(<ResponsePanel x={state({ lockedCount: 144, fullSeat: 1, run: RUN })} />)
    for (const w of ['All 144 of P1', 'Equilibrium play earns 0.20000', 'The exploiter takes 0.50000', 'The band between 0.30000', 'CFR is short of it by ↓ 0.010000'])
      expect(graded).toContain(w)
    const partial = words(<ResponsePanel x={state({ lockedCount: 2, run: { ...RUN, exploiter: null } })} />)
    expect(partial).toContain('2 spots locked')
    expect(partial).toContain('A constrained equilibrium, not a best response')
  })
  test('an edit marks the run old, a failure says why, a lock alone is ready to run', () => {
    expect(words(<ResponsePanel x={state({ lockedCount: 1, run: RUN, stale: true })} />)).toContain('the previous run')
    expect(words(<ResponsePanel x={state({ lockedCount: 1, error: 'No solver reachable.' })} />)).toContain('No solver reachable.')
    expect(words(<ResponsePanel x={state({ lockedCount: 1 })} />)).toContain('a second per twenty iterations')
  })
})

describe('a hand against the solver', () => {
  /** Seat 0 with every draw at 0.5: the roll is 50 and the hand replays the same. */
  const start = (): Session => freshSession(SOLVE.strategy, () => 0.5)

  test('before you act: the roll, the pot, the prices, and a solver card face down', () => {
    const text = words(<PlayPanel session={start()} setSession={nothing} />)
    expect(text).toMatch(/You to act.*Pot 2.*check.*bet 2.*Roll 50/)
    expect(text).toContain('It never adapts')
    expect(renderToStaticMarkup(<PlayPanel session={start()} setSession={nothing} />)).toContain('face down')
  })
  test('after you act: your mix, the roll, the grade and the total', () => {
    const text = words(<PlayPanel session={playAct(start(), 'r', SOLVE.strategy, () => 0.5)} setSession={nothing} />)
    expect(text).toMatch(/roll 50 (Matches the solver at this roll|\d+ points? off; at this roll the solver would check)/)
    expect(text).toMatch(/Points off, lower is better ↓ \d+/)
  })
  test('a finished hand shows both cards and deals the next', () => {
    let s = start()
    for (let i = 0; i < 8 && s.hand.result === null; i++) s = playAct(s, 'c', SOLVE.strategy, () => 0.5)
    const html = renderToStaticMarkup(<PlayPanel session={s} setSession={nothing} />)
    expect(html).toContain('Deal the next hand')
    expect(html).not.toContain('face down')
    expect(html).toMatch(/you held [JQK], the solver [JQK]/)
  })
})
