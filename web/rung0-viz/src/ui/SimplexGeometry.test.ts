import { describe, expect, it } from 'vitest'
import { BIG, ZOOM, cornerShare, grainInk, grainOf, magnify, project } from './SimplexGeometry'

describe('the strategy triangle', () => {
  it('puts a pure strategy on its corner and the uniform mix at the centre', () => {
    expect(project([1, 0, 0], BIG)).toEqual(BIG[0])
    expect(project([0, 0, 1], BIG)).toEqual(BIG[2])
    const [x, y] = project([1 / 3, 1 / 3, 1 / 3], BIG)
    expect(x).toBeCloseTo(350)
    expect(y).toBeCloseTo(400)
  })

  it('magnifies about the Nash: the centre stays, and a sixth of the way to a corner reaches it', () => {
    expect(magnify([1 / 3, 1 / 3, 1 / 3], ZOOM)).toEqual([1 / 3, 1 / 3, 1 / 3])
    const sixth: [number, number, number] = [1 / 3 + (2 / 3) / ZOOM, 1 / 3 - (1 / 3) / ZOOM, 1 / 3 - (1 / 3) / ZOOM]
    const out = magnify(sixth, ZOOM)
    expect(out[0]).toBeCloseTo(1)
    expect(out[1]).toBeCloseTo(0)
    expect(out[0] + out[1] + out[2]).toBeCloseTo(1)
  })

  it('writes 44% at a corner of the six-times view', () => {
    expect(cornerShare(ZOOM)).toBeCloseTo(0.4444, 3)
    expect(cornerShare(1)).toBe(1)
  })

  it('keeps a grain where it was drawn and thins the old ones towards 30%', () => {
    expect(grainOf(17)).toEqual(grainOf(17))
    const [dx, dy, r] = grainOf(17)
    expect(Math.abs(dx)).toBeLessThanOrEqual(0.8)
    expect(Math.abs(dy)).toBeLessThanOrEqual(0.8)
    expect(r).toBeGreaterThanOrEqual(0.6)
    expect(r).toBeLessThanOrEqual(1.34)
    expect(grainInk(0, 100)).toBeCloseTo(0.3)
    expect(grainInk(99, 100)).toBeCloseTo(1)
    expect(grainInk(0, 1)).toBe(1)
  })
})
