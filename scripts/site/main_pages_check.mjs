/**
 * Check the homepage, the solver and the research page of the built site, in a real browser.
 *
 *     bash scripts/site/vercel_build.sh          # build public/
 *     uv run python scripts/site/serve_site.py   # http://localhost:4321
 *     node scripts/site/main_pages_check.mjs     # in a second terminal, about 40 s
 *
 * Each case opens one address, and fails if the page logs an error, a request
 * fails, or what the case names is not true:
 *
 * - the solver at 1440 × 900 does not scroll the page and answers its first
 *   spot Bet 27 / Check 73, and check then bet Raise 14 / Call 29 / Fold 57
 *   (`web/main-viz/src/core/checklist.test.ts` has them from the exports);
 * - a link into the solver or the research page opens the thing it names, and
 *   one shared while another page had that address lands on that page;
 * - the wiki's "Find a page" opens the page it names and says so when nothing
 *   matches;
 * - on a phone's width no page scrolls sideways.
 *
 * `--url` names another origin and `--chrome` another binary. Exits 1 if any
 * case fails.
 */

import { parseArgs } from 'node:util'
import { chromePath, connect, inPage, launch, sleep } from './chrome.mjs'

const DESKTOP = [1440, 900]
const PHONE = [390, 844]

/** Runs in the page. Where the reader is, what the page says, and whether it scrolls either way. */
function readInPage() {
  const root = document.documentElement
  return {
    at: location.pathname + location.hash,
    text: [...document.querySelectorAll('main, [aria-live]')].map((el) => el.textContent).join(' ').replace(/\s+/g, ' '),
    tall: root.scrollHeight > innerHeight + 1,
    wide: root.scrollWidth > innerWidth + 1,
  }
}

/** Runs in the page. `label`: the start of a button's text or aria-label. Presses it; returns whether there was one. */
function pressInPage(label) {
  const button = [...document.querySelectorAll('button')].find((b) => b.innerText.replace(/\s+/g, ' ').trim().startsWith(label) || (b.getAttribute('aria-label') ?? '').startsWith(label))
  button?.click()
  return button !== undefined
}

/** Runs in the page. Types `words` into the wiki's "Find a page" field and, with `enter`, opens the first result; returns what was listed. */
function findInPage(words, enter) {
  const field = document.querySelector('.wk-find input')
  field.focus()
  field.value = words
  field.dispatchEvent(new Event('input', { bubbles: true }))
  const listed = document.querySelector('.wk-found').innerText
  if (enter) field.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }))
  return listed
}

/**
 * The cases: an address, the window, the buttons to press, and what must
 * hold. `lands`: the address the reader ends at; `says`: patterns the page's
 * text must match; `fits`: the page may not scroll down; `find`: words for the
 * wiki's search, whose list must match `lists` (with no `lists`, Enter opens the first).
 */
