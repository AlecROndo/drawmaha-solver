/**
 * The shared chrome says what the site is now: the wordmark and six places in
 * the top bar, three columns of links in the footer. Rendered to static
 * markup (no DOM), so the test reads the same file every app carries and
 * nothing about the browser.
 */

import { renderToStaticMarkup } from 'react-dom/server'
import { expect, test } from 'vitest'
import { Footer, TopBar } from './site'

/** The method's words stay on the Benchmarks page and in the README; the chrome never says them. */
const BANNED = /Rungs|rung 0|ladder|climb/i

test('the top bar is the wordmark, then the six places in order, the current one marked', () => {
  const html = renderToStaticMarkup(<TopBar here="benchmarks" />)
  const links = [...html.matchAll(/<a class="(\w+)" href="([^"]+)"[^>]*>([^<]+)<\/a>/g)].map((m) => m.slice(1))
  expect(links).toEqual([
    ['word', 'https://drawmaha.app', 'drawmaha'],
    ...['Solver', 'Research', 'Play', 'Benchmarks', 'Rules', 'Wiki'].map((w) => ['navbtn', `https://drawmaha.app/${w.toLowerCase()}`, w]),
  ])
  expect(html.match(/<span class="signed"><small>made by<\/small> Alec Ondo<\/span>/g)).toHaveLength(1)
  expect(html.match(/aria-current="page"/g)).toHaveLength(1)
  expect(html).toMatch(/href="https:\/\/drawmaha.app\/benchmarks"[^>]*aria-current="page"/)
  expect(html).not.toMatch(BANNED)
})

test('the footer has three columns of links', () => {
  const html = renderToStaticMarkup(<Footer />)
  expect([...html.matchAll(/<h4>([^<]+)<\/h4>/g)].map((m) => m[1])).toEqual(['Product', 'Research', 'Resources'])
  for (const w of ['Range explorer', 'Releases', 'Learn', 'ML survey', 'GitHub']) expect(html).toContain(w)
  expect(html).not.toMatch(BANNED)
})

// The bar's strand is drawn by `/drift.js`, which the page loads; the chrome's markup holds only its empty element,
// so a page without the script is the same bar without the strand.
test('the bar holds an empty element for its strand and one rule for the current item, and draws nothing itself', () => {
  const html = renderToStaticMarkup(<TopBar here="home" />)
  expect(html).toContain('<span class="drift" aria-hidden="true"></span>')
  expect(html.match(/<i class="navrule" aria-hidden="true"><\/i>/g)).toHaveLength(1)
  expect(html).toContain('<header class="top" id="bar">')
  expect(html + renderToStaticMarkup(<Footer />)).not.toContain('<canvas')
})

// Three addresses that are easy to confuse: /research is the research section
// and /mini-drawmaha the one write-up; /solver is the mini-drawmaha solver and
// /explorer the range explorer.
test('the footer names the write-up and the explorer at their own addresses', () => {
  expect(renderToStaticMarkup(<TopBar here="research" />)).toContain(
    '<a class="navbtn" href="https://drawmaha.app/research" aria-current="page">Research</a>',
  )
  expect(renderToStaticMarkup(<Footer />)).toContain('<a href="https://drawmaha.app/mini-drawmaha">Mini-drawmaha, solved</a>')
  expect(renderToStaticMarkup(<Footer />)).toContain('<a href="https://drawmaha.app/explorer">Range explorer</a>')
})
