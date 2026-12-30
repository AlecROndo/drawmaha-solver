import { defineConfig } from 'vitest/config'
import { contentMap, keepStyleOrder, strategyExports } from './build/plugins.ts'

export default defineConfig({
  // Three pages at the site's root: index.html at /, the other two rewritten to in /vercel.json.
  appType: 'mpa',
  publicDir: false,
  plugins: [strategyExports(), contentMap(), keepStyleOrder()],
  // The hand's rules and the strategy reader are solver-viz's own modules, imported from their source.
  server: { fs: { allow: ['..'] } },
  // The pages share the root of public/ with the static pages, so their bundles get a folder of their own.
  build: { assetsDir: 'main', rolldownOptions: { input: ['index.html', 'solver.html', 'research.html'] } },
  worker: { format: 'es' },
})
