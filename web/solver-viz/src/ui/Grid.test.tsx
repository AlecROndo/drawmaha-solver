import { describe, expect, it } from 'vitest'
import { gridView } from '../engine/aggregate'
import { parseBoard } from '../engine/cards'
import { maskFor } from '../engine/filter'
import { policyFor } from '../engine/policy'
import { sampleRange } from '../engine/sample'
import { tableOf } from '../engine/table'
import { renderToStaticMarkup } from 'react-dom/server'
import { toggled } from './Filters'
import { FULL_GAME } from './game'
import { Grid, MARK, maxShareOf, sideOf } from './Grid'

describe('sideOf: the square of a region, sized against the largest region in view', () => {
  it('gives the largest region the whole mark', () => {
    expect(sideOf(0.2, 0.2)).toBe(MARK.max)
    expect(sideOf(0.3, 0.2)).toBe(MARK.max)
  })

  it('gives nothing the minimum chip', () => {
    expect(sideOf(0, 0.2)).toBe(MARK.min)
    expect(sideOf(-1, 0.2)).toBe(MARK.min)
    expect(sideOf(Number.NaN, 0.2)).toBe(MARK.min)
  })

  it('scales by area: a quarter of the share is half the side', () => {
    expect(sideOf(0.05, 0.2)).toBeCloseTo(MARK.max / 2, 10)
    expect(sideOf(0.05, 0.2, 100, 1)).toBeCloseTo(50, 10)
  })

  it('never draws below the chip, and the chip is under a tenth of the mark', () => {
    expect(sideOf(1e-6, 0.2)).toBe(MARK.min)
    expect(MARK.min / MARK.max).toBeLessThan(0.1)
  })

  it('is the whole mark when nothing in view has weight, rather than a division by zero', () => {
    expect(sideOf(0.1, 0)).toBe(MARK.max)
    expect(Number.isFinite(sideOf(0.1, 0))).toBe(true)
  })
})

describe('the mark is sized against the view, so a filter is a zoom', () => {
  it('masking off the largest region drops it to share 0 and hands the whole mark to the largest survivor', () => {
    const s = sampleRange(parseBoard('Ks 9s 4d'), 2000, 11)
    const t = tableOf(s, policyFor(s, 'facing'))
    const whole = gridView(t, null)

    // The row the largest region sits in, and every other row that has anything in it.
    let big = { r: 0, c: 0, share: -1 }
    whole.cells.forEach((row, r) => row.forEach((cell, c) => { if (cell.share > big.share) big = { r, c, share: cell.share } }))
    const kept = new Set(whole.rows.map((row, r) => (row.n > 0 && r !== big.r ? r : -1)).filter((r) => r >= 0))
    expect(kept.size, 'the fixture (Ks 9s 4d, seed 11) must leave mass in a row other than the largest region\'s, or there is nothing to zoom to').toBeGreaterThan(0)

    const view = gridView(t, maskFor(s, { rows: kept, cols: null, held: [] }))
    // The masked row is empty in the view: nothing there can set the maximum.
    for (const cell of view.cells[big.r]) {
      expect(cell.n).toBe(0)
      expect(cell.share).toBe(0)
    }
    // A survivor's share is unchanged (it is still a share of the whole sample), so the
    // view's maximum is the largest kept region of the unfiltered grid ...
    const keptMax = Math.max(...whole.cells.flatMap((row, r) => (kept.has(r) ? row.map((c) => c.share) : [])))
    expect(maxShareOf(view)).toBeCloseTo(keptMax, 12)
    expect(maxShareOf(view)).toBeLessThan(maxShareOf(whole))
    // ... and that region, less than the whole mark before, fills it now.
    expect(sideOf(keptMax, maxShareOf(whole))).toBeLessThan(MARK.max)
    expect(sideOf(keptMax, maxShareOf(view))).toBe(MARK.max)
  })
})

