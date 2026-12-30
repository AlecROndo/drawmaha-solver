import { describe, expect, test } from 'vitest'
import { decade, linePath, nearest, scaleOf, spread, valueAt } from './chart'

describe('scaleOf', () => {
  test('a log axis puts equal ratios at equal distances', () => {
    const s = scaleOf({ min: 1, max: 10_000, log: true }, 0, 400)
    expect([1, 10, 100, 10_000].map(s)).toEqual([0, 100, 200, 400])
  })
  test('a linear axis can run downwards, as a y axis does', () => {
    const s = scaleOf({ min: 0, max: 1 }, 200, 0)
    expect([0, 0.25, 1].map(s)).toEqual([200, 150, 0])
  })
  test('a value outside the axis stops at its end', () => {
    const s = scaleOf({ min: 1, max: 100, log: true }, 0, 200)
    expect([s(0.001), s(1e6)]).toEqual([0, 200])
  })
  test('valueAt is its inverse', () => {
    expect(valueAt({ min: 1, max: 10_000, log: true }, 0.5)).toBeCloseTo(100)
    expect(valueAt({ min: 0, max: 8 }, 2)).toBe(8)
  })
})

test('a line breaks at a point with no place on the axis instead of diving to the floor', () => {
  const id = (v: number) => v
  expect(linePath([[0, 1], [1, 2], [2, null], [3, 4]], id, id)).toBe('M0 1L1 2M3 4')
})

describe('spread', () => {
  test('labels that end together are pushed apart, in order, inside the plot', () => {
    const out = spread([100, 101, 102], 16, 0, 110)
    expect(out[1] - out[0]).toBeGreaterThanOrEqual(16)
    expect(out[2] - out[1]).toBeGreaterThanOrEqual(16)
    expect(Math.max(...out)).toBeLessThanOrEqual(110)
  })
  test('labels already apart stay on their lines', () => {
    expect(spread([90, 10], 16, 0, 200)).toEqual([90, 10])
  })
})

test('nearest finds the sample closest on a log axis', () => {
  const at = (t: number) => nearest([1, 10, 100, 1000], t, true)
  expect([at(1), at(4), at(40), at(9999)]).toEqual([0, 1, 2, 3])
})

test('every decade of a log axis has a label of its own', () => {
  expect([0, 1, 2, 3, 4, 5, 6].map(decade)).toEqual(['1', '0.1', '0.01', '0.001', '1e−4', '1e−5', '1e−6'])
})
