/**
 * The bar's strand: one hairline from the byline to the page you are on, with fine ink grains
 * drifting along it. It is the homepage figure's material (`web/main-viz/src/motion/figure.ts`,
 * `strands.js`) at its true grain size, on every page, so the solver or the wiki is seen at once to
 * belong to the site the homepage does; and it says where you are, because it ends at the blue rule.
 *
 * - It leaves the byline, bows a little and comes down into the line the nav's rules are drawn on,
 *   then runs along that line to the current item. On the homepage, which has no current item, it
 *   fades out on the way: it has nowhere to go yet.
 * - On a page change the bar holds still and the same strand flows on to the new item, in step with
 *   the blue rule's glide: the last page hands this one how far the strand reached.
 * - Where a page marks what it is showing a mix over (`data-share` on each action, a share 0 to 1),
 *   the grains fall on from the current item into those actions, each in its action's colour, in
 *   proportion to the shares: a count the page prints. A new mix sets them falling again.
 * - It is calm. Grains drift for a few seconds after a page arrives, a mix changes or the pointer
 *   comes to the bar, then come to rest and the clock stops. Where each grain is depends only on
 *   the seconds of drift the tab has shown, which one page hands to the next. Reduced motion, on at
 *   load or switched on later: one still frame, and nothing glides.
 *
 * Every page loads this file as `/drift.js`; it finds `.top .drift` (waiting for an app to render
 * its bar) and draws there. Nothing else on a page knows it exists.
 */
import { INK, clamp, clock, grainBatch, scatter, smooth, stage, vivid } from './strands.js'

/** Smallest and largest grain radius in CSS px: the static figures' grains (`makeGrains` in strands.js), finer than the homepage's 0.68 to 1.22. */
export const RADIUS = [0.55, 1.1]
/** CSS px a second along its path, for every grain: a slow current, half the homepage's fall. */
export const SPEED = 26
/** One grain to this many px of strand: sparse enough that the hairline is still seen between them. */
export const EVERY = 12
/** Seconds the grains drift after an arrival or a wake, and seconds they take to come to rest. */
const RUN = 6, REST = 2.4
/** Seconds the strand takes to flow from the last page's item to this one's: the theme's `--t-page`, on its `--ease-in-out`. */
const GLIDE = 0.46
/** Where the tab keeps the seconds of drift and how far the strand reached, between pages. */
const KEY = 'drawmaha-drift'
/** Points kept along a path; between two a grain is placed by a straight blend. */
const SAMPLES = 96
/** How wide a current is: the spread of grains across the strand, in px (a bell, so most sit on the line). */
const SPREAD = 1.5

/** In: 0 to 1. Out: the theme's `--ease-in-out`, cubic-bezier(0.77, 0, 0.175, 1), solved for its y at that x. */
export function easeInOut(x) {
  let lo = 0, hi = 1
  for (let i = 0; i < 20; i++) {
    const t = (lo + hi) / 2, at = 3 * (1 - t) * (1 - t) * t * 0.77 + 3 * (1 - t) * t * t * 0.175 + t * t * t
    if (at < x) lo = t; else hi = t
  }
  const t = (lo + hi) / 2
  return 3 * (1 - t) * t * t + t * t * t
}

/**
 * In: points `[x, y]` joined by straight lines. Out: a path `{ length, at(d, out) }`, resampled evenly
 * by distance, where `at` writes the point `d` px along it into `out[0..1]`.
 * Purpose: a grain that covers the same px every second needs its path by distance, whatever its shape.
 */
export function pathOf(points) {
  const run = [0]
  for (let i = 1; i < points.length; i++) run.push(run[i - 1] + Math.hypot(points[i][0] - points[i - 1][0], points[i][1] - points[i - 1][1]))
  const length = run[run.length - 1], xs = new Float32Array(SAMPLES + 1), ys = new Float32Array(SAMPLES + 1)
  for (let s = 0, j = 1; s <= SAMPLES; s++) {
    const d = (s / SAMPLES) * length
    while (j < points.length - 1 && run[j] < d) j++
    const f = clamp((d - run[j - 1]) / (run[j] - run[j - 1] || 1))
    xs[s] = points[j - 1][0] + (points[j][0] - points[j - 1][0]) * f; ys[s] = points[j - 1][1] + (points[j][1] - points[j - 1][1]) * f
  }
  /** In: px along the path and a 2-slot array. Out: nothing; `out` holds x and y there. */
  function at(d, out) {
    const k = clamp(d / (length || 1)) * SAMPLES, i = Math.min(SAMPLES - 1, Math.floor(k)), f = k - i
    out[0] = xs[i] + (xs[i + 1] - xs[i]) * f; out[1] = ys[i] + (ys[i + 1] - ys[i]) * f
  }
  return { length, at }
}

