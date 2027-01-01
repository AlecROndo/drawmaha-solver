/**
 * The figure material of the static pages, shared by `rules-figure.js` and `benchmarks-figure.js`:
 * hairline planes seen from above and to the side, thin strands, fine ink grains that sit a few
 * pixels either side of a strand, and the one clock that moves them.
 *
 * It is the drawing language of the home figure (`web/main-viz/src/motion/figure.ts`) in a small
 * plain module: one canvas, ink on white, grains filled in batches by opacity so a frame is a
 * handful of fills, every grain at an even speed along its path whatever the path's shape. Nothing
 * here knows a number of the site: the pages' generator writes those into the markup and the two
 * figure modules read them from there.
 */

/** The inks of the mock-ups' `f-*` classes. Planes and strands are greys of the ink, grid lines alternate a cool and a warm hair; `grain` is the ink with a hint of blue, for the grains alone. */
export const INK = {
  ink: '16, 20, 26',
  grain: '12, 20, 34',
  plane: '#9aa3af',
  grid: '#e6e9ee',
  warm: '#e9e1d4',
  strand: [170, 178, 189],
  lit: [111, 121, 134],
}

const TAU = Math.PI * 2
/** How far a grain's colour is pushed from its own grey: 1 is the page's colour as it is. */
const CHROMA = 1.15

/**
 * In: a colour `[r, g, b]` (0..255), such as an action block's background. Out: `[r, g, b]`, the same hue
 * with a little more chroma: each channel `CHROMA` times as far from the colour's grey (its luma), kept in 0..255.
 * Purpose: a 1 px grain shows less of its colour than a block does, so the bar's falling grains wear this, as the homepage's do; without it they read greyer than the blocks they fall to.
 */
export function vivid(rgb) {
  const grey = 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]
  return rgb.map((c) => Math.max(0, Math.min(255, Math.round(grey + (c - grey) * CHROMA))))
}
/** How many opacity steps grains are sorted into: each step is one fill. */
const LEVELS = 12
/** Samples kept along a strand; between two of them a grain is placed by a straight blend. */
const SAMPLES = 160

/** In: any number. Out: it held to 0..1. */
export const clamp = (x) => (x < 0 ? 0 : x > 1 ? 1 : x)
/** In: 0..1. Out: 0..1 with a level start and a level end, so a fade neither starts nor stops with a jolt. */
export const smooth = (x) => x * x * (3 - 2 * x)
/** In: any number. Out: its fractional part, 0 to 1. */
const frac = (x) => x - Math.floor(x)

/**
 * In: a start point `[x, y]`, then curves as in an SVG path: `['C', x1, y1, x2, y2, x, y]` or
 * `['S', x2, y2, x, y]` (first control mirrored from the curve before, so the join is smooth).
 * Out: a strand `{ length, at(s, out), trace(ctx) }`, where `at` writes the point `s` pixels along
 * it into `out[0..1]` and the unit normal there into `out[2..3]`.
 * Purpose: a grain that moves `v * dt` pixels a frame needs the path by distance, not by the
 * curve's own parameter, or it would rush the straight parts and crawl the bends.
 */
