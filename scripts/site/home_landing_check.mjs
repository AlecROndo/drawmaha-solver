/**
 * Check that what lands in the homepage's figure is what it prints, in a real browser.
 *
 *     bash scripts/site/vercel_build.sh          # build public/
 *     uv run python scripts/site/serve_site.py   # http://localhost:4321
 *     node scripts/site/home_landing_check.mjs   # in a second terminal, about 35 s
 *
 * The figure (`web/main-viz/src/motion/figure.ts`) lets grains fall to BET
 * and CHECK and prints the network's bet frequency under them. This swaps
 * the hand twice (bet to check, check to bet) and scrolls the run from step
 * 0 to trained, reading ten times a second the grains about to land (the
 * last quarter of the last leg), and fails if
 *
 * - an answer receives more grains than its printed share allows (below), or
 * - once a swap has washed through, the share of grains nearest BET is more
 *   than 15 points from the printed one, or
 * - any grain wears the other answer's colour.
 *
 * What a printed share allows. Each grain draws its answer once, so of the N
 * grains on the stretch an answer printed at p gets about pN, give or take
 * the noise of N independent draws, √(Np(1−p)); `SIGMAS` of those are
 * allowed. N counts the faded grains too: while the number moves, the grains
 * of the answer that lost fade at once and those of the answer that gained
 * are still on their way, so of the *visible* grains the loser can hold more
 * than p with nothing wrong. A grain takes a moment to fade, so p is the
 * most generous share printed in the last `FADE` seconds of the figure's own
 * clock, which a busy machine runs slower than the wall's; and p is printed
 * to a whole point, so the true share may be half a point above it.
 *
 * `--url` names another origin's homepage and `--chrome` another binary.
 * Exits 1 if anything fails.
 */

import { parseArgs } from 'node:util'
import { chromePath, connect, inPage, launch, sleep } from './chrome.mjs'

/** Standard deviations of a count allowed: four are passed by chance about once in 30,000 readings. */
const SIGMAS = 4
/** Seconds a grain takes to fade out of sight (time constant 0.25 s), with the printed number's own 0.1 s refresh. */
const FADE = 0.5

/** Runs in the page. `secs`: how long to watch. Returns the figure's landing counts ten times a second. */
function watchInPage(secs) {
  return new Promise((resolve) => {
    const seen = []
    const timer = setInterval(() => {
      seen.push(window.figure.landing())
      if (seen.length === secs * 10) {
        clearInterval(timer)
        resolve(seen)
      }
    }, 100)
  })
}

/** Runs in the page. Deals the next hand with the figure's own button. */
function nextHandInPage() {
  document.querySelector('.gf-tool').click()
}

/** Runs in the page. `from`, `to`: places on the scroll story, 0 to 1; `secs`: how long the steady scroll between them takes. */
function scrollInPage(from, to, secs) {
  const track = document.querySelector('#track')
  const span = track.offsetHeight - innerHeight
  const start = performance.now()
  const step = (now) => {
    const f = secs ? Math.min(1, (now - start) / 1000 / secs) : 1
    scrollTo(0, (from + (to - from) * f) * span)
    if (f < 1) requestAnimationFrame(step)
  }
  requestAnimationFrame(step)
}

/** `count`: grains seen at an answer; `printed`: its share; `n`: grains on the stretch. Returns how many are beyond the allowance, or 0. */
function beyond(count, printed, n) {
  const p = Math.min(1, printed + 0.005) // the most a share printed to a whole point can be
  return Math.max(0, count - (p * n + SIGMAS * Math.sqrt(n * p * (1 - p))))
}

/**
 * `seen`: `watchInPage`'s readings; `swapped`: whether one new hand was dealt
 * at the start. Returns what is wrong with them as sentences, empty when
 * what landed is what was printed.
 */
function judge(seen, swapped) {
  const failures = []
  let over = 0
  for (const now of seen) {
    const recent = seen.filter((s) => s.clock <= now.clock && s.clock >= now.clock - FADE).map((s) => s.printed)
    // the reading's own window has to be inside the watch, or the share before the change is not known
    if (now.clock - seen[0].clock < FADE) continue
    over = Math.max(over, beyond(now.bet, Math.max(...recent), now.stretch), beyond(now.check, 1 - Math.min(...recent), now.stretch))
  }
  if (over) failures.push(`an answer received ${over.toFixed(0)} grains more than its printed share allows`)
  if (swapped) {
    const settled = seen.slice(-15).filter((s) => s.bet + s.check >= 25)
    const gap = Math.max(...settled.map((s) => Math.abs(s.bet / (s.bet + s.check) - s.printed)))
    if (!(gap <= 0.15)) failures.push(`once the new hand was through, the landing share was ${(gap * 100).toFixed(0)} points from the printed one`)
  }
  const wrong = seen.reduce((sum, s) => sum + s.wrong, 0)
  if (wrong) failures.push(`${wrong} grains landed in the other answer's colour`)
  return failures
}

const { values: args } = parseArgs({ options: { url: { type: 'string', default: 'http://localhost:4321/' }, chrome: { type: 'string' } } })
const browser = await launch(chromePath(args.chrome))
let failed = 0
try {
  const send = await connect(browser.url)
  const { targetId } = await send('Target.createTarget', { url: 'about:blank' })
  const { sessionId } = await send('Target.attachToTarget', { targetId, flatten: true })
  await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 900, deviceScaleFactor: 2, mobile: false }, sessionId)
  await send('Page.navigate', { url: args.url }, sessionId)
  await sleep(9000) // the network trains, the run plays once, and the currents settle

  /** `name`: the case; `seen`: its readings; `more`: failures found besides. Prints the verdict and the counts behind it. */
  const report = (name, seen, swapped, more = []) => {
    const failures = [...more, ...judge(seen, swapped)]
    if (failures.length) failed += 1
    console.log(`${failures.length ? 'FAIL' : 'ok  '}  ${name}${failures.map((f) => `\n        ${f}`).join('')}`)
    if (failures.length) console.log(`        bet/check of all @ printed bet %: ${seen.map((s) => `${s.bet}/${s.check} of ${s.stretch} @ ${Math.round(s.printed * 100)}`).join(', ')}`)
  }

  for (const [name, side] of [['bet to check', 'check'], ['check to bet', 'bet']]) {
    await inPage(send, sessionId, nextHandInPage)
    const seen = await inPage(send, sessionId, watchInPage, 6)
    const { printed } = seen.at(-1)
    const leans = side === 'bet' ? printed >= 0.9 : printed <= 0.1
    report(name, seen, true, leans ? [] : [`the hand should ${side} and the figure prints bet ${Math.round(printed * 100)}%`])
  }
  // step 0 rests a fifth of the way through the story and the trained network from four fifths on (`web/main-viz/src/motion/story.ts`)
  await inPage(send, sessionId, scrollInPage, 0.2, 0.2, 0)
  await sleep(5000)
  // scrolled for the whole watch, so no hand is dealt meanwhile
  await inPage(send, sessionId, scrollInPage, 0.2, 0.8, 6.8)
  report('step 0 to trained by scroll', await inPage(send, sessionId, watchInPage, 7), false)
} finally {
  await browser.close()
}
console.log(failed ? `\n${failed} of 3 cases fail.` : '\nAll 3 cases land what is printed.')
process.exit(failed ? 1 : 0)
