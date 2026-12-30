import { readFileSync, readdirSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { expect, it } from 'vitest'

it('core touches no page: no document, window, styles or elements', () => {
  const core = fileURLToPath(new URL('.', import.meta.url))
  const files = readdirSync(core, { recursive: true }).map(String).filter((f) => f.endsWith('.ts') && !f.endsWith('.test.ts'))
  expect(files.length).toBeGreaterThan(8)
  for (const f of files) {
    const code = readFileSync(core + f, 'utf8').replace(/\/\*[\s\S]*?\*\/|\/\/.*/g, '')
    expect(code, f).not.toMatch(/\b(document|window|HTMLElement|localStorage)\b|\.css['"]/)
  }
})
