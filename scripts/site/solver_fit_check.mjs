/**
 * Check that the range explorer fits the window, in a real browser.
 *
 *     bash scripts/site/vercel_build.sh          # build public/
 *     uv run python scripts/site/serve_site.py   # http://localhost:4321
 *     node scripts/site/solver_fit_check.mjs     # in a second terminal
 *
 * `/solver` promises that the whole tool is on screen and the window does
 * not scroll (`web/solver-viz/src/ui/fit/Shell.tsx`). No unit test can hold
 * that: it is a fact about layout, in a browser, at a window size. This
 * opens the page in headless Chrome at each size in `SIZES`, drives it to
 * each state in `STATES` (both games; a betting decision, a draw, a pinned
 * region with a hand built, range vs range, each of the two sheets open),
 * and fails if
 *
 * - a press that should reach the state finds nothing to press (a button
 *   that was relabelled fails the case by name; it is never skipped), or
 * - the document is taller than the window (the page scrolls), or
 * - a panel or a sheet the state should draw is missing (what is not there
 *   cannot leave the window, so absence must fail on its own), or
 * - the matrix switches between dense and not while nothing is pressed (the
 *   page measures a row to decide `dense`; the two must not chase each
 *   other), or
 * - a panel's box, or an open sheet's, leaves the window, or
 * - something inside a panel is cut off: it reaches past its panel's box, or
 *   past an ancestor that clips. What scrolls inside its own box by design
 *   (the ledger, the hand so far, an open sheet) is held to its box and not
 *   to its content, and a card's pip, cropped by its card on purpose, is
 *   skipped.
 *
 * It speaks the Chrome DevTools Protocol over Node's own WebSocket, so it
 * needs Node 22 or later, a Chrome or Chromium, and no package: CI runs no
 * tests and the default suites install no browser, so this is run by hand
 * after a change to the page's layout. `--url` names another origin's
 * `/solver/`, `--chrome` another binary (or set `CHROME`), `--shots <dir>`
 * also saves a PNG per case, and `--sizes 1440x700,1440x760` checks those
 * windows instead of `SIZES`, for the heights in between (what decides
 * whether the matrix is drawn dense is a row's height, which moves with
 * every px of the window's). Exits 1 if any case fails.
 */

