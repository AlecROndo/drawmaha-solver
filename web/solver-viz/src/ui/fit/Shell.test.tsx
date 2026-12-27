/**
 * The one-window shell places panels and nothing else, so what is worth
 * pinning is the placement: every panel it is handed is on the page under
 * its own name (the browser check finds panels by `data-panel`, and a panel
 * that silently is not rendered would pass a "nothing leaves the window"
 * check by not being there), and range vs range keeps only the spot beside
 * the comparison. Rendered to static markup, no DOM.
 */

import { readFileSync } from 'node:fs'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { CELL_MIX_PX } from '../Grid'
import { CELL_NEEDS_PX, denseRows, Shell, Tile } from './Shell'

const tile = (name: string) => (
  <Tile name={name} title={name}>
    <p>{name} body</p>
  </Tile>
)

const panels = {
  hand: tile('hand'),
  deck: tile('deck'),
  main: <div data-panel="main">main</div>,
  spot: tile('spot'),
  ribbon: tile('ribbon'),
  plane: tile('plane'),
  ledger: tile('ledger'),
}

/** The `data-panel` names in document order. */
const names = (html: string): string[] => [...html.matchAll(/data-panel="([^"]+)"/g)].map((m) => m[1])

/** The markup of the column with this class, up to the next column or the end. */
const column = (html: string, cls: string): string => {
  const from = html.indexOf(`class="${cls}"`)
  if (from < 0) return ''
  const next = ['fit-left', 'fit-side'].map((c) => html.indexOf(`class="${c}"`, from + 1)).filter((i) => i > from)
  const main = html.indexOf('data-panel="main"', from)
  const to = Math.min(...next, main > from ? main : Infinity, html.length)
  return html.slice(from, to)
}

describe('Shell', () => {
  it('draws every panel it is handed, the hand and the deck at left, the figures at right', () => {
    const html = renderToStaticMarkup(<Shell node="facing" versus={false} handKey="a" {...panels} />)
    expect(names(html).sort()).toEqual(['deck', 'hand', 'ledger', 'main', 'plane', 'ribbon', 'spot'])
    expect(names(column(html, 'fit-left'))).toEqual(['hand', 'deck'])
    expect(names(column(html, 'fit-side'))).toEqual(['spot', 'ribbon', 'plane', 'ledger'])
  })

  it('carries the node on its root, which is what turns the middle band from a call into a check', () => {
    expect(renderToStaticMarkup(<Shell node="open" versus={false} handKey="a" {...panels} />)).toMatch(/class="rx rx-fit[^"]*"[^>]*data-node="open"/)
  })

  it('at a spot with no figures prints the note in their place', () => {
    const html = renderToStaticMarkup(<Shell node="open" versus={false} handKey="a" {...panels} ribbon={null} plane={null} ledger={null} note="A draw has no mix to chart." />)
    expect(names(column(html, 'fit-side'))).toEqual(['spot'])
    expect(html).toContain('A draw has no mix to chart.')
  })

  it('in range vs range keeps the spot alone at right, with no note under it: the comparison is not missing figures', () => {
    const html = renderToStaticMarkup(<Shell node="facing" versus handKey="a" {...panels} ribbon={null} plane={null} ledger={null} note="A draw has no mix to chart." />)
    expect(html).toMatch(/class="rx rx-fit fit-vs"/)
    expect(names(column(html, 'fit-left'))).toEqual(['hand', 'deck'])
    expect(names(column(html, 'fit-side'))).toEqual(['spot'])
    expect(html).not.toContain('A draw has no mix to chart.')
  })
})

describe('Tile', () => {
  it('is a named panel: a heading over a body, the body scrolling only when asked', () => {
    const fixed = renderToStaticMarkup(tile('ribbon'))
    expect(fixed).toContain('data-panel="ribbon"')
    expect(fixed).toContain('class="fit-body"')
    const scrolls = renderToStaticMarkup(
      <Tile name="ledger" title="Ledger" scroll>
        <p>rows</p>
      </Tile>,
    )
    expect(scrolls).toContain('class="fit-body scroll"')
  })
})

describe('denseRows: the matrix drops a cell\'s second line when its rows are short', () => {
  it('is not dense before a row has been measured', () => {
    expect(denseRows(null)).toBe(false)
  })

  it('is dense exactly when a row is shorter than a cell\'s three lines need', () => {
    expect(denseRows(CELL_NEEDS_PX)).toBe(false)
    expect(denseRows(CELL_NEEDS_PX - 1)).toBe(true)
    // the scrolling page's fixed 72 px cell
    expect(denseRows(72)).toBe(false)
  })

  // The need is a fact about the sheet, so it is read from the sheet: a cell's border and padding,
  // its share, its action word, and the gap and the bar under them. A change to any of those in
  // index.css that this constant does not follow would clip cells in windows the browser check
  // does not happen to open.
  it('holds the need to what index.css declares a cell to be', () => {
    const css = readFileSync(new URL('../../index.css', import.meta.url), 'utf8')
    const body = (selector: string): string => {
      const at = css.indexOf(`\n${selector} {`)
      expect(at, `index.css has no rule for ${selector}`).toBeGreaterThanOrEqual(0)
      return css.slice(at, css.indexOf('}', at))
    }
    const px = (text: string, pattern: RegExp): number[] => {
      const found = text.match(pattern)
      expect(found, `${pattern} not found`).not.toBeNull()
      return found!.slice(1).map(Number)
    }
    const [top, , bottom] = px(body('.grid2 .cell'), /padding: (\d+)px (\d+)px (\d+)px;/)
    const [border] = px(body('.grid2 .cell'), /border: (\d+)px solid/)
    const [share] = px(body('.cell .pct'), /font: 500 ([\d.]+)px\/1 /)
    const [word] = px(body('.cell .dom'), /font: 600 ([\d.]+)px\/1 /)
    const [gap] = px(body('.cell .cellmix'), /margin-top: (\d+)px;/)
    const declared = 2 * border + top + bottom + share + word + gap + CELL_MIX_PX
    expect(CELL_NEEDS_PX).toBeGreaterThanOrEqual(declared)
    expect(CELL_NEEDS_PX - declared).toBeLessThan(1)
  })
})