/**
 * In: where the strand starts (`x0`, `y0`: just right of the byline), the line the nav's rules are drawn on
 * (`track` y), where the strand meets that line (`meet` x, just before the first item) and the bar's far end (`end` x).
 * Out: the strand's path across the whole bar: a soft bow out of the byline, down into the track with level
 * ends, then along it. Every page draws a stretch of this one path, so a page change only changes how far it reaches.
 */
export function barPath(x0, y0, track, meet, end) {
  const span = meet - x0, points = []
  for (let i = 0; i <= 64; i++) {
    const t = i / 64, m = 1 - t
    // a cubic curve: it leaves the byline rising a little and arrives on the track level
    points.push([x0 + span * (3 * m * m * t * 0.36 + 3 * m * t * t * 0.62 + t * t * t), m * m * m * y0 + 3 * m * m * t * (y0 - 12) + 3 * m * t * t * track + t * t * t * track])
  }
  points.push([Math.max(end, meet + 1), track])
  return pathOf(points)
}

/**
 * In: how many grains and a number that keeps two sets apart. Out: flat arrays, a row a grain: `rest` (0 to 1,
 * where it stands along the path at second 0), `off` (px across the strand), `r` (radius), `ink` (its own
 * opacity) and `q` (0 to 1, which action it falls to: fixed for life, so a new mix moves only the grains at a share's edge).
 */
export function makeGrains(n, salt) {
  const g = { n, rest: new Float32Array(n), off: new Float32Array(n), r: new Float32Array(n), ink: new Float32Array(n), q: new Float32Array(n) }
  for (let i = 0; i < n; i++) {
    const next = scatter(i + 1 + salt * 977)
    g.rest[i] = ((i + 1 + salt * 977) * 0.6180339887) % 1
    g.off[i] = ((next() + next() + next() - 1.5) / 0.5) * SPREAD
    g.r[i] = RADIUS[0] + (RADIUS[1] - RADIUS[0]) * next()
    g.ink[i] = 0.4 + 0.5 * next()
    g.q[i] = ((i + 1) * 0.7548776662) % 1
  }
  return g
}

/**
 * In: a grain's resting place (0 to 1), the seconds of drift shown so far and the path's length in px.
 * Out: px along the path. A pure function of the seconds, so two pages given the same number draw the same
 * grains in the same places, and every grain covers `SPEED` px in every second.
 */
export const along = (rest, seconds, length) => (((rest * length + seconds * SPEED) % length) + length) % length

/** In: the shares of a mix (each 0 to 1) and a grain's `q`. Out: which action the grain falls to, so the grains are shared out as the mix is. */
export function actionOf(shares, q) {
  const total = shares.reduce((a, b) => a + b, 0) || 1
  let sum = 0
  for (let k = 0; k < shares.length; k++) { sum += shares[k] / total; if (q < sum) return k }
  return shares.length - 1
}

/** Out: what the last page of this tab left: `{ seconds, reach, fade }`, or null on a first visit or where storage is refused. */
function kept() {
  try { return JSON.parse(sessionStorage.getItem(KEY)) } catch { return null }
}

/**
 * In: the bar's empty `.drift` element. Out: `{ stop() }`.
 * Draws the strand there (and the fall under it, where the page shows a mix), drifts the grains for a few seconds
 * and lets them rest; wakes them when the pointer comes to the bar or the mix changes; hands the next page the
 * seconds of drift and the strand's reach as this one is left. A page calls it once (this file does, below).
 */
