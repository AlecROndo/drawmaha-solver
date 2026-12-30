/**
 * The Benchmarks page's figure: four games as four planes of growing size.
 *
 * Each game is a hairline plane with one grid square per power of ten in its information sets, so
 * rock-paper-scissors is one square and mini-drawmaha nearly eight a side. A strand of grains runs
 * from each game to the next: each was solved and graded before the next was started. The grains
 * run once, top to bottom, when the figure first comes into view, and then stand still.
 *
 * The page's generator writes each game's name, size and grade as a list item and its count of
 * information sets in `data-infosets`; with no JavaScript that list is the figure. This module
 * draws the planes from those counts, sets each item beside its plane, and ties a plane to the
 * table row of the same game: pointing at either lights the other.
 */
import { INK, clock, drawNode, drawPlane, ease, grainBatch, makeGrains, planeAt, stage, strand } from './strands.js'

/** The figure's design width and one grid square at that width, in CSS px. */
const W = 652, CELL = 30
/** Grains on a link for each grid square of the game it arrives at. */
const PER_SQUARE = 10
/** px a second of the one run, at the design size, and the last stretch over which a grain eases to rest. */
const SPEED = 56, LAND = 26
/** Seconds before the run starts once the figure is seen. */
const WAIT = 0.5
/** px between a plane's near corner and the right edge of its words. */
const GAP = 22

/** In: a game's count of information sets. Out: its plane's side in grid squares, 1 + log10. */
export const squares = (infosets) => 1 + Math.log10(Math.max(1, infosets))

/**
 * In: the games' information-set counts top to bottom, the host's width, the width of each game's
 * words and the height of the tallest, in CSS px.
 * Out: `{ k, height, planes: [{ x, y, side, n }] }`: the scale of a grid square against its design
 * 30 px, the figure's height, and each plane's near-left corner, side in px and grid count.
 * The planes step down and to the right, each clear of the one above. Words never shrink, so on a
 * narrow host the planes give them room: the squares get smaller, and a row is never closer to the
 * one above than the words are tall.
 */
export function layout(counts, width, words, tall = 62) {
  const sides = counts.map((n) => CELL * squares(n))
  const xs = [150]
  for (let i = 1; i < sides.length; i++) xs.push(xs[i - 1] + 26 + 0.15 * sides[i])
  const last = sides.length - 1, reach = xs[last] + 1.52 * sides[last]
  // a fixed point: the words set how far right the planes start, what is left sets their scale
  let k = Math.min(1, width / W), shift = 0
  for (let pass = 0; pass < 6; pass++) {
    shift = Math.max(0, ...words.map((w, i) => w + GAP * Math.max(k, 0.6) - xs[i] * k))
    k = Math.min(1, (width - 2 - shift) / reach)
  }
  k = Math.max(0.2, k)
  const ys = [Math.max(52 * k, 0.4 * tall + 2)]
  for (let i = 1; i < sides.length; i++) ys.push(ys[i - 1] + Math.max(tall + 10, 80 * k, (0.18 * sides[i - 1] + 44 + 0.45 * sides[i]) * k))
  const planes = sides.map((side, i) => ({ x: shift + xs[i] * k, y: ys[i], side: side * k, n: Math.max(1, Math.round(squares(counts[i]))) }))
  const low = planes[last]
  return { k, planes, height: Math.max(low.y + 0.2 * low.side + 14, low.y + 0.6 * tall + 4) }
}

/**
 * In: a link's length in px, where a grain rests along it (0 to 1), the seconds since the link
 * began and the speed in px a second. Out: how far along the link the grain is, in px; negative
 * before it has left.
 * Grains that rest furthest leave first and all travel at one even speed, so the strand draws
 * itself out of the game above; each eases over its last stretch and never overshoots its place.
 */
export function travelled(length, rest, seconds, speed) {
  const target = rest * length, leaves = ((1 - rest) * 0.6 * length) / speed
  const u = (seconds - leaves) * speed
  if (u <= 0) return -1
  const land = Math.min(LAND, target)
  return u < target - land ? u : target - land * Math.exp(-(u - (target - land)) / Math.max(land, 1e-6))
}

/** In: a point and a four-cornered shape. Out: whether the point is inside it. */
function inside(x, y, quad) {
  let odd = false
  for (let i = 0, j = quad.length - 1; i < quad.length; j = i++) {
    const [xi, yi] = quad[i], [xj, yj] = quad[j]
    if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) odd = !odd
  }
  return odd
}

/**
 * In: the figure's host, as the generator wrote it. Out: `{ destroy() }`.
 * Draws one plane a game from the counts in the markup, sets each game's words to the left of its
 * plane, runs the grains from game to game once, and keeps planes and table rows lit together.
 */