import { spawn } from 'node:child_process'
import { existsSync, mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { parseArgs } from 'node:util'

// ---------------------------------------------------------------- the cases

/** Window sizes, CSS px: the smallest the page locks at, two laptops, a desktop. */
const SIZES = [
  [1180, 680],
  [1280, 720],
  [1440, 900],
  [1920, 1080],
]

/** Mini-drawmaha played to a round-2 decision facing a bet: seven columns, both halves scored, the plane drawn. */
const TO_ROUND_2 = ['play bet', 'play call', 'play stand pat', 'play throw one', 'choose board card 2', '6♣', 'play bet']

const FIGURES = ['hand', 'deck', 'main', 'spot', 'ribbon', 'plane', 'ledger']
const NO_FIGURES = ['hand', 'deck', 'main', 'spot']

/**
 * One state of the page: the hash it opens at, the presses that reach it (a
 * button's aria-label prefix or its exact text, or `css:<selector>`), the
 * panels it must draw, and the sheets it must have open (`panes`, the one
 * map per action the mix bar opens over the matrix; `about`, the bar's).
 */
const STATES = [
  { name: 'mini · round 1', hash: '#mini/range/tabular', press: [], panels: FIGURES },
  { name: 'mini · round 2', hash: '#mini/range/tabular', press: TO_ROUND_2, panels: FIGURES },
  { name: 'mini · draw', hash: '#mini/range/tabular', press: ['play bet', 'play call'], panels: NO_FIGURES },
  {
    name: 'mini · pinned, hand built',
    hash: '#mini/range/tabular',
    press: [...TO_ROUND_2, 'css:.grid2 .cell:not(.empty)', "css:.dcard[aria-label='6♦']", "css:.dcard[aria-label='5♦']", "css:.dcard[aria-label='3♥']"],
    panels: FIGURES,
  },
  { name: 'mini · range vs range', hash: '#mini/versus/tabular', press: TO_ROUND_2, panels: NO_FIGURES },
  { name: 'mini · one map per action open', hash: '#mini/range/tabular', press: [...TO_ROUND_2, 'the whole range'], panels: FIGURES, sheets: ['panes'] },
  { name: 'full · flop', hash: '#full/range', press: [], panels: FIGURES },
  { name: 'full · About open', hash: '#full/range', press: ['About'], panels: FIGURES, sheets: ['about'] },
  { name: 'full · pinned, filtered, a card held', hash: '#full/range', press: ['css:.grid2 .cell:not(.empty)', 'css:.grid2 .ch.axbtn', "css:.dcard[aria-label='A♠']"], panels: FIGURES },
  { name: 'full · draw', hash: '#full/range', press: ['css:.score-steps li:nth-child(3) .act'], panels: NO_FIGURES },
  { name: 'full · range vs range', hash: '#full/versus', press: [], panels: NO_FIGURES },
]

// ------------------------------------------------- what runs inside the page

/**
 * Runs in the page. `label`: a button's aria-label prefix or exact text, or
 * `css:<selector>`. Returns whether something was pressed.
 */
function pressInPage(label) {
  const el = label.startsWith('css:')
    ? document.querySelector(label.slice(4))
    : [...document.querySelectorAll('button')].find((b) => (b.getAttribute('aria-label') ?? '').startsWith(label) || b.textContent.trim() === label)
  if (!el) return false
  el.click()
  return true
}

/** Runs in the page. Whether the tool has finished loading and computing, so its layout is the one to measure. */
function readyInPage() {
  const busy = /Loading|Computing/.test(document.querySelector('.rx-status')?.textContent ?? '')
  return !busy && document.querySelector('.fit-stage :is(.grid2, .drawb, .vs)') !== null && document.fonts.status === 'loaded'
}

/**
 * Runs in the page. Watches the matrix for 400 ms while nothing is pressed
 * and returns how many times its class changed, which is how many times it
 * switched between dense and not. The page decides `dense` from a row's
 * measured height; if drawing dense ever changed that height, the two would
 * chase each other on every frame, and this is where it would show. 0 with
 * no matrix on screen.
 */
function flickerInPage() {
  const grid = document.querySelector('.fit-stage .grid2')
  if (!grid) return 0
  return new Promise((resolve) => {
    let flips = 0
    const seen = new MutationObserver(() => {
      flips += 1
    })
    seen.observe(grid, { attributes: true, attributeFilter: ['class'] })
    setTimeout(() => {
      seen.disconnect()
      resolve(flips)
    }, 400)
  })
}

/**
 * Runs in the page. Returns what the checks read: whether the document
 * scrolls; per panel whether its box leaves the window and by how many px
 * its content is cut off (with the worst offender's class and text); and
 * per open sheet whether its box leaves the window, or, for the panes,
 * the stage it opens over.
 */
function measureInPage() {
  const root = document.documentElement
  const outside = (box, frame) => box.top < frame.top - 1 || box.left < frame.left - 1 || box.bottom > frame.bottom + 1 || box.right > frame.right + 1
  const page = { top: 0, left: 0, bottom: innerHeight, right: innerWidth }
  const sheets = []
  const panes = document.querySelector('.fit-stage .sheet')
  if (panes) {
    const box = panes.getBoundingClientRect()
    sheets.push({ name: 'panes', off: outside(box, page) || outside(box, panes.closest('.fit-stage').getBoundingClientRect()) })
  }
  const about = document.querySelector('.fit-about')
  if (about) sheets.push({ name: 'about', off: outside(about.getBoundingClientRect(), page) })
  const panels = [...document.querySelectorAll('[data-panel]')].map((panel) => {
    const box = panel.getBoundingClientRect()
    let cut = 0
    let worst = ''
    for (const el of panel.querySelectorAll('*')) {
      if (el.closest('.fit-body.scroll, .sheet, .fan')) continue
      if (el.tagName === 'I' && el.closest('.cardface')) continue
      const r = el.getBoundingClientRect()
      if (r.width === 0 || r.height === 0) continue
      let over = Math.max(r.bottom - box.bottom, r.right - box.right)
      for (let a = el.parentElement; a && a !== panel.parentElement; a = a.parentElement) {
        const style = getComputedStyle(a)
        if (style.overflowX !== 'hidden' && style.overflowY !== 'hidden') continue
        const clip = a.getBoundingClientRect()
        over = Math.max(over, r.bottom - clip.bottom, r.right - clip.right)
      }
      if (over > 1.5 && over > cut) {
        cut = Math.round(over)
        worst = `${typeof el.className === 'string' ? el.className : el.tagName} "${(el.textContent ?? '').trim().slice(0, 24)}"`
      }
    }
    return { name: panel.getAttribute('data-panel'), off: box.bottom > innerHeight + 1 || box.right > innerWidth + 1, cut, worst }
  })
  return { scrolls: root.scrollHeight > innerHeight + 1 || root.scrollWidth > innerWidth + 1, panels, sheets }
}

// ------------------------------------------------------------- the browser

/** The first Chrome this machine has: `--chrome`, `$CHROME`, then the usual places. */
function chromePath(asked) {
  const tries = [
    asked,
    process.env.CHROME,
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/Applications/Chromium.app/Contents/MacOS/Chromium',
    '/usr/bin/google-chrome',
    '/usr/bin/chromium',
    '/usr/bin/chromium-browser',
  ].filter(Boolean)
  const found = tries.find((p) => existsSync(p))
  if (!found) throw new Error(`no Chrome found (tried ${tries.join(', ')}); pass --chrome or set CHROME`)
  return found
}

/**
 * `binary`: the Chrome to run. Starts it headless on a free debugging port
 * with a throwaway profile. Returns the DevTools WebSocket URL it printed
 * and `close`, which stops it and removes the profile.
 */
async function launch(binary) {
  const profile = mkdtempSync(join(tmpdir(), 'solver-fit-'))
  const child = spawn(binary, ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${profile}`, '--no-first-run', '--hide-scrollbars', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] })
  const url = await new Promise((resolve, reject) => {
    let seen = ''
    const timer = setTimeout(() => reject(new Error(`Chrome did not report a DevTools port within 20 s:\n${seen}`)), 20_000)
    child.stderr.on('data', (chunk) => {
      seen += chunk
      const m = seen.match(/DevTools listening on (ws:\/\/\S+)/)
      if (m) {
        clearTimeout(timer)
        resolve(m[1])
      }
    })
    child.on('exit', (code) => reject(new Error(`Chrome exited with ${code} before it was ready:\n${seen}`)))
  })
  // Chrome is still writing its profile as it dies: wait for the exit, then remove with retries.
  const close = async () => {
    const gone = new Promise((resolve) => child.once('exit', resolve))
    child.kill()
    await gone
    rmSync(profile, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 })
  }
  return { url, close }
}

/**
 * `wsUrl`: a DevTools endpoint. Returns `send(method, params, sessionId)`,
 * which resolves with the command's result or rejects with its error, over
 * one WebSocket. The protocol's events are not needed here and are dropped.
 */
async function connect(wsUrl) {
  const ws = new WebSocket(wsUrl)
  await new Promise((resolve, reject) => {
    ws.addEventListener('open', resolve, { once: true })
    ws.addEventListener('error', () => reject(new Error(`could not connect to ${wsUrl}`)), { once: true })
  })
  let next = 0
  const waiting = new Map()
  ws.addEventListener('message', (event) => {
    const msg = JSON.parse(event.data)
    const pending = waiting.get(msg.id)
    if (!pending) return
    waiting.delete(msg.id)
    if (msg.error) pending.reject(new Error(`${pending.method}: ${msg.error.message}`))
    else pending.resolve(msg.result)
  })
  return (method, params = {}, sessionId) =>
    new Promise((resolve, reject) => {
      const id = ++next
      waiting.set(id, { resolve, reject, method })
      ws.send(JSON.stringify({ id, method, params, sessionId }))
    })
}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

/**
 * `send`, `session`: the connection and the page's session; `fn`: a function
 * defined in this file; `args`: its JSON-able arguments. Runs it in the
 * page and returns what it returned, or what its promise resolved to.
 */
async function inPage(send, session, fn, ...args) {
  const { result, exceptionDetails } = await send('Runtime.evaluate', { expression: `(${fn})(...${JSON.stringify(args)})`, returnByValue: true, awaitPromise: true }, session)
  if (exceptionDetails) throw new Error(`${fn.name} threw in the page: ${exceptionDetails.exception?.description ?? exceptionDetails.text}`)
  return result.value
}

/** Polls `readyInPage` until it holds; throws after `ms`, naming the case, because a page that never settles has no layout to grade. */
async function settle(send, session, what, ms = 20_000) {
  const until = Date.now() + ms
  while (Date.now() < until) {
    if (await inPage(send, session, readyInPage).catch(() => false)) return
    await sleep(100)
  }
  throw new Error(`${what}: the page did not finish loading within ${ms / 1000} s`)
}

// ------------------------------------------------------------------ the run

/**
 * `send`, `session`: the page; `base`: the `/solver/` URL; `size`, `state`:
 * the case; `shots`: a directory for a PNG, or undefined.
 * Opens the page at that size, presses its way to the state and measures.
 * Returns the case's failures as sentences, empty when it fits.
 */
async function check(send, session, base, [width, height], state, shots) {
  const what = `${state.name} at ${width}×${height}`
  await send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile: false }, session)
  // A hash change alone does not reload, so leave the page first: every case starts from a fresh mount.
  await send('Page.navigate', { url: 'about:blank' }, session)
  await send('Page.navigate', { url: `${base}${state.hash}` }, session)
  await settle(send, session, what)
  for (const label of state.press) {
    if (!(await inPage(send, session, pressInPage, label))) return [`nothing to press for "${label}"`]
    await sleep(250)
  }
  // A press that owes a board card leaves no decision on screen until the next press, so settle only at the end.
  await settle(send, session, what)
  // Doubles as the wait for the last press's layout: the measurement below is taken after 400 quiet ms.
  const flips = await inPage(send, session, flickerInPage)

  const seen = await inPage(send, session, measureInPage)
  if (shots) {
    const { data } = await send('Page.captureScreenshot', { format: 'png' }, session)
    writeFileSync(join(shots, `${state.name.replace(/[^a-z0-9]+/gi, '-')}-${width}x${height}.png`), Buffer.from(data, 'base64'))
  }

  const failures = []
  if (flips) failures.push(`the matrix switched between dense and not ${flips} times while nothing was pressed`)
  if (seen.scrolls) failures.push('the page scrolls')
  const drawn = new Set(seen.panels.map((p) => p.name))
  for (const name of state.panels) if (!drawn.has(name)) failures.push(`the ${name} panel is missing`)
  for (const p of seen.panels) {
    if (p.off) failures.push(`the ${p.name} panel leaves the window`)
    if (p.cut) failures.push(`the ${p.name} panel cuts off ${p.cut} px of ${p.worst}`)
  }
  const open = new Map(seen.sheets.map((s) => [s.name, s]))
  for (const name of state.sheets ?? []) {
    if (!open.has(name)) failures.push(`the ${name} sheet is not open`)
    else if (open.get(name).off) failures.push(`the ${name} sheet leaves ${name === 'panes' ? 'the stage it opens over' : 'the window'}`)
  }
  return failures
}

/** `text`: `--sizes`' value, `1440x700,1440x760`. Returns the windows it names, and throws on anything that is not two whole numbers. */
function parseSizes(text) {
  return text.split(',').map((one) => {
    const m = one.trim().match(/^(\d+)x(\d+)$/)
    if (!m) throw new Error(`--sizes takes WIDTHxHEIGHT, comma-separated; "${one}" is not one`)
    return [Number(m[1]), Number(m[2])]
  })
}

const { values: args } = parseArgs({
  options: { url: { type: 'string', default: 'http://localhost:4321/solver/' }, chrome: { type: 'string' }, shots: { type: 'string' }, sizes: { type: 'string' } },
})
if (typeof WebSocket === 'undefined') throw new Error('this needs Node 22 or later (a global WebSocket)')
if (args.shots) mkdirSync(args.shots, { recursive: true })
const sizes = args.sizes ? parseSizes(args.sizes) : SIZES

const browser = await launch(chromePath(args.chrome))
let failed = 0
try {
  const send = await connect(browser.url)
  const { targetId } = await send('Target.createTarget', { url: 'about:blank' })
  const { sessionId } = await send('Target.attachToTarget', { targetId, flatten: true })
  await send('Page.enable', {}, sessionId)
  for (const state of STATES) {
    for (const size of sizes) {
      const failures = await check(send, sessionId, args.url, size, state, args.shots).catch((e) => [e.message])
      if (failures.length) failed += 1
      console.log(`${failures.length ? 'FAIL' : 'ok  '}  ${state.name} · ${size[0]}×${size[1]}${failures.length ? `\n        ${failures.join('\n        ')}` : ''}`)
    }
  }
} finally {
  await browser.close()
}
console.log(failed ? `\n${failed} of ${STATES.length * sizes.length} cases do not fit.` : `\nAll ${STATES.length * sizes.length} cases fit the window.`)
process.exit(failed ? 1 : 0)
