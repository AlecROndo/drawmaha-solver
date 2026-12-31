/**
 * The map at the head of the research page: the five areas as five thin square sheets stepping down from
 * left to right, the fourteen experiments as status marks on their area's sheet, and dots travelling from
 * each experiment to the ones that grew out of it (the data's `from`): fine grains at one even speed, a current and not a string of beads. It is an index: a sheet's name goes
 * to that area, a mark opens that experiment, and pointing at a mark names it and what it grew out of.
 * The sheets are the home figure's (same projection, the same hairline frame, ticks and two faint grid hues, the
 * same fine grains); the picture and its job are not. Two fine lines cross on a sheet through the experiment
 * being read, as they cross on the home's planes where a hand's activity is centred.
 * The grains move only while the map is on screen, and not at all under reduced motion.
 */
import { areas, experiments, type Experiment } from '../core/research'
import { h } from './dom'

const YAW = 30 * Math.PI / 180, TILT = 0.38
const AX = Math.cos(YAW), AY = Math.sin(YAW) * TILT, BX = -Math.sin(YAW), BY = Math.cos(YAW) * TILT
/** px a second every grain travels along its link, whatever the link's length, and the px of link per grain: a long link holds more grains, not faster ones */
const DRIFT = 22, EVERY = 4
/** a grain's radius in px, smallest and largest (finer than the home figure's 0.68 to 1.22), and how far to either side of its link it rides: a fine current, dense at the core */
const FINE = 0.55, COARSE = 0.98, ACROSS = 2.2
/** the two faint hues of a sheet's two grid directions and ink, as on the home figure's planes */
const HUE_U = '104, 92, 156', HUE_V = '164, 128, 58', INK = '16, 20, 26'
/** grain colours, as on the home figure: ink with a hint of blue, and the accent blue with a little more chroma, for the grains of the area pointed at */
const GRAIN = 'rgb(12, 20, 34)', GRAIN_MINE = 'rgb(29, 86, 233)'
const REST = 'Dots run from each experiment to the ones that grew out of it.'

/** The map. `mark` shows where the reader is: 'a:<area id>' or 'e:<experiment id>'. */
export interface Head { el: HTMLElement; mark(key: string): void }

/** In: 0 to 1. Out: the same, eased at both ends. */
const smooth = (t: number): number => t * t * (3 - 2 * t)

/**
 * In: the experiments of an area in page order, how to draw a status mark, and an experiment's short name.
 * Out: the map, laying itself out to its box's width.
 */