describe('the headers as the filter, where the page has no room for the two lists', () => {
  const s = sampleRange(parseBoard('Ks 9s 4d'), 2000, 11)
  const view = gridView(tableOf(s, policyFor(s, 'facing')), null)
  const base = { game: FULL_GAME, view, node: 'facing' as const, pin: null, onPin: () => undefined }
  const filter = { onRows: () => undefined, onCols: () => undefined }

  it('are plain labels unless the grid is handed a filter', () => {
    const html = renderToStaticMarkup(<Grid {...base} rows={null} cols={null} />)
    expect(html).not.toContain('axbtn')
    expect(html).toContain('inner ↓ · outer →')
  })

  it('are one button per row and per column, pressed where the filter keeps it, with the corner clearing a filter', () => {
    const none = renderToStaticMarkup(<Grid {...base} rows={null} cols={null} filter={filter} />)
    expect([...none.matchAll(/<button[^>]*class="rh axbtn[^"]*"/g)]).toHaveLength(FULL_GAME.rows.length)
    expect([...none.matchAll(/<button[^>]*class="ch [^"]*axbtn"/g)]).toHaveLength(FULL_GAME.cols.length)
    expect(none).not.toContain('aria-pressed="true"')
    expect(none).not.toContain('clear the filter')

    const kept = renderToStaticMarkup(<Grid {...base} rows={new Set([1])} cols={null} filter={filter} />)
    expect([...kept.matchAll(/class="rh axbtn[^"]*"[^>]*aria-pressed="true"/g)]).toHaveLength(1)
    expect(kept).toContain('aria-label="clear the filter"')
  })

  // A header button's label replaces its content for a screen reader, so the label has to carry
  // what the content says: the region and its share of the range.
  it('name the region and its share in each header button\'s label', () => {
    const html = renderToStaticMarkup(<Grid {...base} rows={null} cols={null} filter={filter} />)
    const labels = [...html.matchAll(/<button[^>]*class="(?:rh axbtn[^"]*|ch [^"]*axbtn)"[^>]*aria-label="([^"]+)"/g)].map((m) => m[1])
    expect(labels).toHaveLength(FULL_GAME.rows.length + FULL_GAME.cols.length)
    for (const label of labels) expect(label).toMatch(/^keep the (row|column) .+: \d+(\.\d)?% of the range$/)
  })

  // A component declared inside `Grid` is a new type on every render, and React unmounts and
  // remounts everything under a type it has not seen: a press that re-renders the grid (a pin, a
  // header's filter) would then throw away the very button that was pressed, and the keyboard's
  // focus with it. `Grid` calls no hook, so it can be called as a plain function and its tree read.
  it('creates no component type per render, so a press does not remount the button that was pressed', () => {
    const typesOf = (node: unknown, out: unknown[] = []): unknown[] => {
      if (node === null || node === undefined || typeof node !== 'object') return out
      if (Array.isArray(node)) {
        for (const n of node) typesOf(n, out)
        return out
      }
      const el = node as { type?: unknown; props?: { children?: unknown } }
      if (typeof el.type === 'function') out.push(el.type)
      return typesOf(el.props?.children, out)
    }
    const props = { ...base, rows: null, cols: null, filter }
    const first = typesOf(Grid(props))
    const second = typesOf(Grid(props))
    expect(first.length).toBeGreaterThan(0)
    expect(second).toHaveLength(first.length)
    first.forEach((type, k) => expect(second[k], `the component at ${k} is redeclared on every render`).toBe(type))
  })

  it('a header press follows the checkbox rule: keep one, then two, and keeping all is keeping none', () => {
    const one = toggled(null, 2, 3)
    expect([...(one ?? [])]).toEqual([2])
    const two = toggled(one, 0, 3)
    expect([...(two ?? [])].sort()).toEqual([0, 2])
    expect(toggled(two, 1, 3)).toBeNull()
    expect(toggled(one, 2, 3)).toBeNull()
  })

  it('drops each cell\'s action word when told its rows are short, and keeps the share', () => {
    const roomy = renderToStaticMarkup(<Grid {...base} rows={null} cols={null} />)
    const dense = renderToStaticMarkup(<Grid {...base} rows={null} cols={null} dense />)
    expect(roomy).toMatch(/class="grid2"/)
    expect(dense).toMatch(/class="grid2 dense"/)
    expect(dense).toContain('class="pct"')
  })
})