export function strand(start, ...curves) {
  const xs = [start[0]], ys = [start[1]]
  let x0 = start[0], y0 = start[1], cx = x0, cy = y0
  const per = Math.ceil(SAMPLES / curves.length)
  for (const c of curves) {
    const [x1, y1, x2, y2, x3, y3] = c[0] === 'S' ? [2 * x0 - cx, 2 * y0 - cy, c[1], c[2], c[3], c[4]] : c.slice(1)
    for (let i = 1; i <= per; i++) {
      const t = i / per, m = 1 - t
      xs.push(m * m * m * x0 + 3 * m * m * t * x1 + 3 * m * t * t * x2 + t * t * t * x3)
      ys.push(m * m * m * y0 + 3 * m * m * t * y1 + 3 * m * t * t * y2 + t * t * t * y3)
    }
    x0 = x3; y0 = y3; cx = x2; cy = y2
  }
  const n = xs.length, run = new Float32Array(n)
  for (let i = 1; i < n; i++) run[i] = run[i - 1] + Math.hypot(xs[i] - xs[i - 1], ys[i] - ys[i - 1])
  const length = run[n - 1]
  // resample evenly by distance, so `at` is one multiply and one blend
  const px = new Float32Array(SAMPLES + 1), py = new Float32Array(SAMPLES + 1)
  for (let k = 0, i = 1; k <= SAMPLES; k++) {
    const s = (k / SAMPLES) * length
    while (i < n - 1 && run[i] < s) i++
    const span = run[i] - run[i - 1] || 1, f = clamp((s - run[i - 1]) / span)
    px[k] = xs[i - 1] + (xs[i] - xs[i - 1]) * f; py[k] = ys[i - 1] + (ys[i] - ys[i - 1]) * f
  }
  /** In: pixels along the strand, and a 4-slot array. Out: nothing; `out` holds x, y, normal x, normal y. */
  function at(s, out) {
    const k = clamp(s / length) * SAMPLES, i = Math.min(SAMPLES - 1, Math.floor(k)), f = k - i
    const dx = px[i + 1] - px[i], dy = py[i + 1] - py[i], d = Math.hypot(dx, dy) || 1
    out[0] = px[i] + dx * f; out[1] = py[i] + dy * f; out[2] = -dy / d; out[3] = dx / d
  }
  /** In: a canvas context. Out: nothing; the strand is added to the current path, for one hairline stroke. */
  function trace(ctx) {
    ctx.moveTo(px[0], py[0])
    for (let k = 1; k <= SAMPLES; k++) ctx.lineTo(px[k], py[k])
  }
  return { length, at, trace }
}

/**
 * In: how many grains, a number that keeps two sets apart, and `{ spread, small, large }` in CSS px.
 * Out: flat arrays, one row a grain: `rest` (0..1, where it stands along its strand in the still),
 * `off` (px across the strand, a soft bell: dense at the line, feathered either side), `r` (radius),
 * `ink` (its own opacity, 0.45..1) and `pace` (0..1, its place between the slowest and fastest speed).
 * Purpose: every figure's grains come from here, evenly filled along a strand and the same on every load; the count is always a quantity the caller read from the page.
 */
export function makeGrains(n, salt, { spread = 4, small = 0.55, large = 1.1 } = {}) {
  const g = { n, rest: new Float32Array(n), off: new Float32Array(n), r: new Float32Array(n), ink: new Float32Array(n), pace: new Float32Array(n) }
  for (let i = 0; i < n; i++) {
    // where a grain rests is spread evenly along the strand; everything else about it is scattered,
    // or the grains would line up in rows beside the strand
    const next = scatter(i + 1 + salt * 977)
    g.rest[i] = frac((i + 1 + salt * 977) * 0.6180339887)
    // three draws summed: a bell with unit spread, never further than three spreads out
    g.off[i] = ((next() + next() + next() - 1.5) / 0.5) * spread
    g.r[i] = small + (large - small) * next()
    g.ink[i] = 0.45 + 0.55 * next()
    g.pace[i] = next()
  }
  return g
}

/**
 * In: a whole number. Out: a function giving the same stream of numbers in [0, 1) for it every
 * time (mulberry32), so a figure is the same on every load without any pattern between grains.
 */
