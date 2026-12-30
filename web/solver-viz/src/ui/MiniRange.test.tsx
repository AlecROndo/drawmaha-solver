/**
 * `MiniRange` draws mini-drawmaha as the one-window shell. Rendered to static
 * markup, so this is the view as it mounts, before any export has loaded.
 */

import { renderToStaticMarkup } from 'react-dom/server'
import { expect, it } from 'vitest'
import { MiniRange } from './MiniRange'

it('MiniRange is the one-window shell with its panels named', () => {
  const html = renderToStaticMarkup(<MiniRange tab="range" strategy="tabular" />)
  expect(html).toMatch(/class="rx rx-fit"/)
  for (const panel of ['hand', 'deck', 'main', 'spot']) expect(html).toContain(`data-panel="${panel}"`)
})