export function mountDrift(host) {
  const bar = host.closest('.top') ?? host, { ctx, size } = stage(host), pile = grainBatch(), spot = [0, 0]
  const below = document.createElement('div')
  below.setAttribute('aria-hidden', 'true')
  Object.assign(below.style, { position: 'absolute', left: '0', top: '0', pointerEvents: 'none' })
  const under = stage(below)
  const last = kept()
  let seconds = last?.seconds ?? 0, since = 0, glide = 0
  /** the strand in the bar: its path, how far along it this page reaches and over how many px it fades out there, and the same for the page before */
  let path = null, grains = null, reach = 0, fade = 0, from = null, quiet = Infinity
  /** the fall under the bar: where it starts (the current item's rule), one path a marked action, their colours and shares, and its grains */
  let fall = null

  /** Out: the page's marked actions that can be seen, left to right: `{ el, share }`. */
  const marked = () => [...document.querySelectorAll('[data-share]')].filter((el) => el.offsetParent && el.dataset.share !== '').map((el) => ({ el, share: Number(el.dataset.share) || 0 }))

  /** Reads the bar and the page, and lays the strand, the fall and their grains out again. */
  function measure() {
    const box = host.getBoundingClientRect(), word = bar.querySelector('.signed') ?? bar.querySelector('.word'), items = [...bar.querySelectorAll('.navbtn')]
    const here = bar.querySelector('.navbtn[aria-current="page"]')
    path = null
    // the fall is laid out with the page at its top, where the bar's rule stands over the actions; a scrolled page keeps the one it has
    const top = scrollY < 1
    if (top) { fall = null; below.remove() }
    if (!box.width || !word || !items.length) return
    size(box.width, box.height)
    const w = word.getBoundingClientRect(), first = items[0].getBoundingClientRect(), end = items[items.length - 1].getBoundingClientRect()
    // the strand leaves the byline, which is signed beside the wordmark; on a phone the nav is a row of its own, and there is no strand
    if (first.left < w.right + 60) return
    const track = (here ?? items[0]).getBoundingClientRect().bottom - box.top - 3
    path = barPath(w.right - box.left + 12, (w.top + w.bottom) / 2 - box.top + 3, track, first.left - box.left - 10, end.right - box.left)
    grains = makeGrains(Math.round(path.length / EVERY), 0)
    const span = first.left - 10 - (w.right + 12)
    quiet = path.length - (end.right - first.left) - 30
    // to the left end of the current item's rule, stopping short of it; with no current item, part of the way and fading
    if (here) { const h = here.getBoundingClientRect(); reach = path.length - (end.right - h.left) - 5; fade = 26 } else { reach = span * 0.5; fade = span * 0.34 }
    if (here && top) layFall(here.getBoundingClientRect(), box)
  }

  /**
   * In: the current item's box and the bar's. Out: nothing; `fall` is set where the page marks a mix and there is clear room.
   * The home figure's last leg: from under the rule one soft S a marked action parts in the clear space above the
   * actions and lands on its own action's top edge (the first well inside it, the others just right of their seam).
   * If any curve would pass over a control or a line of text, there is no fall at all.
   */
  function layFall(h, box) {
    const acts = marked()
    if (!acts.length || innerWidth < 960) return
    const boxes = acts.map((a) => a.el.getBoundingClientRect()), top = Math.min(...boxes.map((b) => b.top)), x0 = (h.left + h.right) / 2, y0 = h.bottom - 2
    if (top - box.bottom < 40) return
    const row = acts[0].el.parentElement, land = boxes.map((b, k) => b.left + (k ? 16 : Math.min(b.width * 0.42, 96)))
    const paths = land.map((x) => {
      const points = [], drop = top - 1 - y0
      for (let i = 0; i <= 48; i++) { const t = i / 48; points.push([x0 + (x - x0) * smooth(clamp((t - 0.16) / 0.74)), y0 + drop * t]) }
      return pathOf(points)
    })
    /**
     * In: a point of the window. Out: true if only the page's ground lies there: no control, no picture and no line
     * of text within 4 px. A block that merely spans the place (a paragraph's empty end, the page's frame) does not count.
     */
    const clear = (x, y) => {
      const el = document.elementFromPoint(x, y)
      if (!el || el === bar || bar.contains(el)) return true
      if (el.closest('a, button, select, input, textarea, label, summary, svg, canvas, img, [role], [tabindex]')) return false
      for (const node of el.childNodes) {
        if (node.nodeType !== 3 || !node.data.trim()) continue
        const range = document.createRange()
        range.selectNodeContents(node)
        for (const r of range.getClientRects()) if (x > r.left - 4 && x < r.right + 4 && y > r.top - 4 && y < r.bottom + 4) return false
      }
      return true
    }
    for (const p of paths) for (let i = 1; i < 14; i++) { p.at((i / 14) * (p.length - 3), spot); if (!clear(spot[0], spot[1]) || !clear(spot[0] - 14, spot[1]) || !clear(spot[0] + 14, spot[1])) return }
    const width = document.documentElement.clientWidth, height = top - box.bottom
    Object.assign(below.style, { top: `${box.bottom}px`, width: `${width}px`, height: `${height}px` })
    document.body.append(below)
    under.size(width, height)
    const longest = Math.max(...paths.map((p) => p.length))
    fall = { paths, longest, y: box.bottom, barY: box.top, tones: acts.map((a) => vivid(getComputedStyle(a.el).backgroundColor.match(/\d+/g).slice(0, 3).map(Number))), shares: acts.map((a) => a.share), grains: makeGrains(Math.round(longest / (EVERY * 0.28)), 1) }
  }

  /** In: a context, a path, the stretch of it to draw (px) and how many px it fades in and out over. Strokes it as one hairline in the strands' grey. */
  function hairline(c, p, to, fadeIn, fadeOut, dy = 0, quietFrom = Infinity) {
    const steps = Math.max(8, Math.round(to / 6))
    for (let i = 0; i < steps; i++) {
      const d0 = (i / steps) * to, d1 = ((i + 1) / steps) * to, mid = (d0 + d1) / 2
      // under the nav's labels the line is fainter, so it is never read as their underline
      const a = smooth(clamp(mid / fadeIn)) * smooth(clamp((to - mid) / fadeOut)) * (1 - 0.5 * smooth(clamp((mid - quietFrom) / 40)))
      if (a < 0.02) continue
      c.beginPath(); p.at(d0, spot); c.moveTo(spot[0], spot[1] - dy); p.at(d1, spot); c.lineTo(spot[0], spot[1] - dy)
      c.strokeStyle = `rgba(${INK.strand.join(', ')}, ${(0.9 * a).toFixed(3)})`; c.lineWidth = 0.8; c.stroke()
    }
  }

  /** In: seconds since the last frame (0: a still). Out: false once nothing more will move. Draws one frame of the bar and of the fall. */
  function frame(dt) {
    if (!path) { ctx.clearRect(0, 0, host.clientWidth, host.clientHeight); return false }
    since += dt
    glide = time.still ? 1 : Math.min(1, glide + dt / GLIDE)
    const flow = 1 - smooth(clamp((since - RUN) / REST)), g = from ? easeInOut(glide) : 1
    seconds += dt * flow
    const to = from ? from.reach + (reach - from.reach) * g : reach, soft = from ? from.fade + (fade - from.fade) * g : fade
    ctx.clearRect(0, 0, host.clientWidth, host.clientHeight)
    hairline(ctx, path, to, 30, soft, 0, quiet)
    for (let i = 0; i < grains.n; i++) {
      const d = along(grains.rest[i], seconds, path.length)
      if (d > to) continue
      path.at(d, spot)
      pile.add(spot[0], spot[1] + grains.off[i], grains.r[i], grains.ink[i] * smooth(clamp(d / 30)) * smooth(clamp((to - d) / soft)))
    }
    pile.fill(ctx, INK.grain)
    if (fall) drawFall(g)
    return flow > 0 || glide < 1
  }

  /**
   * In: how far the strand's glide has come, 0 to 1. Draws the fall: one faint hairline an action, and each grain on the
   * curve of the action it falls to, taking that action's colour on the way down as the homepage's grains take their
   * answer's. The stretch inside the bar is drawn on the bar's canvas, the rest on the one under it.
   */
  function drawFall(shown) {
    const c = under.ctx, dy = fall.y - fall.barY, show = smooth(clamp((shown - 0.6) / 0.4))
    c.clearRect(0, 0, below.clientWidth, below.clientHeight)
    if (show <= 0) return
    for (const target of [ctx, c]) {
      const lift = target === c ? dy : 0
      target.save(); target.globalAlpha = show
      target.beginPath(); target.rect(0, 0, target === c ? below.clientWidth : host.clientWidth, target === c ? below.clientHeight : dy); target.clip()
      fall.paths.forEach((p, k) => {
        if (!(fall.shares[k] > 0)) return
        hairline(target, p, p.length, 10, 10, lift)
        // five steps from ink to the action's colour; each step's grains are one fill
        const steps = [0, 1, 2, 3, 4].map(() => grainBatch())
        for (let i = 0; i < fall.grains.n; i++) {
          if (actionOf(fall.shares, fall.grains.q[i]) !== k) continue
          const d = along(fall.grains.rest[i], seconds, fall.longest)
          if (d > p.length) continue
          p.at(d, spot)
          const t = d / p.length
          steps[Math.min(4, Math.floor(smooth(clamp((t - 0.15) / 0.5)) * 5))].add(spot[0] + fall.grains.off[i] * (1 + 1.2 * t), spot[1] - lift, fall.grains.r[i] + 0.1, (0.55 + 0.45 * fall.grains.ink[i]) * smooth(clamp(d / 10)) * smooth(clamp((p.length - d) / 10)))
        }
        const ink = INK.grain.split(',').map(Number)
        steps.forEach((pile, step) => pile.fill(target, ink.map((v, j) => Math.round(v + (fall.tones[k][j] - v) * (step / 4))).join(', ')))
      })
      target.restore()
    }
  }

  const time = clock(host, frame)
  /** Starts another few seconds of drift: the pointer came to the bar, the mix changed, or the page was shown again from the back button. */
  const wake = () => { since = 0; time.wake() }
  /** Lays everything out again and draws: the bar's box, the fonts or the page under it changed. */
  const relay = () => { measure(); time.wake() }
  /** Keeps the seconds of drift and the strand's reach for the page that follows this one. */
  const keep = () => { try { sessionStorage.setItem(KEY, JSON.stringify({ seconds: Number(seconds.toFixed(3)), reach, fade })) } catch { /* a tab that refuses storage starts the next page's strand from nothing */ } }
  /** A page restored by the back button carries on from where the tab is now, not from where it was left. */
  const shown = (e) => { if (!e.persisted) return; const now = kept(); if (now) { seconds = now.seconds; from = now; glide = 0 } wake() }
  /** The page marked a mix, changed one or moved its actions: lay the fall out again and set the grains falling. */
  const mixed = new MutationObserver(() => { measure(); wake() })
  const resized = new ResizeObserver(relay)
  resized.observe(bar); resized.observe(document.documentElement)
  document.fonts?.ready.then(relay)
  mixed.observe(document.body, { subtree: true, attributes: true, attributeFilter: ['data-share'] })
  bar.addEventListener('pointerenter', wake)
  addEventListener('pagehide', keep); addEventListener('pageshow', shown)
  measure()
  // the strand starts where the last page's ended and flows on from there; a first page grows it out of the byline
  from = time.still ? null : last ?? { reach: 0, fade: 40 }
  time.wake()
  /** Ends it: no clock, no observer, no listener, no canvas left behind. */
  function stop() {
    time.stop(); resized.disconnect(); mixed.disconnect(); bar.removeEventListener('pointerenter', wake)
    removeEventListener('pagehide', keep); removeEventListener('pageshow', shown); ctx.canvas.remove(); below.remove()
  }
  return { stop }
}

