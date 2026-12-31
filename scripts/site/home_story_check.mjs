/**
 * Check the homepage's scroll story, its keyboard path and what it does when its figure cannot run, in a real browser.
 *
 *     bash scripts/site/vercel_build.sh          # build public/
 *     uv run python scripts/site/serve_site.py   # http://localhost:4321
 *     node scripts/site/home_story_check.mjs     # in a second terminal, about 70 s
 *
 * The page (`web/main-viz/index.html`, `src/home.ts`, `src/motion/`) tells six steps as the reader scrolls. This fails if
 *
 * - the caption column is ever empty or two captions touch, a step's caption is not whole at its middle, or the figure's
 *   training step moves while the scroll is inside a step's rest;
 * - Tab from the top never reaches "Open the research", or reaching it leaves it out of sight;
 * - reduced motion switched on while the page is open leaves the figure moving, stops the scroll from setting its
 *   moment, or switching it off again does not restart it;
 * - with the strategy files unreachable, no Worker, a Worker that crashes, or no script at all, the page still
 *   claims a network "has just trained", keeps any part of the figure, runs to several empty screens, or throws.
 *
 * `--url` names another origin's homepage and `--chrome` another binary. Exits 1 if anything fails.
 */

import { parseArgs } from 'node:util'
import { chromePath, connect, inPage, launch, sleep } from './chrome.mjs'

/** Runs in the page. `p`: a place on the scroll story, 0 to 1. Jumps there. */
function scrollToInPage(p) {
  const track = document.querySelector('#track')
  scrollTo(0, track.offsetTop + (track.offsetHeight - innerHeight) * p)
}

/** Runs in the page. `ms`: how long one steady scroll from top to bottom takes. Returns the faintest the clearest caption ever was, and how many frames had two visible captions overlapping. */
function sweepInPage(ms) {
  return new Promise((resolve) => {
    const track = document.querySelector('#track'), caps = [...document.querySelectorAll('.cap')], span = track.offsetHeight - innerHeight
    const start = performance.now()
    let faintest = 1, touching = 0, frames = 0
    const step = (now) => {
      const f = Math.min(1, (now - start) / ms)
      scrollTo(0, span * f)
      const seen = caps.map((c) => ({ o: Number(getComputedStyle(c).opacity), r: c.getBoundingClientRect() })).filter((c) => c.o > 0.02)
      faintest = Math.min(faintest, Math.max(0, ...seen.map((c) => c.o))); frames += 1
      if (seen.some((a, i) => seen.some((b, j) => j > i && a.r.left < b.r.right && b.r.left < a.r.right && a.r.top < b.r.bottom && b.r.top < a.r.bottom))) touching += 1
      if (f < 1) requestAnimationFrame(step); else resolve({ faintest, touching, frames })
    }
    requestAnimationFrame(step)
  })
}

/** Runs in the page. Returns what a reader can tell of the page's state: captions' opacities, the meter's step, the figure's clock, and what is left of the figure. */
function lookInPage() {
  const shown = (el) => !!el && getComputedStyle(el).display !== 'none' && Number(getComputedStyle(el).opacity) > 0.5 && el.getClientRects().length > 0
  const text = [...document.querySelectorAll('.cap p, .cap h1, .cap h2, .cap li, .foot')].filter((el) => shown(el) && shown(el.closest('.cap') ?? el)).map((el) => el.textContent.trim()).join(' | ')
  const meter = document.querySelector('.gf-meter')?.textContent ?? ''
  return {
    caps: [...document.querySelectorAll('.cap')].map((c) => Number(getComputedStyle(c).opacity)),
    step: Number((meter.match(/step ([\d,]+)/)?.[1] ?? '-1').replace(/,/g, '')),
    clock: window.figure?.landing ? (document.querySelector('.gf-canvas') ? window.figure.landing().clock : -1) : -1,
    figureParts: document.querySelectorAll('.gf-canvas, .gf-labels, .gf-layer, .gf-out, .gf-tool').length,
    off: document.documentElement.classList.contains('no-figure'),
    grades: document.querySelectorAll('#grades .g-num').length,
    screens: document.documentElement.scrollHeight / innerHeight,
    text,
    focus: document.activeElement?.textContent?.trim() ?? '',
    focusInView: (() => { const r = document.activeElement?.getBoundingClientRect(); return !!r && r.top >= 0 && r.bottom <= innerHeight })(),
  }
}