export function mountBenchmarksFigure(host) {
  if (host.dataset.live !== undefined) return { destroy() {} }
  const list = host.querySelector('[data-part="games"]'), items = [...(list?.children ?? [])]
  const counts = items.map((el) => Number(el.dataset.infosets) || 1)
  const rows = host.dataset.rows ? document.querySelector(host.dataset.rows) : null
  if (!items.length) return { destroy() {} }

  host.dataset.live = ''
  host.style.position = 'relative'
  Object.assign(list.style, { display: 'contents' })
  items.forEach((el) => Object.assign(el.style, { position: 'absolute', margin: '0', whiteSpace: 'nowrap', textAlign: 'right' }))
  const { ctx, size } = stage(host)
  const batch = grainBatch(), at = new Float32Array(4)
  const sets = counts.slice(1).map((n, i) => makeGrains(Math.round(PER_SQUARE * squares(n)), i + 3, { spread: 2.6 }))
  const lit = counts.map(() => 0)
  let width = 0, height = 0, geo = null, planes = [], links = [], starts = [], ends = 0, key = null

  /** Reads the host's width and the words' widths, and places every plane, link and list item for them. */
  function place() {
    width = host.clientWidth
    if (!width) return
    geo = layout(counts, width, items.map((el) => el.offsetWidth), Math.max(...items.map((el) => el.offsetHeight)))
    height = geo.height
    const k = geo.k
    planes = geo.planes.map((p) => { const to = planeAt(p.x, p.y, p.side, p.side); return { ...p, to, centre: to(0.5, 0.5), quad: [to(0, 0), to(1, 0), to(1, 1), to(0, 1)] } })
    links = planes.slice(0, -1).map((p, i) => {
      const [x, y] = p.centre, [u, v] = planes[i + 1].centre
      return strand([x, y], ['C', x + (60 + i * 30) * k, y + 10 * k, u + 20 * k, v - (70 + i * 20) * k, u, v])
    })
    // a link begins when the one above has brought its first grains home
    starts = []; let t = WAIT
    for (const link of links) { starts.push(t); t += link.length / (SPEED * k) }
    ends = t + 3
    items.forEach((el, i) => { el.style.right = `${width - planes[i].x + GAP * Math.max(k, 0.6)}px`; el.style.top = `${planes[i].y - 0.4 * el.offsetHeight}px` })
    host.style.height = `${height}px`
    size(width, height)
    time.wake()
  }

  /**
   * In: seconds since the last frame (0 for the still) and seconds of motion shown so far.
   * Draws one frame: the planes, the links as hairlines, each grain as far as the run has carried
   * it (at rest in the still), and a node on every game. Out: false once the run is over and no
   * plane is changing, so the clock sleeps until a pointer wakes it.
   */
  function frame(dt, t) {
    if (!geo) return true
    const k = geo.k, now = time.still ? Infinity : t
    let moving = now < ends
    planes.forEach((p, i) => { const target = key !== null && items[i].dataset.game === key ? 1 : 0; lit[i] = ease(lit[i], target, dt); if (lit[i] !== target) moving = true })
    ctx.clearRect(0, 0, width, height)
    planes.forEach((p, i) => drawPlane(ctx, p.to, p.n, p.n, { lit: lit[i] }))
    ctx.lineWidth = 0.75; ctx.strokeStyle = `rgb(${INK.lit.join(', ')})`
    ctx.beginPath(); links.forEach((link) => link.trace(ctx)); ctx.stroke()
    const grow = Math.max(k, 0.8)
    links.forEach((link, j) => {
      const g = sets[j], since = now - starts[j]
      for (let i = 0; i < g.n; i++) {
        const s = since === Infinity ? g.rest[i] * link.length : travelled(link.length, g.rest[i], since, SPEED * k)
        if (s < 0) continue
        link.at(s, at)
        batch.add(at[0] + at[2] * g.off[i] * k, at[1] + at[3] * g.off[i] * k, g.r[i] * grow, g.ink[i] * Math.min(1, s / 8))
      }
    })
    batch.fill(ctx, INK.grain)
    planes.forEach((p) => drawNode(ctx, p.centre[0], p.centre[1], Math.max(k, 0.75)))
    return moving
  }
  const time = clock(host, frame)

  /** In: a game's key or null. Out: nothing; that game's plane, list item and table rows are the lit ones. */
  function light(next) {
    if (next === key) return
    key = next
    const mark = (el) => { if (el.dataset.game === key) el.dataset.lit = ''; else delete el.dataset.lit }
    items.forEach(mark)
    rows?.querySelectorAll('[data-game]').forEach(mark)
    time.wake()
  }
  const onMove = (e) => {
    const box = host.getBoundingClientRect(), x = e.clientX - box.left, y = e.clientY - box.top
    const hit = planes.findIndex((p) => inside(x, y, p.quad))
    const item = e.target.closest?.('[data-game]')
    light(hit >= 0 ? items[hit].dataset.game : item && host.contains(item) ? item.dataset.game : null)
  }
  const onLeave = () => light(null)
  const onRow = (e) => light(e.target.closest?.('[data-game]')?.dataset.game ?? null)
  host.addEventListener('pointermove', onMove); host.addEventListener('pointerleave', onLeave)
  for (const type of ['pointerover', 'focusin']) rows?.addEventListener(type, onRow)
  for (const type of ['pointerleave', 'focusout']) rows?.addEventListener(type, onLeave)

  const resize = new ResizeObserver(() => { if (host.clientWidth !== width) place() })
  resize.observe(host)
  place()
  // the words' widths depend on their fonts; place once more when they are in
  document.fonts?.ready.then(place)

  /** Stops the clock, the observer and every listener; the markup stays as it was laid out. */
  function destroy() {
    time.stop(); resize.disconnect()
    host.removeEventListener('pointermove', onMove); host.removeEventListener('pointerleave', onLeave)
    for (const type of ['pointerover', 'focusin']) rows?.removeEventListener(type, onRow)
    for (const type of ['pointerleave', 'focusout']) rows?.removeEventListener(type, onLeave)
  }
  return { destroy }
}

if (typeof document !== 'undefined') document.querySelectorAll('[data-figure="four-planes"]').forEach((host) => mountBenchmarksFigure(host))