export function createHead(inArea: (areaId: string) => Experiment[], glyph: (status: Experiment['status']) => Node, short: (e: Experiment) => string): Head {
  const canvas = h('canvas', { class: 'hd-canvas', 'aria-hidden': 'true' })
  const ctx = canvas.getContext('2d')!
  const say = h('p', { class: 'hd-say' }, REST)
  const names = areas.map((a) => h('a', { class: 'hd-area m-press', href: `#area-${a.id}`, tabindex: -1 }, a.name))
  const marks = new Map<string, HTMLAnchorElement>()
  for (const e of experiments) marks.set(e.id, h('a', { class: 'hd-mark', href: `#e=${e.id}`, tabindex: -1, 'aria-label': short(e) }, glyph(e.status)))
  // the map repeats the rail for the eye and the pointer; keyboard and screen readers use the rail
  const el = h('div', { class: 'hd', 'aria-hidden': 'true' }, canvas, ...names, ...marks.values(), say)
  const links = experiments.flatMap((e) => e.from.map((from) => ({ from, to: e.id, long: 0 })))
  const spot = new Map<string, [number, number]>()
  const centre: [number, number][] = areas.map(() => [0, 0])
  let W = 0, H = 0, S = 40, here = '', reading = '', lit = '', seen = false, frame = 0
  const still = matchMedia('(prefers-reduced-motion: reduce)')

  /** Out: the time the dots are drawn at, in seconds: now, or a fixed moment when motion is not wanted. */
  const clock = (): number => still.matches ? 0 : performance.now() / 1000

  /** Places the five sheets, the marks on them and the names under them for the box's present width. */
  function layout(): void {
    W = el.clientWidth
    if (!W) return
    const hw = Math.min(104, W / 7.65), drop = hw * 0.42
    S = hw / (AX - BX)
    const hh = S * (AY + BY)
    H = Math.round(18 + 2 * hh + 4 * drop + 26)
    const ratio = Math.min(2, devicePixelRatio || 1)
    canvas.width = W * ratio; canvas.height = H * ratio
    canvas.style.height = `${H}px`
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0)
    const step = Math.min(hw * 1.5, (W - 2 * hw - 4) / 4)
    areas.forEach((a, i) => {
      const cx = 2 + hw + i * step, cy = 18 + hh + i * drop
      centre[i] = [cx, cy]
      // a name hangs under its sheet's near-left edge, which falls to the right: low enough that the edge has passed over the name's last letter
      names[i].style.transform = `translate(${(cx - hw).toFixed(1)}px, ${(cy + (BY - AY) * S + names[i].offsetWidth * AY / AX + 6).toFixed(1)}px)`
      const here = inArea(a.id).slice().sort((x, y) => x.date.localeCompare(y.date)), gap = Math.min(0.62, 1.5 / Math.max(1, here.length - 1))
      here.forEach((e, k) => {
        const u = (k - (here.length - 1) / 2) * gap, v = (k % 2 ? 0.34 : -0.34) * (here.length > 1 ? 1 : 0)
        const at: [number, number] = [cx + (u * AX + v * BX) * S, cy + (u * AY + v * BY) * S]
        spot.set(e.id, at)
        marks.get(e.id)!.style.transform = `translate(${at[0].toFixed(1)}px, ${at[1].toFixed(1)}px)`
      })
    })
    // experiments with no parent among the fourteen start from just above their own mark
    for (const l of links) if (!spot.has(l.from)) { const to = spot.get(l.to)!; spot.set(`${l.from}>${l.to}`, [to[0] - S * 0.5, Math.max(4, to[1] - S * 1.1)]) }
    // each link's length on screen, so its grains can keep one speed and one spacing
    for (const l of links) {
      l.long = 0
      for (let k = 1, a = along(l, 0); k <= 32; k++) { const b = along(l, k / 32); l.long += Math.hypot(b[0] - a[0], b[1] - a[1]); a = b }
    }
    draw(clock())
  }

  /** In: a link and how far along it (0 to 1). Out: that place: down evenly, across in one S (level at both ends), with a low arc. */
  function along(l: { from: string; to: string }, t: number): [number, number] {
    const a = spot.get(l.from) ?? spot.get(`${l.from}>${l.to}`)!, b = spot.get(l.to)!
    const hop = 8 + Math.abs(b[0] - a[0]) * 0.06
    return [a[0] + (b[0] - a[0]) * smooth(t), a[1] + (b[1] - a[1]) * t - Math.sin(Math.PI * t) * hop]
  }

  /**
   * In: a sheet's index. Draws it as the home figure draws a plane: a white square in projection, a 4 × 4 grid whose
   * two directions carry two faint hues, a hairline frame (blue for the area being read) with ticks on its near edges, all finer than the home's because the sheet is smaller,
   * and two fine lines crossing through the experiment being read, if it is on this sheet.
   */
  function sheet(i: number): void {
    const [cx, cy] = centre[i]
    const corner = (u: number, v: number): [number, number] => [cx + (u * AX + v * BX) * S, cy + (u * AY + v * BY) * S]
    const seg = (a: [number, number], b: [number, number]) => { ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]) }
    const square = () => {
      ctx.beginPath()
      const p = [corner(-1, -1), corner(1, -1), corner(1, 1), corner(-1, 1)]
      ctx.moveTo(p[0][0], p[0][1]); for (let k = 1; k < 4; k++) ctx.lineTo(p[k][0], p[k][1]); ctx.closePath()
    }
    const on = here === areas[i].id
    square(); ctx.fillStyle = on ? 'rgba(246, 248, 255, 0.92)' : 'rgba(255, 255, 255, 0.9)'; ctx.fill()
    // the home's planes are more than twice this size: at this size its 1 px lines would read as heavy, so every line here is finer and the frame lighter
    ctx.lineWidth = 0.6
    ctx.beginPath(); for (let k = -1; k <= 1; k++) seg(corner(k / 2, -1), corner(k / 2, 1))
    ctx.strokeStyle = `rgba(${HUE_U}, 0.24)`; ctx.stroke()
    ctx.beginPath(); for (let k = -1; k <= 1; k++) seg(corner(-1, k / 2), corner(1, k / 2))
    ctx.strokeStyle = `rgba(${HUE_V}, 0.28)`; ctx.stroke()
    ctx.beginPath(); for (let k = -2; k <= 2; k++) { seg(corner(k / 2, 1), corner(k / 2, 1.05)); seg(corner(1, k / 2), corner(1.05, k / 2)) }
    ctx.strokeStyle = `rgba(${INK}, 0.26)`; ctx.stroke()
    square(); ctx.lineWidth = 0.75; ctx.strokeStyle = on ? 'rgba(36, 86, 214, 0.9)' : `rgba(${INK}, 0.26)`; ctx.stroke()
    const at = reading && on ? spot.get(reading) : undefined
    if (at) {
      // the mark's place in the sheet's own coordinates, so the two lines run along the grid
      const dx = (at[0] - cx) / S, dy = (at[1] - cy) / S, det = AX * BY - BX * AY, u = (dx * BY - BX * dy) / det, v = (AX * dy - dx * AY) / det
      ctx.beginPath(); seg(corner(u, -1.06), corner(u, 1.06)); seg(corner(-1.06, v), corner(1.06, v))
      ctx.strokeStyle = `rgba(${INK}, 0.4)`; ctx.lineWidth = 0.6; ctx.stroke()
    }
  }

  /** In: a number. Out: its fractional part, 0 to 1: with an irrational multiplier, an even spread of fixed values, one per grain. */
  const frac = (x: number): number => x - Math.floor(x)

  /**
   * In: a link, its place in the list, the time in seconds and whether it is the one pointed at. Draws its grains as the
   * home figure draws its own: fine, of slightly different sizes and paces, each riding a fixed small distance to one
   * side of the link (most near it), all at one speed in px, with the same slow sway laid over the whole map.
   */
  function grains(l: { from: string; to: string; long: number }, n: number, time: number, mine: boolean): void {
    const count = Math.max(4, Math.round(l.long / EVERY)), trip = l.long / DRIFT
    for (let k = 0; k < count; k++) {
      const id = n * 61 + k + 1, pace = 0.94 + 0.12 * frac(id * 0.2718281828)
      const t = frac(time * pace / trip + frac(id * 0.4142135623)), p = along(l, t), q = along(l, Math.min(1, t + 0.02))
      const far = Math.hypot(q[0] - p[0], q[1] - p[1]) || 1
      // a soft bell across the link, gathered at both ends so the current leaves and arrives on the mark
      const side = (frac(id * 0.6180339887) + frac(id * 0.7548776662) + frac(id * 0.2360679775) - 1.5) / 1.5 * ACROSS * Math.sin(Math.PI * t)
      const fx = p[0] / 90, fy = p[1] / 90, sway = Math.sin(Math.PI * t) * 1.4
      const x = p[0] - (q[1] - p[1]) / far * side + Math.sin(fx * 2.1 + fy * 1.3 - time * 0.27) * sway
      const y = p[1] + (q[0] - p[0]) / far * side + Math.sin(fx * 1.7 - fy * 2.2 + time * 0.23 + 0.6) * sway * 0.5
      ctx.globalAlpha = smooth(Math.min(1, t / 0.12, (1 - t) / 0.12)) * (lit && !mine ? 0.2 : 0.84)
      ctx.beginPath(); ctx.arc(x, y, FINE + (COARSE - FINE) * frac(id * 0.3819660113) ** 2 + (mine ? 0.2 : 0), 0, Math.PI * 2); ctx.fill()
    }
    ctx.globalAlpha = 1
  }

  /** In: the time in seconds. Draws the whole map: sheets, the links as hairlines, and the grains flowing along them. */
  function draw(time: number): void {
    ctx.clearRect(0, 0, W, H)
    for (let i = 0; i < areas.length; i++) sheet(i)
    links.forEach((l, n) => {
      const mine = lit !== '' && (l.from === lit || l.to === lit)
      ctx.beginPath()
      for (let k = 0; k <= 32; k++) { const p = along(l, k / 32); if (k) ctx.lineTo(p[0], p[1]); else ctx.moveTo(p[0], p[1]) }
      ctx.strokeStyle = mine ? 'rgba(36, 86, 214, 0.55)' : `rgba(${INK}, ${lit ? 0.06 : 0.13})`
      ctx.lineWidth = 0.75; ctx.stroke()
      ctx.fillStyle = mine ? GRAIN_MINE : GRAIN
      grains(l, n, time, mine)
    })
  }

  /** One frame of the flow, and the next one asked for while the map is on screen and motion is wanted. */
  function tick(now: number): void {
    frame = 0
    draw(now / 1000)
    if (seen && !still.matches && !document.hidden) frame = requestAnimationFrame(tick)
  }
  /** Starts the flow if it should be running and is not. */
  const wake = (): void => { if (!frame && seen && !still.matches && !document.hidden) frame = requestAnimationFrame(tick) }

  /** In: an experiment's id, or '' for none. Out: nothing. Lights its links and says what it is and where it came from. */
  function point(id: string): void {
    lit = id
    const e = experiments.find((x) => x.id === id)
    const from = e?.from.map((f) => experiments.find((x) => x.id === f)).filter((x) => !!x).map((x) => short(x!))
    say.textContent = e ? `${short(e)}${from!.length ? `, grew out of ${from!.join(' and ')}` : ', a starting point'}` : REST
    if (!frame) draw(clock())
  }
  for (const [id, mark] of marks) {
    mark.addEventListener('pointerenter', () => point(id))
    mark.addEventListener('pointerleave', () => point(''))
  }

  // one frame later, because laying out changes the box's height, which the observer would report again
  new ResizeObserver(() => { if (el.clientWidth !== W) requestAnimationFrame(layout) }).observe(el)
  new IntersectionObserver((entries) => { seen = entries[0].isIntersecting; wake() }).observe(el)
  document.addEventListener('visibilitychange', wake)
  still.addEventListener('change', wake)
  return {
    el,
    mark(key) {
      const [kind, id] = key.split(':')
      const e = kind === 'e' ? experiments.find((x) => x.id === id) : undefined
      here = e ? e.angle : kind === 'a' ? id : ''
      reading = e ? e.id : ''
      for (const [k, m] of marks) m.toggleAttribute('aria-current', k === e?.id)
      names.forEach((n, i) => n.toggleAttribute('aria-current', areas[i].id === here))
      if (!frame && W) draw(clock())
    },
  }
}