export function scatter(seed) {
  let s = Math.imul(seed, 0x9e3779b1) >>> 0
  return () => {
    s = (s + 0x6d2b79f5) >>> 0
    let t = s
    t = Math.imul(t ^ (t >>> 15), t | 1)
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61)
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

/**
 * Out: a batch `{ add(x, y, r, alpha), fill(ctx, rgb) }`.
 * Grains are gathered into one path per opacity step and filled together, so a thousand grains
 * cost a dozen fills; `fill` empties the batch for the next frame.
 */
export function grainBatch() {
  const piles = new Array(LEVELS).fill(null)
  /** In: a centre, a radius and an opacity 0..1. Out: nothing; the grain waits in its opacity's pile. */
  function add(x, y, r, alpha) {
    if (alpha < 0.03) return
    const level = Math.min(LEVELS - 1, Math.floor(alpha * LEVELS))
    const pile = piles[level] ?? (piles[level] = new Path2D())
    pile.moveTo(x + r, y); pile.arc(x, y, r, 0, TAU)
  }
  /** In: the context and an `r, g, b` string. Out: nothing; every waiting grain is drawn and the piles are empty. */
  function fill(ctx, rgb) {
    for (let level = 0; level < LEVELS; level++) {
      if (!piles[level]) continue
      ctx.fillStyle = `rgba(${rgb}, ${((level + 0.5) / LEVELS).toFixed(3)})`; ctx.fill(piles[level]); piles[level] = null
    }
  }
  return { add, fill }
}

/**
 * In: two `[r, g, b]` inks and a share 0..1 of the second. Out: a CSS colour between them.
 * Used to take a strand from its quiet grey to its lit grey as a route is pointed at.
 */
export function mix(a, b, t) {
  return `rgb(${a.map((v, i) => Math.round(v + (b[i] - v) * t)).join(', ')})`
}

/**
 * In: the near-left corner of a plane and the lengths of its two edges, in CSS px.
 * Out: `at(u, v)`, plane coordinates 0..1 to a point on the page. One fixed parallel projection
 * (the mock-ups' `plane`), so every plane on every page leans the same way and all edges agree.
 */
export function planeAt(x, y, a, b) {
  return (u, v) => [x + u * a * 0.9 + v * b * 0.62, y + u * a * 0.2 - v * b * 0.36]
}

/**
 * In: a context, a plane's `at`, its grid counts along both edges, and `{ lit }` 0..1.
 * Draws the plane as a measured field: a white sheet that lets a little through, a faint grid whose
 * two directions are a cool and a warm hair, a 0.9 px frame that goes to ink as `lit` rises.
 */
export function drawPlane(ctx, at, nu, nv, { lit = 0 } = {}) {
  const line = (u0, v0, u1, v1) => { const p = at(u0, v0), q = at(u1, v1); ctx.moveTo(p[0], p[1]); ctx.lineTo(q[0], q[1]) }
  const frame = () => { ctx.beginPath(); line(0, 0, 1, 0); ctx.lineTo(...at(1, 1)); ctx.lineTo(...at(0, 1)); ctx.closePath() }
  frame(); ctx.fillStyle = 'rgba(255, 255, 255, 0.86)'; ctx.fill()
  ctx.lineWidth = 0.8
  ctx.beginPath(); for (let i = 1; i < nu; i++) line(i / nu, 0, i / nu, 1)
  ctx.strokeStyle = INK.grid; ctx.stroke()
  ctx.beginPath(); for (let j = 1; j < nv; j++) line(0, j / nv, 1, j / nv)
  ctx.strokeStyle = INK.warm; ctx.stroke()
  frame(); ctx.lineWidth = 0.9; ctx.strokeStyle = INK.plane; ctx.stroke()
  if (lit > 0.01) { ctx.strokeStyle = `rgba(${INK.ink}, ${(0.85 * lit).toFixed(3)})`; ctx.stroke() }
}

/**
 * In: a context, a point, a scale, and whether the ring holds a dot. Draws a node: a 4.5 px white
 * ring, with a 2 px ink dot for "a game" and without for "a strand stops here".
 */
export function drawNode(ctx, x, y, k = 1, dot = true) {
  ctx.beginPath(); ctx.arc(x, y, 4.5 * k, 0, TAU); ctx.fillStyle = '#fff'; ctx.fill()
  ctx.lineWidth = 0.8; ctx.strokeStyle = `rgb(${INK.lit.join(', ')})`; ctx.stroke()
  if (dot) { ctx.beginPath(); ctx.arc(x, y, 2 * k, 0, TAU); ctx.fillStyle = `rgb(${INK.ink})`; ctx.fill() }
}

/**
 * In: the figure's host element. Out: `{ canvas, ctx, size(width, height) }`: one canvas laid under
 * the host's own children, sharp on any screen. `size` is called by the figure whenever its box changes.
 */
export function stage(host) {
  const canvas = document.createElement('canvas')
  canvas.setAttribute('aria-hidden', 'true')
  Object.assign(canvas.style, { position: 'absolute', left: '0', top: '0', display: 'block', pointerEvents: 'none' })
  host.prepend(canvas)
  const ctx = canvas.getContext('2d')
  /** In: CSS px. Out: nothing; the canvas is that size with one canvas unit a CSS px. */
  function size(width, height) {
    const dpr = Math.min(3, window.devicePixelRatio || 1)
    canvas.width = Math.round(width * dpr); canvas.height = Math.round(height * dpr)
    canvas.style.width = `${width}px`; canvas.style.height = `${height}px`
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
  }
  return { canvas, ctx, size }
}

/** Every clock's answer to reduced motion being switched on or off while the page is open. */
const heard = new Set()
let asking = null
/**
 * Out: the page's one reduced-motion query. One for every clock, held here for the page's life, with one
 * listener that tells each clock: a query made and listened to inside a single clock was not always told.
 */
function motion() {
  if (!asking) {
    asking = matchMedia('(prefers-reduced-motion: reduce)')
    asking.addEventListener?.('change', () => { for (const told of [...heard]) told() })
  }
  return asking
}

/**
 * The one clock. In: the host element and `frame(dt, time)`, which draws one frame and returns
 * `false` when nothing more will move until `wake()`.
 * Out: `{ still, wake(), stop() }`. `still` is true while the reader asks for reduced motion: then
 * no frame runs with `dt > 0`, and `wake()` draws once with `dt = 0`, the rest state. The setting is
 * read live: switched on while the page is open, the frames stop within one frame and the rest state
 * is drawn once; switched off, they start again when the page is told or at the next `wake()`.
 * Frames run only while the host is in view and the tab is visible; `time` is seconds of motion
 * actually shown, so a figure resumes where it was instead of jumping.
 */
export function clock(host, frame) {
  const reduced = motion()
  let seen = false, awake = true, running = false, id = 0, last = 0, time = 0
  /** One animation frame: measure the step, hold it under 50 ms so a stall never becomes a leap, draw. */
  function tick(now) {
    // asked for on every frame as well as heard: a browser does not always tell a page that the setting changed
    if (reduced.matches) { running = false; frame(0, time); return }
    const dt = Math.min(0.05, (now - last) / 1000 || 0.016)
    last = now; time += dt
    if (frame(dt, time) === false) { awake = false; running = false; return }
    id = requestAnimationFrame(tick)
  }
  /** Starts or stops the frames to match what the reader can see. */
  function sync() {
    const should = seen && !document.hidden && awake && !reduced.matches
    if (should === running) return
    running = should
    if (running) { last = performance.now(); id = requestAnimationFrame(tick) } else cancelAnimationFrame(id)
  }
  /** Something changed (a pointer, a resize, the first sight): move again, or redraw the still once. */
  function wake() {
    if (reduced.matches) { frame(0, time); return }
    awake = true; sync()
    if (!running) frame(0, time)
  }
  /** The reader switched reduced motion on or off while the page was open. */
  function asked() { sync(); wake() }
  const watch = new IntersectionObserver((entries) => { seen = entries[entries.length - 1].isIntersecting; sync() })
  watch.observe(host)
  document.addEventListener('visibilitychange', sync)
  heard.add(asked)
  /** Ends the clock for good: no frame, no observer, no listener left behind. */
  function stop() { cancelAnimationFrame(id); watch.disconnect(); document.removeEventListener('visibilitychange', sync); heard.delete(asked) }
  return { get still() { return reduced.matches }, wake, stop }
}

/**
 * In: a value, its target, the step in seconds and the time it should take. Out: the value moved
 * towards the target, arriving in about `seconds` with no overshoot (all at once when `dt` is 0).
 */
export function ease(value, target, dt, seconds = 0.22) {
  if (dt <= 0) return target
  const next = value + (target - value) * (1 - Math.exp((-dt * 3) / seconds))
  return Math.abs(target - next) < 0.004 ? target : next
}
