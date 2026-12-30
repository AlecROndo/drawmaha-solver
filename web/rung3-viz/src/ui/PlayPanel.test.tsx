/**
 * The card face is the one piece of the Play tab whose markup carries logic:
 * the suit picks the ink class, the rank and glyph are split into two
 * elements the theme places, and the whole span is one labelled image.
 * Rendered to static markup (no DOM), so this pins structure, not pixels.
 */

import { readFileSync } from 'node:fs'
import { renderToStaticMarkup } from 'react-dom/server'
import { expect, test } from 'vitest'
import { SUITS, sym } from '../minidraw'
import { type Manifest, freshSession, playAct } from '../play'
import { CardGlyph, PlayPanel } from './PlayPanel'

/** A card is rank × 3 + suit, so 4h is 2 × 3 + 2 = 8. */
const index = (rank: string, suit: string) => '23456'.indexOf(rank) * SUITS.length + SUITS.indexOf(suit)

test("a face is the theme's cardface: a rank and a hidden glyph in the suit's class, labelled with its name", () => {
  const html = renderToStaticMarkup(<CardGlyph card={index('4', 'h')} />)
  expect(html).toMatch(/^<span class="pcard cardface su-h" role="img" aria-label="4h">/)
  expect(html).toContain('<b>4</b>')
  expect(html).toContain('<i aria-hidden="true">♥</i>')
})

test('the three suits map to su-c clubs, su-d diamonds, su-h hearts', () => {
  const seen = ['c', 'd', 'h'].map((suit) => {
    const c = index('6', suit)
    const html = renderToStaticMarkup(<CardGlyph card={c} />)
    expect(html).toContain(`aria-label="${sym(c)}"`)
    // the glyph is everything inside the <i>, not one code unit, so a glyph that grew a variation selector would still match
    const m = html.match(/class="pcard cardface su-([cdh])".*<i aria-hidden="true">([^<]+)<\/i>/)
    return m ? `${m[1]}${m[2]}` : html
  })
  expect(seen).toEqual(['c♣', 'd♦', 'h♥'])
})

test('face down and not-yet-dealt are empty labelled images; small only adds a class', () => {
  expect(renderToStaticMarkup(<CardGlyph hidden />)).toBe(
    '<span class="pcard cardface back" role="img" aria-label="a card, face down"></span>',
  )
  expect(renderToStaticMarkup(<CardGlyph />)).toBe('<span class="pcard cardface empty" role="img" aria-label="no card yet"></span>')
  expect(renderToStaticMarkup(<CardGlyph card={index('2', 'c')} small />)).toMatch(/^<span class="pcard small cardface su-c"/)
})

/** The one mapping the markup tests cannot see: which ink each suit wears, on the theme's face and in this sheet's line of type. */
test('the theme and the sheet give each suit the same ink on the face and in text: clubs ink, diamonds and hearts the wine', () => {
  const theme = readFileSync(new URL('../theme.css', import.meta.url), 'utf8')
  const sheet = readFileSync(new URL('../index.css', import.meta.url), 'utf8')
  /** The token a selector's own rule colours it with, alone or in a list; null where the suit keeps the card's ink. */
  const ink = (css: string, selector: string) => {
    for (const [, list, body] of css.replace(/\/\*[\s\S]*?\*\//g, '').matchAll(/([^{}]+)\{([^{}]*)\}/g))
      if (list.split(',').some((s) => s.trim() === selector)) return body.match(/(?:^|\s)color: var\((--[a-z0-9-]+)\)/)?.[1] ?? null
    return null
  }
  expect(ink(theme, '.cardface')).toBe('--ink')
  const faces = ['c', 'd', 'h'].map((k) => ink(theme, `.cardface.su-${k}`))
  const names = ['c', 'd', 'h'].map((k) => ink(sheet, `.ctext.su-${k}`))
  expect(faces).toEqual([null, '--suit-red', '--suit-red'])
  expect(names).toEqual(faces)
})

/** The page at a sitting, as markup. */
const page = (session: Parameters<typeof PlayPanel>[0]['session'], manifest: Manifest | null) =>
  renderToStaticMarkup(<PlayPanel session={session} setSession={() => {}} pack={{ manifest, loaded: manifest ? 1 : 0, error: null }} />)
const pack = (name: string) => JSON.parse(readFileSync(new URL(`../../public/deals/${name}`, import.meta.url), 'utf8'))
/** How many places the table has: rows, cards, the row of actions, the coach. */
const places = (html: string) => ['class="seat"', 'pcard cardface', 'class="acts"', 'class="turn"', 'coach panel'].map((c) => html.split(c).length - 1)

test('the table has the same places before the deal, during a hand and after it, so nothing shifts as a hand moves on', () => {
  const dealt = freshSession(pack('pack-00.json'), () => 0.5)
  const same = [3, 8, 1, 1, 1]
  expect(places(page(freshSession([]), null))).toEqual(same)
  expect(places(page(dealt, pack('index.json')))).toEqual(same)
  expect(places(page(playAct(dealt, 'c', () => 0.5), pack('index.json')))).toEqual(same)
})

test("the solver's cards and mix stay down until the hand is over, then both holdings show", () => {
  let s = freshSession(pack('pack-00.json'), () => 0.5)
  const manifest = pack('index.json')
  for (let step = 0; s.hand!.result === null; step++) {
    const html = page(s, manifest)
    expect(html.split('a card, face down').length - 1).toBe(3)
    expect(html).toContain(`Roll ${s.hand!.pendingRoll}.`)
    const drawing = html.includes('The draw')
    s = playAct(s, drawing ? 'n' : 'c', () => 0.5)
    expect(step).toBeLessThan(6)
  }
  const html = page(s, manifest)
  expect(html).not.toContain('a card, face down')
  expect(html).toContain('Deal the next hand')
  expect(html).toContain('Settled hands')
})
