/**
 * A headless Chrome for the browser checks beside this file, driven over the
 * Chrome DevTools Protocol with Node's own WebSocket (Node 22 or later), so
 * the checks need a Chrome or Chromium and no package.
 */

import { spawn } from 'node:child_process'
import { existsSync, mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'

/** The first Chrome this machine has: `--chrome`, `$CHROME`, then the usual places. */
export function chromePath(asked) {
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
export async function launch(binary) {
  const profile = mkdtempSync(join(tmpdir(), 'site-check-'))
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
 * one WebSocket. `onEvent(method, params)`, if given, hears the protocol's
 * events (a console message, a response); without it they are dropped.
 */
export async function connect(wsUrl, onEvent = () => {}) {
  if (typeof WebSocket === 'undefined') throw new Error('this needs Node 22 or later (a global WebSocket)')
  const ws = new WebSocket(wsUrl)
  await new Promise((resolve, reject) => {
    ws.addEventListener('open', resolve, { once: true })
    ws.addEventListener('error', () => reject(new Error(`could not connect to ${wsUrl}`)), { once: true })
  })
  let next = 0
  const waiting = new Map()
  ws.addEventListener('message', (event) => {
    const msg = JSON.parse(event.data)
    if (msg.method) return onEvent(msg.method, msg.params)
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

/** `ms`: milliseconds. Resolves after them. */
export const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

/**
 * `send`, `session`: the connection and the page's session; `fn`: a function
 * that uses nothing outside itself; `args`: its JSON-able arguments. Runs it in the
 * page and returns what it returned, or what its promise resolved to.
 */
export async function inPage(send, session, fn, ...args) {
  const { result, exceptionDetails } = await send('Runtime.evaluate', { expression: `(${fn})(...${JSON.stringify(args)})`, returnByValue: true, awaitPromise: true }, session)
  if (exceptionDetails) throw new Error(`${fn.name} threw in the page: ${exceptionDetails.exception?.description ?? exceptionDetails.text}`)
  return result.value
}