const { values: args } = parseArgs({ options: { url: { type: 'string', default: 'http://localhost:4321/' }, chrome: { type: 'string' } } })
const browser = await launch(chromePath(args.chrome))
let failed = 0, cases = 0
/** `name`: the case; `failures`: what is wrong, as sentences. Prints the verdict. */
const report = (name, failures) => {
  cases += 1
  if (failures.length) failed += 1
  console.log(`${failures.length ? 'FAIL' : 'ok  '}  ${name}${failures.map((f) => `\n        ${f}`).join('')}`)
}
try {
  const thrown = []
  const send = await connect(browser.url, (method, params) => { if (method === 'Runtime.exceptionThrown') thrown.push(params.exceptionDetails.exception?.description ?? params.exceptionDetails.text) })

  /** `prepare(sessionId)`: what to set before the page loads. Opens the homepage in a new tab at 1440 × 900 and returns its session once the figure has had time to train. */
  const open = async (prepare = async () => {}) => {
    const { targetId } = await send('Target.createTarget', { url: 'about:blank' })
    const { sessionId } = await send('Target.attachToTarget', { targetId, flatten: true })
    await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false }, sessionId)
    await send('Runtime.enable', {}, sessionId)
    await send('Page.enable', {}, sessionId)
    await prepare(sessionId)
    thrown.length = 0
    await send('Page.navigate', { url: args.url }, sessionId)
    await sleep(6000)
    return sessionId
  }
  const look = (session) => inPage(send, session, lookInPage)

  // ---- the story ----
  let page = await open()
  {
    const failures = []
    for (let k = 0; k <= 5; k++) {
      const steps = []
      for (const d of [-0.15, 0, 0.15]) {
        if (k + d < 0 || k + d > 5) continue
        await inPage(send, page, scrollToInPage, (k + d) / 5)
        await sleep(2000) // the story plays to the step the scroll chose: let it arrive
        const now = await look(page)
        steps.push(now.step)
        if (d === 0 && !(now.caps[k] > 0.99 && now.caps.every((o, i) => i === k || o < 0.01))) failures.push(`at the middle of step ${k} the captions' opacities are ${now.caps.map((o) => o.toFixed(2)).join(' ')}`)
      }
      if (new Set(steps).size !== 1) failures.push(`inside step ${k}'s rest the figure's training step moved: ${steps.join(', ')}`)
    }
    const sweep = await inPage(send, page, sweepInPage, 9000)
    if (!(sweep.faintest > 0.55)) failures.push(`during a steady scroll the clearest caption fell to ${sweep.faintest.toFixed(2)} opacity`)
    if (sweep.touching) failures.push(`two captions overlapped in ${sweep.touching} of ${sweep.frames} frames`)
    report('six steps, always a caption to read, a rest in each', failures)
  }

  // ---- the keyboard ----
  {
    const failures = []
    await inPage(send, page, scrollToInPage, 0)
    await sleep(500)
    let now = await look(page), presses = 0
    while (now.focus !== 'Open the research' && presses < 30) {
      for (const type of ['keyDown', 'keyUp']) await send('Input.dispatchKeyEvent', { type, key: 'Tab', code: 'Tab', windowsVirtualKeyCode: 9 }, page)
      presses += 1
      now = await look(page)
    }
    await sleep(1500)
    now = await look(page)
    if (now.focus !== 'Open the research') failures.push(`${presses} presses of Tab from the top never reached "Open the research" (focus is on "${now.focus}")`)
    else if (!(now.caps[5] > 0.99) || !now.focusInView) failures.push(`"Open the research" has the focus but cannot be seen (its caption's opacity is ${now.caps[5]?.toFixed(2)}, in view: ${now.focusInView})`)
    report('Tab reaches "Open the research" and brings its step into view', failures)
  }

  // ---- reduced motion, switched while the page is open ----
  {
    const failures = []
    const reduce = (on) => send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: on ? 'reduce' : '' }] }, page)
    await inPage(send, page, scrollToInPage, 1)
    await sleep(1200)
    const a = await look(page); await sleep(500); const b = await look(page)
    if (!(b.clock > a.clock)) failures.push('the figure was not moving to begin with')
    await reduce(true)
    await sleep(600)
    const c = await look(page); await sleep(700); const d = await look(page)
    if (d.clock !== c.clock) failures.push(`with reduced motion switched on the figure kept moving (${(d.clock - c.clock).toFixed(2)} s of its clock in 0.7 s)`)
    await inPage(send, page, scrollToInPage, 0.2)
    await sleep(600)
    const e = await look(page)
    if (e.step !== 0 || !(e.caps[1] > 0.99)) failures.push(`under reduced motion the scroll no longer sets the moment (step ${e.step} and caption opacities ${e.caps.map((o) => o.toFixed(2)).join(' ')} at step 0's place)`)
    await reduce(false)
    await sleep(600)
    const f = await look(page); await sleep(500); const g = await look(page)
    if (!(g.clock > f.clock)) failures.push('with reduced motion switched off again the figure stayed still')
    report('reduced motion switched while the page is open is obeyed, both ways', failures)
  }

  // ---- the figure cannot run ----
  /** `now`: what the page shows; `grades`: how many grades it should still print. Returns what is wrong with a page whose figure did not start. */
  const judgeOff = (now, grades) => {
    const failures = []
    if (now.figureParts) failures.push(`${now.figureParts} parts of the figure are still in the page`)
    if (/has just trained|Scroll to rewind|That was a/.test(now.text)) failures.push(`the page still describes a demonstration that ran: "${now.text}"`)
    if (!/could not start/.test(now.text)) failures.push(`the page does not say the demonstration did not start: "${now.text}"`)
    if (now.screens > 2.2) failures.push(`the page is ${now.screens.toFixed(1)} screens tall with no story to tell`)
    if (now.grades !== grades) failures.push(`${now.grades} grades are printed, not ${grades}`)
    if (thrown.length) failures.push(`uncaught: ${thrown.join('; ')}`)
    return failures
  }
  const noWorker = 'delete window.Worker'
  const crashingWorker = `window.Worker = class { constructor() { this.onerror = null } postMessage() { setTimeout(() => this.onerror?.({ message: 'the worker crashed (test)', preventDefault() {} }), 300) } terminate() {} }`
  for (const [name, prepare, grades] of [
    ['the strategy files cannot be fetched', async (s) => { await send('Network.enable', {}, s); await send('Network.setBlockedURLs', { urls: ['*/explorer/mini*'] }, s) }, 0],
    ['the browser has no Worker', (s) => send('Page.addScriptToEvaluateOnNewDocument', { source: noWorker }, s), 3],
    ['the Worker starts and then crashes', (s) => send('Page.addScriptToEvaluateOnNewDocument', { source: crashingWorker }, s), 3],
  ]) {
    page = await open(prepare)
    const now = await look(page)
    const failures = judgeOff(now, grades)
    if (!now.off) failures.push('the page was not told the figure failed')
    if (grades === 0 && !/could not be loaded/.test(now.text)) failures.push(`the grades are missing and nothing says so: "${now.text}"`)
    report(`${name}: an honest page without the figure`, failures)
  }
  page = await open((s) => send('Emulation.setScriptExecutionDisabled', { value: true }, s))
  await send('Emulation.setScriptExecutionDisabled', { value: false }, page)
  report('no script at all: the opening words and where to read on, not white screens', judgeOff(await look(page), 0))
} finally {
  await browser.close()
}
console.log(failed ? `\n${failed} of ${cases} cases fail.` : `\nAll ${cases} cases hold.`)
process.exit(failed ? 1 : 0)