/** The home figure's projection: a square sheet lying flat, turned 30 degrees, seen from above. */
const YAW = Math.PI / 6, TILT = 0.38
const AX = Math.cos(YAW), AY = Math.sin(YAW) * TILT, BX = -Math.sin(YAW), BY = Math.cos(YAW) * TILT

/**
 * In: an empty `.drift-layer` element a page has set in the clear margin of its head. Out: `{ stop() }`.
 * Draws one of the homepage's leaned planes there, faint, with three thin currents of grains falling through it:
 * a hint of the home figure on a reading page, sized to the element. It drifts for a few seconds when it comes
 * into view and rests; under reduced motion it is one still frame.
 */
export function mountLayer(host) {
  const { ctx, size } = stage(host), pile = grainBatch(), spot = [0, 0]
  let paths = [], grains = null, seconds = 0, since = 0, plane = null

  /** Reads the element's box and lays the plane and the three currents out in it. */
  function measure() {
    const width = host.clientWidth, height = host.clientHeight
    if (!width || !height) return
    size(width, height)
    const half = Math.min(width / 2.9, height / 1.7), cx = width / 2, cy = height * 0.56
    const at = (u, v) => [cx + (u * AX + v * BX) * half, cy + (u * AY + v * BY) * half]
    plane = { at, width, height }
    paths = [[-0.5, [-0.45, -0.3], -0.3], [0.05, [0.1, 0.35], 0.3], [0.5, [0.5, -0.35], 0.3]].map(([from, unit, to]) => {
      const mid = at(unit[0], unit[1]), stops = [[cx + from * half, 2], mid, [cx + to * half * 0.6, height - 2]], points = []
      for (let i = 0; i <= 60; i++) {
        const leg = Math.min(1, Math.floor(i / 30)), t = i / 30 - leg, p = stops[leg], q = stops[leg + 1]
        points.push([p[0] + (q[0] - p[0]) * smooth(clamp((t - 0.1) / 0.8)), p[1] + (q[1] - p[1]) * t])
      }
      return { path: pathOf(points), cut: mid[1] }
    })
    grains = makeGrains(Math.round((height * 3) / (EVERY * 0.6)), 2)
  }

  /** In: seconds since the last frame (0: a still). Out: false once the grains have come to rest. Draws one frame. */
  function frame(dt) {
    if (!grains) return false
    since += dt
    const flow = 1 - smooth(clamp((since - RUN) / REST))
    seconds += dt * flow
    ctx.clearRect(0, 0, plane.width, plane.height)
    for (const above of [true, false]) {
      for (let i = 0; i < grains.n; i++) {
        const lane = paths[i % 3], d = along(grains.rest[i], seconds, lane.path.length)
        lane.path.at(d, spot)
        if ((spot[1] < lane.cut) !== above) continue
        pile.add(spot[0] + grains.off[i] * 1.6, spot[1], grains.r[i], grains.ink[i] * smooth(clamp(d / 16)) * smooth(clamp((lane.path.length - d) / 22)))
      }
      pile.fill(ctx, INK.grain)
      // the plane is drawn over the grains above it: they are seen sinking into the sheet and coming out beneath
      if (above) drawPlane(ctx, plane.at)
    }
    return flow > 0
  }

  const time = clock(host, frame)
  const resized = new ResizeObserver(() => { measure(); time.wake() })
  resized.observe(host)
  measure(); time.wake()
  /** Ends it: no clock, no observer, no canvas left behind. */
  function stop() { time.stop(); resized.disconnect(); ctx.canvas.remove() }
  return { stop }
}

