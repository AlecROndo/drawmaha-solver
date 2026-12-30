/**
 * What this app needs from Vite: the strategy exports served from solver-viz's folder while developing, the
 * research content read from the site's own file, and each page's stylesheets kept in the order it lists them.
 */
import { createReadStream, existsSync, readFileSync, statSync } from 'node:fs'
import { extname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import type { Connect, Plugin } from 'vite'

const WEB = fileURLToPath(new URL('../..', import.meta.url))
const EXPORTS = join(WEB, 'solver-viz/public')
const CONTENT_MAP = join(WEB, 'research-studies/content-map.js')

/**
 * Answers /explorer/mini*\/ the way the deployed site does, from solver-viz's public folder. The .gz files go
 * out as plain bytes: Vite's own file server would add "Content-Encoding: gzip", the browser would unzip them,
 * and the loader, which unzips them itself, would refuse them.
 */
const serveExports: Connect.NextHandleFunction = (req, res, next) => {
  const path = decodeURIComponent((req.url ?? '').split('?')[0])
  if (!path.startsWith('/explorer/mini')) return next()
  const file = join(EXPORTS, path.slice('/explorer/'.length))
  if (!file.startsWith(EXPORTS) || !existsSync(file) || !statSync(file).isFile()) {
    res.statusCode = 404
    return void res.end('not a strategy file')
  }
  res.setHeader('Content-Type', extname(file) === '.json' ? 'application/json' : 'application/octet-stream')
  createReadStream(file).pipe(res)
}

/** The strategy exports for `npm run dev` and `npm run preview`. The build copies nothing: the site has one copy, the explorer's. */
export function strategyExports(): Plugin {
  return {
    name: 'strategy-exports',
    configureServer(s) { s.middlewares.use(serveExports) },
    configurePreviewServer(s) { s.middlewares.use(serveExports) },
  }
}

/**
 * Makes `virtual:content-map` the research content. `content-map.js` keeps its object as strict JSON
 * between two marker comments, so it is read without running it; editing it reloads the page.
 */
export function contentMap(): Plugin {
  const id = '\0content-map'
  return {
    name: 'content-map',
    resolveId: (source) => (source === 'virtual:content-map' ? id : undefined),
    load(asked) {
      if (asked !== id) return
      this.addWatchFile(CONTENT_MAP)
      const m = /\/\* content-map:begin \*\/([\s\S]*?)\/\* content-map:end \*\//.exec(readFileSync(CONTENT_MAP, 'utf8'))
      if (!m) throw new Error(`${CONTENT_MAP} has lost its content-map markers`)
      return `export default ${JSON.stringify(JSON.parse(m[1]))}`
    },
  }
}

/**
 * Keeps each built page's stylesheets in the order its HTML lists them. Left alone, Vite moves a file
 * shared by several pages after the page's own, so shared rules win and the built layout breaks while
 * the dev server looks right. Each page's links become one inline sheet of ordered imports.
 */
export function keepStyleOrder(): Plugin {
  return {
    name: 'keep-style-order',
    apply: 'build',
    transformIndexHtml: {
      order: 'pre',
      handler(html) {
        const link = /[ \t]*<link rel="stylesheet" href="(\/src\/[^"]+\.css)"\s*\/?>\n?/g
        const files = [...html.matchAll(link)].map((m) => m[1])
        let first = true
        return html.replace(link, () => {
          if (!first) return ''
          first = false
          return `<style>\n${files.map((f) => `@import "${f}";`).join('\n')}\n</style>\n`
        })
      },
    },
  }
}
