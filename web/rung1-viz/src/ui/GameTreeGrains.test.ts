import { describe, expect, it } from 'vitest'
import { DECISION_NODES, TREE_H, TREE_W, actionFrequency, infosetKey, type BetProbability } from '../kuhn'
import { FAST, SLOW, branches, drift, edgeShare, fade, grain, measure, pointOn } from './GameTreeGrains'

/** The equilibrium at alpha = 0.22, the value the committed solve landed on. */
const ALPHA = 0.22
const EQUILIBRIUM: Record<string, number> = {
  J: ALPHA, Q: 0, K: 3 * ALPHA,
  Jp: 1 / 3, Qp: 0, Kp: 1,
  Jb: 0, Qb: 1 / 3, Kb: 1,
  Jpb: 0, Qpb: ALPHA + 1 / 3, Kpb: 1,
}
const equilibrium: BetProbability = (card, history) => EQUILIBRIUM[infosetKey(card, history)]

describe('the share of hands on a branch', () => {
  it('splits every hand between the two branches out of the root', () => {
    expect(edgeShare('', 'p', equilibrium) + edgeShare('', 'b', equilibrium)).toBeCloseTo(1, 12)
    expect(edgeShare('', 'b', equilibrium)).toBeCloseTo(actionFrequency('', 'b', equilibrium), 12)
  })

  it('carries what arrives at a node out of it again', () => {
    for (const node of ['p', 'b', 'pb'] as const) {
      const arrives = edgeShare(node.slice(0, -1) as '' | 'p', node.slice(-1) as 'p' | 'b', equilibrium)
      expect(edgeShare(node, 'p', equilibrium) + edgeShare(node, 'b', equilibrium)).toBeCloseTo(arrives, 12)
    }
  })

  it('is the reach of the node times the frequency of the action there', () => {
    const reach = edgeShare('', 'p', equilibrium)
    expect(edgeShare('p', 'b', equilibrium)).toBeCloseTo(reach * actionFrequency('p', 'b', equilibrium), 12)
  })

  it('is zero on a branch no hand takes', () => {
    const neverBets: BetProbability = () => 0
    expect(edgeShare('', 'b', neverBets)).toBe(0)
    expect(edgeShare('b', 'b', neverBets)).toBe(0)
  })
})

describe('the drawn branches', () => {
  const all = branches()

  it('draws all eight inside the box, each leaving a box and arriving to its right', () => {
    expect(all).toHaveLength(8)
    for (const { curve: c } of all) {
      for (const x of [c[0], c[2], c[4], c[6]]) { expect(x).toBeGreaterThanOrEqual(0); expect(x).toBeLessThanOrEqual(TREE_W) }
      for (const y of [c[1], c[3], c[5], c[7]]) { expect(y).toBeGreaterThanOrEqual(0); expect(y).toBeLessThanOrEqual(TREE_H) }
      expect(c[6]).toBeGreaterThan(c[0])
    }
  })

  it('keeps every box inside the drawing', () => {
    for (const n of DECISION_NODES) {
      expect(n.cx - n.w / 2).toBeGreaterThanOrEqual(0)
      expect(n.cx + n.w / 2).toBeLessThanOrEqual(TREE_W)
      expect(n.cy - 50).toBeGreaterThanOrEqual(0)
      expect(n.cy + 50).toBeLessThanOrEqual(TREE_H)
    }
  })

  it('measures a branch by distance: equal steps along it are equal steps on the page', () => {
    const m = measure(all[0]), at = new Float32Array(2), steps: number[] = []
    let px = m.xs[0], py = m.ys[0]
    for (let i = 1; i <= 20; i++) { pointOn(m, i / 20, 0, at); steps.push(Math.hypot(at[0] - px, at[1] - py)); px = at[0]; py = at[1] }
    const mean = steps.reduce((a, b) => a + b) / steps.length
    for (const d of steps) expect(Math.abs(d - mean) / mean).toBeLessThan(0.05)
  })
})

describe('a grain', () => {
  it('is the same on every draw and stays beside its branch', () => {
    expect(grain(5, 2)).toEqual(grain(5, 2))
    for (let i = 0; i < 300; i++) {
      const g = grain(i, 3)
      expect(g.rest).toBeGreaterThanOrEqual(0)
      expect(g.rest).toBeLessThan(1)
      expect(Math.abs(g.across)).toBeLessThanOrEqual(10.8)
      expect(g.r).toBeGreaterThanOrEqual(0.55)
      expect(g.r).toBeLessThanOrEqual(1.22)
    }
  })

  it('stands at its rest place with the clock stopped and moves at 18 to 26 px a second', () => {
    expect(drift(0.4, 0.5, 200, 0)).toBeCloseTo(0.4)
    const moved = (pace: number) => (drift(0.1, pace, 200, 1) - 0.1) * 200
    expect(moved(0)).toBeCloseTo(SLOW, 4)
    expect(moved(1)).toBeCloseTo(FAST, 4)
  })

  it('starts again at the node when it arrives, invisible at both ends', () => {
    expect(drift(0.99, 1, 100, 1)).toBeLessThan(0.3)
    expect(fade(0)).toBe(0)
    expect(fade(1)).toBe(0)
    expect(fade(0.5)).toBe(1)
  })
})