/** In: a context and a plane's `at(u, v)`. Draws one leaned plane, faint: a white sheet that lets a little through, three grid lines each way in the home's two hues, a hairline frame. */
function drawPlane(ctx, at) {
  const frame = () => { ctx.beginPath(); ctx.moveTo(...at(-1, -1)); ctx.lineTo(...at(1, -1)); ctx.lineTo(...at(1, 1)); ctx.lineTo(...at(-1, 1)); ctx.closePath() }
  frame(); ctx.fillStyle = 'rgba(255, 255, 255, 0.6)'; ctx.fill()
  ctx.lineWidth = 0.7
  ctx.beginPath(); for (const i of [-0.5, 0, 0.5]) { ctx.moveTo(...at(i, -1)); ctx.lineTo(...at(i, 1)) }
  ctx.strokeStyle = 'rgba(104, 92, 156, 0.16)'; ctx.stroke()
  ctx.beginPath(); for (const i of [-0.5, 0, 0.5]) { ctx.moveTo(...at(-1, i)); ctx.lineTo(...at(1, i)) }
  ctx.strokeStyle = 'rgba(164, 128, 58, 0.18)'; ctx.stroke()
  frame(); ctx.lineWidth = 0.8; ctx.strokeStyle = INK.plane; ctx.globalAlpha = 0.75; ctx.stroke(); ctx.globalAlpha = 1
}

/** Mounts the strand in the page's bar now, or as soon as an app has rendered the bar. Runs once, when a page loads this file. */
function auto() {
  /** Out: true once the bar's strand is mounted. */
  const tryMount = () => {
    const host = document.querySelector('.top .drift')
    if (host) mountDrift(host)
    return Boolean(host)
  }
  // a reading page's own hint of the home figure, where its head has clear room for one
  const layers = () => document.querySelectorAll('.drift-layer:not([data-drawn])').forEach((el) => { el.dataset.drawn = ''; mountLayer(el) })
  if (document.readyState === 'loading') addEventListener('DOMContentLoaded', layers, { once: true }); else layers()
  if (tryMount()) return
  const watch = new MutationObserver(() => { if (tryMount()) watch.disconnect() })
  watch.observe(document.documentElement, { childList: true, subtree: true })
}

if (typeof document !== 'undefined') auto()