const CASES = [
  { open: '/', lands: /^\/$/, says: [/A network learnswhen to bet/, /0\.0613/, /0\.108/, /0\.136/] },
  { open: '/solver', lands: /^\/solver/, fits: true, says: [/bet 27%, check 73%/i] },
  { open: '/solver', press: ['Check', 'Bet pot'], lands: /^\/solver/, fits: true, says: [/raise 14%, call 29%, fold 57%/i] },
  { open: '/solver#mini/range/deep-pi', lands: /^\/explorer\/?#mini\/range\/deep-pi/ },
  { open: '/solver#full/versus', lands: /^\/explorer\/?#full\/versus/ },
  { open: '/solver/', lands: /^\/solver/, says: [/bet 27%, check 73%/i] },
  { open: '/explorer', lands: /^\/explorer/ },
  { open: '/wiki', find: 'exploitability', lands: /^\/wiki\/?#theory\/exploitability/ },
  { open: '/wiki', find: 'zzzz', lists: /No title or heading matches .zzzz/, lands: /^\/wiki/ },
  { open: '/wiki', size: PHONE, find: 'exploitability', lands: /^\/wiki\/?#theory\/exploitability/ },
  { open: '/research', lands: /^\/research/ },
  { open: '/research#regret', lands: /^\/research#a=regret/ },
  { open: '/research#pot-targets', lands: /^\/research#e=pot-targets/ },
  { open: '/research#ch-05', lands: /^\/mini-drawmaha#ch-05/ },
  { open: '/research#play', lands: /#play/ },
  { open: '/learn', lands: /^\/learn/ },
  { open: '/play', lands: /^\/play/ },
  { open: '/research-studies/a.html#pcs', lands: /^\/research-studies\/a\.html#pcs/ },
  ...['/', '/solver', '/research'].map((open) => ({ open, size: PHONE, lands: new RegExp(`^${open}`) })),
]

const { values: args } = parseArgs({ options: { url: { type: 'string', default: 'http://localhost:4321' }, chrome: { type: 'string' } } })
const browser = await launch(chromePath(args.chrome))
let failed = 0
try {
  let trouble = [] // what the page under test has logged or failed to fetch
  const send = await connect(browser.url, (method, params) => {
    if (method === 'Runtime.exceptionThrown') trouble.push(`threw ${params.exceptionDetails.exception?.description ?? params.exceptionDetails.text}`)
    if (method === 'Runtime.consoleAPICalled' && ['error', 'warning'].includes(params.type)) trouble.push(`logged ${params.args.map((a) => a.value ?? a.description).join(' ')}`)
    if (method === 'Network.responseReceived' && params.response.status >= 400) trouble.push(`${params.response.status} for ${params.response.url}`)
    if (method === 'Network.requestWillBeSent' && /^https?:/.test(params.request.url) && !params.request.url.startsWith(args.url)) trouble.push(`asked another host for ${params.request.url}`)
  })
  const { targetId } = await send('Target.createTarget', { url: 'about:blank' })
  const { sessionId } = await send('Target.attachToTarget', { targetId, flatten: true })
  for (const domain of ['Page', 'Runtime', 'Network']) await send(`${domain}.enable`, {}, sessionId)

  /** `test`: a case. Opens it, presses its buttons, and returns what is wrong as sentences once it holds or 7 s have passed. */
  const check = async ({ open, size = DESKTOP, press = [], find, lists, lands, says = [], fits = false }) => {
    await send('Emulation.setDeviceMetricsOverride', { width: size[0], height: size[1], deviceScaleFactor: 1, mobile: size === PHONE }, sessionId)
    await send('Page.navigate', { url: 'about:blank' }, sessionId)
    trouble = []
    await send('Page.navigate', { url: args.url + open }, sessionId)
    await sleep(1000)
    for (const label of press) {
      if (!(await inPage(send, sessionId, pressInPage, label))) return [`no button "${label}"`]
      await sleep(600)
    }
    if (find) {
      const listed = await inPage(send, sessionId, findInPage, find, !lists)
      if (lists && !lists.test(listed)) return [`"${find}" lists: ${listed}`]
    }
    let failures = []
    for (let k = 0; k < 28; k++) {
      const seen = await inPage(send, sessionId, readInPage)
      failures = []
      if (!lands.test(seen.at)) failures.push(`ends at ${seen.at}`)
      for (const want of says) if (!want.test(seen.text)) failures.push(`does not say ${want}`)
      if (fits && seen.tall) failures.push('the page scrolls')
      if (seen.wide) failures.push('the page scrolls sideways')
      if (!failures.length) break
      await sleep(250)
    }
    return [...failures, ...new Set(trouble)]
  }

  for (const test of CASES) {
    const failures = await check(test).catch((e) => [e.message])
    if (failures.length) failed += 1
    console.log(`${failures.length ? 'FAIL' : 'ok  '}  ${test.open}${test.press ? ` · ${test.press.join(', ')}` : ''}${test.find ? ` · find ${test.find}` : ''}${test.size ? ` · ${test.size[0]} px` : ''}${failures.map((f) => `\n        ${f}`).join('')}`)
  }
} finally {
  await browser.close()
}
console.log(failed ? `\n${failed} of ${CASES.length} cases fail.` : `\nAll ${CASES.length} cases hold.`)
process.exit(failed ? 1 : 0)
