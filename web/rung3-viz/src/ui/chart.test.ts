import { describe, expect, it } from 'vitest'

import { barScale, columnEdges, keepTicks, labelPad, step } from './chart'

describe('ticks never print over each other', () => {
  it('keeps every tick that clears the axis end label', () => {
    expect(keepTicks([{ x: 40, text: '100k' }, { x: 300, text: '1M' }], 600, '20M hands per seat')).toEqual([
      { x: 40, text: '100k' },
      { x: 300, text: '1M' },
    ])
  })

  it('drops a tick the end label, right-aligned at the axis end, would cover', () => {
    expect(keepTicks([{ x: 40, text: '100k' }, { x: 120, text: '1M' }], 220, '20M hands per seat').map((t) => t.text)).toEqual(['100k'])
  })

  it('drops the later of two ticks that collide, and copes with no end label', () => {
    expect(keepTicks([{ x: 40, text: '100k' }, { x: 60, text: '200k' }, { x: 120, text: '1M' }], 220, '').map((t) => t.text)).toEqual(['100k', '1M'])
  })
})

describe('the arrow keys walk the checkpoints and stop at the ends', () => {
  it('moves one at a time inside the range', () => {
    expect(step('ArrowRight', 3, 8)).toBe(4)
    expect(step('ArrowLeft', 3, 8)).toBe(2)
    expect(step('ArrowRight', 7, 8)).toBe(7)
    expect(step('ArrowLeft', 0, 8)).toBe(0)
  })

  it('jumps to the ends on Home and End, and leaves any other key to the page', () => {
    expect(step('Home', 3, 8)).toBe(0)
    expect(step('End', 3, 8)).toBe(7)
    expect(step('Tab', 3, 8)).toBeNull()
  })
})

describe('hover columns', () => {
  it('meet halfway between neighbouring marks and reach both edges of the plot', () => {
    expect(columnEdges([10, 30, 90], 0, 100)).toEqual([
      [0, 20],
      [20, 60],
      [60, 100],
    ])
  })
})

describe('bars', () => {
  it('are as long as they can be with every value still written inside the width', () => {
    const rows = [
      { f: 1, text: '10' },
      { f: 0.9, text: '9 a long remark' },
    ]
    const s = barScale(rows, 400)
    for (const r of rows) expect(r.f * s + labelPad([r.text])).toBeLessThanOrEqual(400 + 1e-9)
    expect(rows.some((r) => Math.abs(r.f * s + labelPad([r.text]) - 400) < 1e-9)).toBe(true)
  })
})
