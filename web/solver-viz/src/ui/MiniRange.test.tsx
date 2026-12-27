/**
 * `MiniRange` is one tool drawn two ways, and which way is the caller's one
 * word: `/solver` passes `fit` and gets the one-window shell; `/rung3`'s
 * Learn tab passes nothing and must keep the three scrolling columns, with
 * the strategy's radio list, because it is a tab of a page that scrolls and
 * has no bar to hold the switch. Rendered to static markup, so this is the
 * view as it mounts, before any export has loaded: enough to tell the two
 * forms apart, which is all it is for.
 */

import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { MiniRange } from './MiniRange'

const props = { tab: 'range' as const, strategy: 'tabular' as const, onStrategy: () => undefined, base: '/solver/' }

describe('MiniRange', () => {
  it('without `fit` is the three scrolling columns, the strategy list and the foot paragraph', () => {
    const html = renderToStaticMarkup(<MiniRange {...props} />)
    for (const cls of ['rx-left', 'rx-centre', 'rx-right', 'rx-strats', 'rx-foot']) expect(html).toContain(cls)
    expect(html).not.toContain('rx-fit')
    expect(html).not.toContain('data-panel')
  })

  it('with `fit` is the one-window shell: named panels, no strategy list, no foot paragraph', () => {
    const html = renderToStaticMarkup(<MiniRange {...props} fit />)
    expect(html).toMatch(/class="rx rx-fit"/)
    for (const panel of ['hand', 'deck', 'main', 'spot']) expect(html).toContain(`data-panel="${panel}"`)
    for (const cls of ['rx-left', 'rx-right', 'rx-strats', 'rx-foot']) expect(html).not.toContain(cls)
  })
})
