import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'

import { WriteUp } from './WriteUp'

const html = renderToStaticMarkup(<WriteUp />)

/** One figure's markup, by its number. */
const figure = (n: number) => html.split(`id="fig-${n}"`)[1]?.split('</figure>')[0] ?? ''

describe('the write-up', () => {
  it('draws all seventeen figures, each with its number, a finding and a source', () => {
    for (let n = 1; n <= 17; n++) {
      expect(figure(n), `figure ${n}`).toContain(`Figure <b>${n}</b>`)
      expect(figure(n)).toMatch(/class="finding">[^<]/)
      expect(figure(n)).toMatch(/class="src">[^<]/)
      expect(figure(n)).toMatch(/class="c-title"/)
    }
    expect(html).not.toContain('id="fig-18"')
  })

  it('links every rail entry and every chapter mention to an id on the page', () => {
    const targets = [...html.matchAll(/href="#((?:ch-|methods|fig-|top)[\w-]*)"/g)].map((m) => m[1])
    expect(targets.length).toBeGreaterThan(12)
    for (const id of targets) expect(html, id).toContain(`id="${id}"`)
  })

  it('opens Learn and Play from the rail by hash, so a hand in progress is kept', () => {
    expect(html).toContain('href="#learn"')
    expect(html).toContain('href="#play"')
  })

  it('says which way is better on every chart of exploitability', () => {
    const titles = [...html.matchAll(/class="c-title">(.*?)<\/p>/g)].map((m) => m[1])
    for (const t of titles.filter((t) => /<b>(exploitability|price|leak)/.test(t))) expect(t).toContain('lower is better ↓')
  })

  it('opens on the three results, read from the grade files', () => {
    const strip = html.split('class="three"')[1].split('</section>')[0]
    expect(strip).toContain('6.1')
    expect(strip).toContain('4×')
    expect(strip).toContain('6.8')
  })
})
