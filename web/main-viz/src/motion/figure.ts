/**
 * The home figure: a hand of cards at the top, the demonstration network's two hidden layers as two square
 * planes, and one answer (bet or check) at the bottom. Fine grains fall from the cards through the layers as currents.
 * It is drawn as a figure in a paper would be: hairlines, small crisp marks, ink on white, colour only where it means something.
 *
 * Everything that moves is read from the real network in `net.ts`, at the moment of training the scroll
 * position points to:
 *   - which unit a grain passes through is drawn from the real weights for the hand on screen: among the units
 *     that are on, along each card's or unit's two strongest lines, in proportion to the fourth power of the weight,
 *     so a few lines carry the grains and read as currents. Which lines are strongest is the network's; how sharply
 *     they are favoured is the drawing's. Those same lines are drawn as hairlines, as dark as their share of grains;
 *   - the share of grains that end at BET is the network's bet frequency for that hand;
 *   - how wide a current is, and how far it sways, is the run's mean error, from 1 at the start of the run to 0 at its end;
 *   - blue grains travel back up in proportion to this hand's miss, through the units backpropagation blames, and
 *     the lines they travel are drawn as blue hairlines, as dark as their share of the corrections;
 *   - a unit's mark is its output for this hand; the two fine lines on a plane cross where that activity is centred;
 *   - the thread on layer 2 is the run's error wound in around that crossing: its distance from the crossing is the
 *     error left, so it curls to rest there as training settles.
 * What the scroll's six steps show of that state is `story.ts`'s: which moment of the run, whether the backward pass is
 * drawn (not before the gradient step), the fall dimmed under it at that step, the thin strands quietened once it is trained, and the whole drawing stepped back behind the real grades.
 * Those four are emphasis, stated as drawing: they never change a route, a count or the printed answer.
 * Every grain moves at one even speed along its path, whatever the path's shape. One fixed parallel projection is
 * used for every plane, so all edges agree. Nothing here trains: the worker does, and `run.ts` hands back the
 * network at any moment. When it may draw is `frames.ts`'s (on screen, tab showing, motion wanted: under
 * `prefers-reduced-motion` it stands still and the scroll still sets its moment, also when that is switched
 * while the page is open). If the table or the worker fails, it takes itself out of the page and says so.
 */
import { card, type Card } from '../core'
import { findExample, loadExamples, type TrainingSet } from './examples'
import { createFrames, REDUCED, type Frames } from './frames'
import { H, IN, OFFSET, forward, newPass } from './net'
import { newMoment, startRun, type Run } from './run'
import { STEPS, stepAt, stepFor, storyAt, type Scene } from './story'

export interface FigureOptions {
  /** the box the figure is fitted to */
  frame: HTMLElement
  /** every frame the smoothed scroll position changes, 0 to 1: captions are placed from this */
  onScroll: (p: number) => void
  /** the scroll crossed into beat n (0 to 5) */
  onStage: (stage: number) => void
  /** once: the whole run is recorded and the arrival's play-through of it is over, so the page may say the network has trained */
  onTrained: () => void
  /** the answer on screen changed: the network's bet frequency and the table's for this hand, each in whole percent */
  onAnswer: (bet: number, table: number) => void
  /** the table could not be read or the training could not run: the figure has removed itself, and the page must stop describing it */
  onError: (message: string) => void
}

export interface FigureHandle {
  /** Takes the figure out: no frame, listener, observer or worker is left, and what it added to the host is removed. */
  destroy(): void
  /** drives the story from a tall element's passage through the viewport */
  bindScroll(track: HTMLElement): void
  /**
   * For the browser check (`scripts/site/home_landing_check.mjs`): the last quarter of the last leg now. `stretch`: every
   * grain on it, faded or not; `bet`, `check`: the visible ones, by the answer they are nearest; `wrong`: how many of
   * those wear the other answer's colour; `printed`: the bet frequency under BET, 0 to 1; `clock`: the figure's own seconds,
   * which run slower than the wall's when frames are late.
   */
  landing(): { stretch: number; bet: number; check: number; wrong: number; printed: number; clock: number }
}

/** training steps in the recorded run, and its seed, so the first paint is the same for everyone */
const TOTAL = 12000
const SEED = 7
/** grains falling from the cards to the answer, and grains carrying the correction back up (at most; their number shown is the miss) */
const DOWN = 2000
const UP = 600
/** px a second along its path, at the design size (1440 × 900), for a falling grain and for a correction. Every grain keeps this speed the whole way: Reach's grains measure 52 px/s, uniform. */
const SPEED = 62
const RISE = 80
/** how fast a stream bends over to a new route (rad/s of a critically damped spring: about 6 / BEND seconds to get there): at rest, while the run is playing or being scrolled (so the scatter gathers into paths as it trains, not seconds later), and for the last stop, which a grain must reach before it lands */
const BEND = 1.4, BEND_TRAINING = 5, BEND_LAST = 2.8
/** the example hands shown in turn: three held cards, then the board card. Each has a clear answer in the table (bet, check, bet, check ...), and the trained network lands within five points of it. */
const HANDS = ['6h3c2h|6d', '6c4h2d|3h', '5h5c3d|3h', '5d3c2h|4d', '5d4h4d|4c', '6d6c5h|3c']
/** seconds the arrival's play-through of the run takes */
const INTRO = 4.2
/** How many of a unit's lines carry grains: its strongest few. */
const KEEP = 2
/** seconds one hand stays before the next is dealt: about one whole trip, so a hand's currents are seen complete */
const HAND_EVERY = 12
/** the one projection every plane shares: a square sheet lying flat, turned 30° so one side faces the reader, seen from above. AX..BY are the screen directions of the sheet's two axes. */
const YAW = 30 * Math.PI / 180
const TILT = 0.38
const AX = Math.cos(YAW), AY = Math.sin(YAW) * TILT, BX = -Math.sin(YAW), BY = Math.cos(YAW) * TILT
/** how far from the plane's centre the outer units sit, as a share of its half-side */
const SPREAD = 5 / 6
/** units along one side of a plane: 36 units are a 6 × 6 lattice */
const SIDE = 6
/** how much of what lies under a plane shows through it; a grain dims to this as it lands, so passing through is seamless */
const UNDER = 0.42
/** the two faint hues of a plane's two grid directions (a muted violet and a muted ochre: neither bet red, check green nor the correction's blue), and ink */
const HUE_U = '104, 92, 156', HUE_V = '164, 128, 58', INK = '16, 20, 26'
/**
 * In: ink, bet red, check green and the correction's blue, each `[r, g, b]`. Out: ten `r, g, b` strings: ink, four
 * steps from ink to the red, four from ink to the green, and the blue.
 * A grain or a last-leg line picks its colour by index here, so an answer's colour comes on in the same four steps for both.
 */
function tones(ink: number[], bet: number[], check: number[], blue: number[]): string[] {
  const out = [ink.join(', ')]
  for (const to of [bet, check]) for (let i = 1; i <= 4; i++) out.push(ink.map((c, k) => Math.round(c + (to[k] - c) * i / 4)).join(', '))
  return [...out, blue.join(', ')]
}
/** line colours: the site's ink, bet red (`--bet`), check green (`--check`) and accent blue */
const TONES = tones([16, 20, 26], [203, 69, 39], [15, 127, 114], [36, 86, 214])
/** grain colours: the same four hues with a little more chroma (ink only a hint of blue), so a 1 px grain still shows its colour */
const GRAIN_TONES = tones([12, 20, 34], [218, 64, 29], [3, 132, 117], [29, 86, 233])
/** the thread on layer 2: how far from the crossing it starts when the error is whole (share of the plane's half-side), and how many turns it makes on the way in */
const THREAD = { far: 0.62, turns: 1.75 } as const
/** how far down its last leg a grain can still change answer; past it, it finishes where it was going or fades */
const COMMIT = 0.3
/** steps of opacity a grain can be drawn at: grains of one tone and one step are filled as one path */
const LEVELS = 12
/** radius of the mark of a unit that is fully on, as a share of the plane's half-side */
const MARK = 0.036
/** how far the falling grains dim at the gradient step, so the corrections rising through them are what is seen */
const HUSH = 0.86
/** at the gradient step a correction is drawn this much larger, with a tail this long behind it (px at the design size): its tail points back down, so its way up reads at a glance */
const SWELL = 0.5, TAIL = 11
/** how far the drawing fades once the page has gone on to the real strategies */
const STAND_BACK = 0.68
/** once trained, a strand carrying under this share of the grains is quietened in proportion, by at most `QUIET_BY` */
const QUIET_UNDER = 0.1, QUIET_BY = 0.92
/** how fast the story plays to the step the scroll has chosen (rad/s of a critically damped spring: one step takes a little over a second, starting and ending softly) */
const FOLLOW = 3.2

/** In: three numbers. Out: the middle one. */
const clamp = (x: number, lo = 0, hi = 1): number => Math.min(hi, Math.max(lo, x))
/** In: 0 to 1. Out: 0 to 1, flat at both ends (Hermite). Every fade uses it. */
const smooth = (t: number): number => t * t * (3 - 2 * t)
/** In: 0 to 1. Out: 0 to 1, flatter at both ends: the arrival's play-through of the run starts and ends gently. */
const settle = (t: number): number => t * t * t * (t * (t * 6 - 15) + 10)
/** the share of a leg, at each end, that a grain runs straight down: what carries it upright through a plane */
const UPRIGHT = 0.1
/**
 * In: how far down a leg, 0 to 1. Out: how far across to the next stop, 0 to 1: straight down for the first
 * tenth, one S, straight down for the last tenth. The grains and the weight lines share it, so a grain rides its line.
 */
const bend = (t: number): number => smooth(clamp((t - UPRIGHT) / (1 - 2 * UPRIGHT)))
/** In: how far down a leg, 0 to 1. Out: the slope of `bend` there, which a grain needs to keep an even speed along the curve. */
const bendSlope = (t: number): number => { const u = clamp((t - UPRIGHT) / (1 - 2 * UPRIGHT)); return 6 * u * (1 - u) / (1 - 2 * UPRIGHT) }

/** A value that follows a target without overshoot: position and speed of a critically damped spring. */
interface Spring { x: number; v: number }

/**
 * In: a spring, its target, the time step in seconds, and a stiffness (rad/s; it settles in about 6 / omega seconds).
 * Out: nothing; the spring has moved. The exact solution, so 60 Hz and 120 Hz screens draw the same motion
 * and a wheel's 100 px lumps arrive as one soft move.
 */
function follow(s: Spring, target: number, dt: number, omega: number): void {
  const d = s.x - target, e = Math.exp(-omega * dt), t = (s.v + omega * d) * dt
  s.x = target + (d + t) * e
  s.v = (s.v - omega * t) * e
}

/**
 * In: weights (not negative) at w[at .. at+n-1] and a number q in [0, 1). Out: the index (0 to n-1) whose slice of the total holds q.
 * Each grain keeps its own q for life, so when a weight changes a little only the grains at a slice's edge
 * change unit, and the stream rearranges gradually instead of reshuffling.
 */
function pick(w: Float32Array, at: number, n: number, q: number): number {
  let total = 0
  for (let i = 0; i < n; i++) total += w[at + i]
  if (!(total > 1e-12)) return Math.min(n - 1, Math.floor(q * n))
  let run = 0
  const want = q * total
  for (let i = 0; i < n; i++) { run += w[at + i]; if (want < run) return i }
  return n - 1
}

/**
 * In: weights (not negative) at w[at .. at+n-1] and how many to keep. Out: nothing; all but the `keep` largest are set to zero,
 * so a stream of grains follows a unit's few strongest lines and the weak ones carry none.
 */
function strongest(w: Float32Array, at: number, n: number, keep: number): void {
  let floor = 0
  for (let round = 0; round < keep; round++) {
    let best = 0
    for (let i = 0; i < n; i++) if (w[at + i] > best && (round === 0 || w[at + i] < floor)) best = w[at + i]
    if (best === 0) return
    floor = best
  }
  for (let i = 0; i < n; i++) if (w[at + i] < floor) w[at + i] = 0
}

/**
 * A set of grains, one row per grain in flat arrays so a frame allocates nothing.
 * `q` (4 a grain) decides its route for life. `leg` (0 cards to layer 1, 1 layer 1 to layer 2, 2 layer 2 to the answer)
 * and `t` (0 to 1 down that leg) say where it is. `way` (6 a grain) is where its three stops are on screen right
 * now (x, y on layer 1, on layer 2, at the answer) and `vel` how fast each is gliding. `route` (4 a grain) is card,
 * unit on layer 1, unit on layer 2, answer (0 bet, 1 check). `nx`, `ny` are its fixed place across its stream
 * (-1 to 1, most near 0), `pace` its speed as a share of the set's, `r` its radius in CSS px, `rank` (0 to 1) the
 * order in which corrections appear as the miss grows, and `show` how visible it is.
 */
interface Grains {
  n: number
  q: Float32Array; leg: Int8Array; t: Float32Array
  way: Float32Array; vel: Float32Array; route: Int16Array
  nx: Float32Array; ny: Float32Array; pace: Float32Array; r: Float32Array; rank: Float32Array; show: Float32Array
}

/**
 * In: how many, a number that keeps two sets apart, and the smallest and largest radius in CSS px. Out: that many grains.
 * Routes and starting places are spread evenly (low-discrepancy sequences), so the grains show the real
 * proportions about as well as their number can and a stream starts out evenly filled from card to answer.
 */
function makeGrains(n: number, salt: number, small: number, large: number): Grains {
  const g: Grains = {
    n, q: new Float32Array(4 * n), leg: new Int8Array(n), t: new Float32Array(n),
    way: new Float32Array(6 * n), vel: new Float32Array(6 * n), route: new Int16Array(4 * n),
    nx: new Float32Array(n), ny: new Float32Array(n), pace: new Float32Array(n), r: new Float32Array(n), rank: new Float32Array(n), show: new Float32Array(n),
  }
  const roots = [0.8566748838545029, 0.7338918566271260, 0.6287067210378087, 0.5385972572236101]
  const frac = (x: number) => x - Math.floor(x)
  for (let i = 0; i < n; i++) {
    const k = i + 1 + salt
    for (let c = 0; c < 4; c++) g.q[4 * i + c] = frac(k * roots[c])
    const at = frac(k * 0.4142135623) * 3
    g.leg[i] = Math.min(2, Math.floor(at)); g.t[i] = at - g.leg[i]
    // a soft bell across the stream: a dense core and a feathered edge, no ruled side
    g.nx[i] = (frac(k * 0.6180339887) + frac(k * 0.7548776662) + frac(k * 0.2360679775) - 1.5) / 1.5
    g.ny[i] = (frac(k * 0.5698402910) + frac(k * 0.3247179572) + frac(k * 0.8191725134) - 1.5) / 1.5
    g.pace[i] = 0.95 + 0.1 * frac(k * 0.2718281828)
    g.r[i] = small + (large - small) * frac(k * 0.3819660113) ** 2
    g.rank[i] = frac(k * 0.7071067812)
  }
  return g
}

/**
 * In: the element to draw in, and options. Out: the handle.
 * Loads the training set, starts the worker's run, builds one canvas and a few labels inside the host and
 * draws them every frame. The home page adds only words.
 */
export function createGradientFigure(host: HTMLElement, options: FigureOptions): FigureHandle {
  /** whether the visitor asks for less motion, read whenever it matters: it can be switched while the page is open */
  const motion = matchMedia(REDUCED)
  host.classList.add('gf')

  const canvas = document.createElement('canvas')
  canvas.className = 'gf-canvas'
  canvas.setAttribute('aria-hidden', 'true')
  const labels = document.createElement('div')
  labels.className = 'gf-labels'
  const out = (action: string, name: string) => `<div class="gf-out" data-action="${action}" aria-hidden="true"><span class="gf-out-name">${name}</span><span class="gf-out-pct">50%</span><span class="gf-out-bar"><i></i><b></b></span><span class="gf-out-table"></span></div>`
  labels.innerHTML = `
    <div class="gf-cards" aria-hidden="true">
      <span class="gf-cap gf-cap-hand">your hand</span><span class="gf-cap gf-cap-board">board</span>
      <div class="gf-card"><b></b><i></i></div><div class="gf-card"><b></b><i></i></div><div class="gf-card"><b></b><i></i></div><div class="gf-card gf-card-board"><b></b><i></i></div>
    </div>
    <span class="gf-layer" aria-hidden="true">layer 1</span><span class="gf-layer" aria-hidden="true">layer 2</span>
    ${out('bet', 'Bet')}${out('check', 'Check')}
    <p class="gf-meter" aria-hidden="true"></p>
    <div class="gf-tools"><button type="button" class="gf-tool m-press">Another hand</button></div>
    <p class="gf-say" role="status"></p>`
  host.append(canvas, labels)
  const ctx = canvas.getContext('2d')!
  const cardEls = [...labels.querySelectorAll<HTMLElement>('.gf-card')]
  const capEls = [...labels.querySelectorAll<HTMLElement>('.gf-cap')]
  const layerEls = [...labels.querySelectorAll<HTMLElement>('.gf-layer')]
  const outEls = [...labels.querySelectorAll<HTMLElement>('.gf-out')]
  const pctEls = outEls.map((o) => o.querySelector<HTMLElement>('.gf-out-pct')!)
  const tableEls = outEls.map((o) => o.querySelector<HTMLElement>('.gf-out-table')!)
  const meterEl = labels.querySelector<HTMLElement>('.gf-meter')!
  const sayEl = labels.querySelector<HTMLElement>('.gf-say')!
  const tool = labels.querySelector<HTMLButtonElement>('.gf-tool')!
  const toolsEl = labels.querySelector<HTMLElement>('.gf-tools')!

  // ---- what the figure knows ----
  let set: TrainingSet | null = null
  let run: Run | null = null
  /** the run's mean error at each record, made to only fall, so scroll can be spread evenly over "getting better" */
  let fallCurve: Float32Array | null = null
  const moment = newMoment(), pass = newPass()
  const on = new Uint8Array(4)
  let hold: Card[] = [], board: Card = card('6h'), handIndex = 0, example = -1, handClock = 0
  /** the network's bet frequency and the table's for the hand on screen, the run's mean error in points, and the same at step 0 and at the run's end */
  let bet = 0.5, tableBet = 0.5, off = 0, offStart = 1, offEnd = 0, barShown = '', told = ''
  /** whether the page has been told the network is trained */
  let trained = false

  // ---- where things are (CSS px inside the host) ----
  let width = 0, height = 0, dpr = 1
  /** `scale` is the figure's size against its design size (1 at 1440 × 900): grains, speeds and the pointer's reach grow with it */
  let cx = 0, S = 100, scale = 1, cardW = 46, cardH = 64, yOut = 0
  const planeY = [0, 0]
  const cardX = new Float32Array(4), cardY = new Float32Array(4)
  const outX = new Float32Array(2)
  /** x, y on screen of every unit: layer 1's 36, then layer 2's */
  const unitXY = new Float32Array(4 * H)

  // ---- what moves ----
  const down = makeGrains(DOWN, 0, 0.68, 1.22), up = makeGrains(UP, 977, 0.92, 1.34)
  const scroll: Spring = { x: 0, v: 0 }
  let scrollTarget = 0, lastStage = -1, lastScroll = -1
  /** position in the recorded run, smoothed, and how loose the currents are (1 untrained, near 0 trained) */
  let position = 0, loose = 1
  const act = [new Float32Array(H), new Float32Array(H)]
  /** the share of falling grains on each line of each gap (card to unit, unit to unit, unit to answer), smoothed; `blame` is the same for the corrections; `counts` is this frame's tally for either */
  const lines = [new Float32Array(4 * H), new Float32Array(H * H), new Float32Array(H * 2)]
  const blame = [new Float32Array(4 * H), new Float32Array(H * H), new Float32Array(H * 2)]
  const counts = [new Float32Array(4 * H), new Float32Array(H * H), new Float32Array(H * 2)]
  /** what the scroll's place in the story asks the figure to show (`story.ts`) */
  let scene: Scene = STEPS[0]
  /** this frame's line weights a grain is drawn from: each card's into layer 1, each layer-1 unit's into layer 2 (filled when first asked for), and each layer-2 unit's back into layer 1 for the corrections */
  const fromCard = new Float32Array(4 * H), fromUnit = new Float32Array(H * H), backUnit = new Float32Array(H * H), blame2 = new Float32Array(H)
  const fromUnitAt = new Uint8Array(H), backUnitAt = new Uint8Array(H)
  /** where on each plane the hand's activity is centred now (plane coordinates, -1 to 1), followed softly: the two crossing lines meet there */
  const cross = [{ u: 0, v: 0 }, { u: 0, v: 0 }]
  /** how much of the run's error is left at the moment on screen, 1 at step 0 to 0 at the last step, from the curve that only falls: the thread's length */
  let left = 1
  /** 1 while the moment on screen is changing (the run playing, the reader scrolling), easing back to 0 at rest */
  let training = 0, positionBefore = 0
  const pointer = { x: 0, y: 0, tx: 0, ty: 0, on: 0, want: 0 }
  /** the arrival's own play-through, 0 to 1; 1 once it has run or been interrupted */
  let intro = motion.matches ? 1 : 0
  let clock = 0, last = 0, meterAt = 0, first = true
  /** when frames are drawn (set once everything they draw exists), and whether the figure has been taken out */
  let frames: Frames | null = null, gone = false

  /** In: a unit (0 to 35). Out: its place on its plane, each coordinate from -SPREAD to SPREAD. */
  const cell = (unit: number): [number, number] => [((unit % SIDE) / (SIDE - 1) * 2 - 1) * SPREAD, (Math.floor(unit / SIDE) / (SIDE - 1) * 2 - 1) * SPREAD]
  /** In: a layer (0 or 1) and a place on its plane (each coordinate -1 to 1). Out: [x, y] on screen, through the one shared projection. */
  const onPlane = (layer: number, u: number, v: number): [number, number] => [cx + (u * AX + v * BX) * S, planeY[layer] + (u * AY + v * BY) * S]

  /**
   * Fits the figure to its frame: cards on top, two planes of one size, the answer at the bottom.
   * Called on every resize; everything drawn afterwards reads these numbers, so nothing is placed twice.
   */
  function layout(): void {
    const hostBox = host.getBoundingClientRect()
    const box = options.frame.getBoundingClientRect()
    width = hostBox.width; height = hostBox.height
    dpr = Math.min(3, devicePixelRatio || 1)
    canvas.width = Math.round(width * dpr); canvas.height = Math.round(height * dpr)
    const left = box.left - hostBox.left, top = box.top - hostBox.top, W = box.width, tall = box.height
    const small = W < 520
    host.classList.toggle('gf-compact', small)
    cardW = Math.round(clamp(tall * 0.05, 28, 54)); cardH = Math.round(cardW * 1.36)
    cx = left + W / 2
    const yCards = top + 22
    yOut = top + tall - (small ? 104 : Math.max(88, tall * 0.118))
    const gapTop = tall * 0.085, gapMid = tall * 0.09, gapEnd = tall * 0.105
    const half = (yOut - gapEnd - (yCards + cardH + gapTop) - gapMid) / 4
    S = Math.min(half / (AY + BY), (W / 2 - 6) / (AX - BX), tall * 0.4 / (AX - BX))
    scale = clamp(S / 230, 0.7, 1.7)
    const hh = S * (AY + BY)
    // when the width, not the height, limits the planes, the spare height is shared between the three gaps
    const slack = (half - hh) * 4 / 3
    planeY[0] = yCards + cardH + gapTop + slack + hh
    planeY[1] = planeY[0] + 2 * hh + gapMid + slack
    for (let layer = 0; layer < 2; layer++) for (let j = 0; j < H; j++) { const [u, v] = cell(j), at = onPlane(layer, u, v); unitXY[(layer * H + j) * 2] = at[0]; unitXY[(layer * H + j) * 2 + 1] = at[1] }
    const gap = 6, apart = cardW * 0.7
    const row = 4 * cardW + 2 * gap + apart
    for (let i = 0; i < 4; i++) {
      const x = Math.round(cx - row / 2 + i * (cardW + gap) + (i === 3 ? apart - gap : 0))
      cardX[i] = x + cardW / 2; cardY[i] = yCards + cardH
      cardEls[i].style.cssText = `width:${cardW}px;height:${cardH}px;transform:translate(${x}px,${yCards}px);font-size:${cardW * 0.4}px`
    }
    capEls[0].style.transform = `translate(${Math.round(cx - row / 2)}px,${yCards - 21}px)`
    capEls[1].style.transform = `translate(${Math.round(cardX[3] - cardW / 2)}px,${yCards - 21}px)`
    const hw = S * (AX - BX)
    // a layer's name stands outside its plane's left corner, where no line or grain goes; if the frame has no room there, above that corner
    layerEls.forEach((el, i) => {
      const tipX = cx - hw, tipY = planeY[i] + (BY - AY) * S, wide = el.offsetWidth || 56, outside = tipX - 12 - wide >= left
      el.style.transform = outside ? `translate(${Math.round(tipX - 12 - wide)}px,${Math.round(tipY - 6)}px)` : `translate(${Math.round(tipX)}px,${Math.round(tipY - hh * 0.66 - 12)}px)`
    })
    const apartOut = Math.max(hw * 0.4, 64)
    outX[0] = cx - apartOut; outX[1] = cx + apartOut
    labels.style.setProperty('--gf-k', String(clamp(scale, 0.8, 1.5)))
    outEls.forEach((el, i) => { el.style.transform = `translate(${Math.round(outX[i])}px,${Math.round(yOut + 14 * scale)}px)` })
    meterEl.style.left = `${small ? 20 : Math.round(left)}px`
    // the one button sits beside the hand it changes; on a narrow frame it goes under the figure
    toolsEl.style.cssText = small ? '' : `left:${Math.round(cardX[3] + cardW / 2 + 20)}px;top:${Math.round(yCards + cardH / 2 - 15)}px;right:auto;bottom:auto`
    first = true
  }

  /**
   * In: three held cards and the board card. Out: nothing; the hand on screen is now this one.
   * Writes the four card faces (a changed card dips out and back), looks up the table's answer, and
   * tells the page. The grains are not reset: their routes bend to the new hand's.
   */
  function showHand(cards: readonly string[], boardCard: string): void {
    hold = cards.map((c) => card(c)); board = card(boardCard)
    const ids = hold.map((c) => c.id).sort((a, b) => a - b)
    on[0] = ids[0]; on[1] = ids[1]; on[2] = ids[2]; on[3] = 15 + board.id
    const faces = [...hold, board]
    faces.forEach((c, i) => {
      const el = cardEls[i], text = c.rank + c.suitGlyph
      if (el.dataset.card === text) return
      const write = () => { el.dataset.card = text; el.children[0].textContent = c.rank; el.children[1].textContent = c.suitGlyph; el.classList.remove('gf-card-out') }
      if (motion.matches || !el.dataset.card) write()
      else { el.classList.add('gf-card-out'); setTimeout(write, 170 + i * 45) }
    })
    example = set ? findExample(set, ids, board.id) : -1
    tableBet = set && example >= 0 ? set.bet[example] : 0.5
    handClock = 0
    const words = `${hold.map((c) => c.glyph).join(' ')} on a ${board.glyph} board`
    sayEl.textContent = set ? `${words}. The solved table bets ${Math.round(tableBet * 100)}% of the time.` : words
    tableEls[0].textContent = set ? `table ${Math.round(tableBet * 100)}%` : ''
    tableEls[1].textContent = set ? `table ${100 - Math.round(tableBet * 100)}%` : ''
  }

  /** Deals the next of the example hands; on a timer while the page is at rest, and by the button. */
  function nextHand(): void {
    handIndex = (handIndex + 1) % HANDS.length
    const [h, b] = HANDS[handIndex].split('|')
    showHand(h.match(/../g)!, b)
    if (motion.matches) { first = true; draw(0) }
  }

  /**
   * Called once the whole run is recorded. Out: nothing; `fallCurve` holds the run's mean error at each
   * record, forced to only fall. Scroll is then spread evenly over the error falling, so the picture
   * improves at a steady pace instead of all in the first notch (the network learns fastest at the start).
   */
  function chart(): void {
    if (!run) return
    const n = run.count, curve = new Float32Array(n)
    let low = Infinity
    for (let i = 0; i < n; i++) { low = Math.min(low, run.offAt(i)); curve[i] = low }
    offStart = Math.max(1e-6, curve[0]); offEnd = Math.min(curve[n - 1], offStart - 1e-6)
    fallCurve = curve
  }

  /**
   * In: how far through learning, 0 (untrained) to 1 (trained). Out: the record position in the run to show.
   * Spread evenly over the error falling, not over steps: the network learns most in its first few steps,
   * so equal steps would put all the change in one notch of the wheel.
   */
  function recordAt(t: number): number {
    if (!run || run.count < 2) return 0
    const lastRecord = run.count - 1
    if (!fallCurve) return Math.min(lastRecord, t * 60)
    if (t >= 1) return lastRecord
    const c = fallCurve, want = c[0] + (c[lastRecord] - c[0]) * t
    let lo = 0, hi = lastRecord
    while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (c[mid] > want) lo = mid; else hi = mid }
    return c[lo] === c[hi] ? lo : clamp(lo + (c[lo] - want) / (c[lo] - c[hi]), 0, lastRecord)
  }

  /**
   * In: a layer's 36 outputs for one hand. Out: [u, v] in `into`, the place on the plane (-1 to 1) where that
   * activity is centred: every unit's place weighted by the square of its output, so the few units that fire
   * hard decide it. The crossing lines meet here.
   */
  function centreOf(h: Float32Array, into: { u: number; v: number }): void {
    let su = 0, sv = 0, sum = 0
    for (let j = 0; j < H; j++) { const w = h[j] * h[j], [u, v] = cell(j); su += u * w; sv += v * w; sum += w }
    into.u = sum > 1e-12 ? su / sum : 0; into.v = sum > 1e-12 ? sv / sum : 0
  }

  /**
   * Reads the network at the moment on screen for the hand on screen, and sets every grain's route.
   * In: seconds since the last frame (0 means "arrive at once"). Out: nothing; `bet`, `act`, the crossings, each
   * grain's `route` and the line weights are current. This is the only place the picture meets the network.
   */
  function read(dt: number): void {
    if (!run || !run.count) return
    const p = run.at(position, moment).params
    off = moment.off
    bet = forward(p, on, 0, pass)
    const centre = { u: 0, v: 0 }
    const ease = dt > 0 ? 1 - Math.exp(-dt / 0.3) : 1, fade = dt > 0 ? 1 - Math.exp(-dt / 0.25) : 1, slow = dt > 0 ? 1 - Math.exp(-dt / 0.55) : 1, drain = dt > 0 ? 1 - Math.exp(-dt / 1.5) : 1
    for (let layer = 0; layer < 2; layer++) {
      const h = layer ? pass.h2 : pass.h1
      let top = 1e-6
      for (let j = 0; j < H; j++) top = Math.max(top, h[j])
      for (let j = 0; j < H; j++) act[layer][j] += (h[j] / top - act[layer][j]) * ease
      centreOf(h, centre)
      cross[layer].u += (centre.u - cross[layer].u) * slow; cross[layer].v += (centre.v - cross[layer].v) * slow
    }
    if (fallCurve && run.count > 1) {
      const x = clamp(position, 0, run.count - 1), r = Math.floor(x), r1 = Math.min(run.count - 1, r + 1)
      left = clamp((fallCurve[r] + (fallCurve[r1] - fallCurve[r]) * (x - r) - offEnd) / (offStart - offEnd))
    } else left = 1
    for (let c = 0; c < 4; c++) {
      for (let j = 0; j < H; j++) fromCard[c * H + j] = pass.h1[j] > 0 ? p[OFFSET.w1 + j * IN + on[c]] ** 4 : 0
      strongest(fromCard, c * H, H, KEEP)
    }
    fromUnitAt.fill(0); backUnitAt.fill(0)
    for (const c of counts) c.fill(0)
    for (let i = 0; i < DOWN; i++) {
      const q = down.q, c = Math.min(3, Math.floor(q[4 * i] * 4))
      const j = pick(fromCard, c * H, H, q[4 * i + 1])
      if (!fromUnitAt[j]) {
        for (let k = 0; k < H; k++) fromUnit[j * H + k] = pass.h2[k] > 0 ? p[OFFSET.w2 + k * H + j] ** 4 : 0
        strongest(fromUnit, j * H, H, KEEP); fromUnitAt[j] = 1
      }
      const k = pick(fromUnit, j * H, H, q[4 * i + 2])
      // A grain well down its last leg cannot change answer any more. If the network's answer has moved away from
      // it, it fades out instead of landing where the number no longer says: what lands always matches what is printed.
      const want = q[4 * i + 3] < bet ? 0 : 1, late = dt > 0 && down.leg[i] === 2 && down.t[i] > COMMIT
      const o = late ? down.route[4 * i + 3] : want
      down.route[4 * i] = c; down.route[4 * i + 1] = j; down.route[4 * i + 2] = k; down.route[4 * i + 3] = o
      down.show[i] += ((o === want ? 1 : 0) - down.show[i]) * fade
      counts[0][c * H + j]++; counts[1][j * H + k]++; counts[2][k * 2 + o]++
    }
    for (let i = 0; i < 3; i++) for (let e = 0; e < lines[i].length; e++) lines[i][e] += (counts[i][e] / DOWN - lines[i][e]) * drain

    // The correction for this one hand, by backpropagation: the miss at the answer, then the units it blames.
    const miss = bet - tableBet
    for (const c of counts) c.fill(0)
    for (let k = 0; k < H; k++) blame2[k] = pass.h2[k] > 0 ? (p[OFFSET.w3 + k] - p[OFFSET.w3 + H + k]) ** 4 : 0
    for (let i = 0; i < UP; i++) {
      const q = up.q, k = pick(blame2, 0, H, q[4 * i + 1])
      if (!backUnitAt[k]) {
        for (let j = 0; j < H; j++) backUnit[k * H + j] = pass.h1[j] > 0 ? p[OFFSET.w2 + k * H + j] ** 4 : 0
        strongest(backUnit, k * H, H, KEEP); backUnitAt[k] = 1
      }
      const j = pick(backUnit, k * H, H, q[4 * i + 2])
      // The network leans too far toward one answer; the correction leaves from that one.
      // (a correction already on its way keeps the answer it left from)
      const gone = dt > 0 && up.leg[i] === 2 && up.t[i] < 1 - COMMIT
      up.route[4 * i] = Math.min(3, Math.floor(q[4 * i] * 4)); up.route[4 * i + 1] = j; up.route[4 * i + 2] = k
      if (!gone) up.route[4 * i + 3] = miss > 0 ? 0 : 1
      // twice the miss, as a share of the corrections, are on their way: all of them at a miss of 50 points, none at none
      // (and none are drawn before the story reaches the backward pass: `scene.back`)
      up.show[i] += (scene.back * clamp((Math.abs(miss) * 2 - up.rank[i]) * 24 + 0.5) - up.show[i]) * slow
      const seen = up.show[i]
      counts[0][up.route[4 * i] * H + j] += seen; counts[1][j * H + k] += seen; counts[2][k * 2 + up.route[4 * i + 3]] += seen
    }
    for (let i = 0; i < 3; i++) for (let e = 0; e < blame[i].length; e++) blame[i][e] += (counts[i][e] / UP - blame[i][e]) * slow
    const target = set && example >= 0 ? clamp((off - offEnd) / (offStart - offEnd)) : 1
    loose += (target - loose) * ease
  }

  const aim = new Float32Array(6), ends = new Float32Array(4), at = new Float32Array(2)

  /**
   * In: a set of grains and one grain's index. Out: `aim`, the three stops of its route on screen right now
   * (x, y of its unit on layer 1, of its unit on layer 2, and of its answer).
   */
  function aimOf(g: Grains, i: number): void {
    const j = g.route[4 * i + 1], k = g.route[4 * i + 2], o = g.route[4 * i + 3]
    aim[0] = unitXY[j * 2]; aim[1] = unitXY[j * 2 + 1]
    aim[2] = unitXY[(H + k) * 2]; aim[3] = unitXY[(H + k) * 2 + 1]
    aim[4] = outX[o]; aim[5] = yOut
  }

  /**
   * In: a set of grains and seconds since the last frame (0: arrive at once). Out: nothing; each grain's stops
   * have moved toward its route's. Only the two stops of the leg a grain is on can be seen to move, so those glide
   * on a critically damped spring: starting from rest, no kick, no overshoot. At rest (a new hand) a stream bends
   * over in about four seconds as one curve; while the run plays or is scrolled it keeps up with the weights in
   * about one; the answer is reached before the grain lands. The stop it is not near is simply kept current.
   */
  function steer(g: Grains, dt: number): void {
    const omega = BEND + (BEND_TRAINING - BEND) * training, last = Math.max(omega, BEND_LAST)
    const decay = Math.exp(-omega * dt), decayLast = Math.exp(-last * dt)
    for (let i = 0; i < g.n; i++) {
      aimOf(g, i)
      const leg = g.leg[i]
      for (let m = 0; m < 3; m++) for (let c = 0; c < 2; c++) {
        const e = 6 * i + 2 * m + c
        if (dt === 0 || (m !== leg && m !== leg - 1)) { g.way[e] = aim[2 * m + c]; g.vel[e] = 0; continue }
        const w = m === 2 ? last : omega, d = g.way[e] - aim[2 * m + c], move = (g.vel[e] + w * d) * dt, k = m === 2 ? decayLast : decay
        g.way[e] = aim[2 * m + c] + (d + move) * k; g.vel[e] = (g.vel[e] - w * move) * k
      }
    }
  }

  /**
   * In: a set of grains, one grain's index and its leg. Out: `ends`, where that leg starts and ends on screen
   * (x0, y0, x1, y1), top first: the foot of its card or the stop above, then the stop below, each with the
   * grain's own small place across its stream. A stream is as wide as the network is unsure: a fine thread
   * when trained, a broad current at step 0.
   */
  function endsOf(g: Grains, i: number, leg: number): void {
    const nx = g.nx[i], ny = g.ny[i], wide = S * (0.018 + 0.34 * loose)
    for (let end = 0; end < 2; end++) {
      const m = leg - 1 + end
      let x: number, y: number
      if (m < 0) { const c = g.route[4 * i]; x = cardX[c] + nx * cardW * 0.2; y = cardY[c] + 1 }
      else {
        x = g.way[6 * i + 2 * m]; y = g.way[6 * i + 2 * m + 1]
        if (m === 0) { x += (nx * AX + ny * BX) * wide; y += (nx * AY + ny * BY) * wide }
        else if (m === 1) { x += (ny * AX + nx * BX) * wide; y += (ny * AY + nx * BY) * wide }
        else { x += nx * (4 + 26 * loose) * scale; y += ny * 2.5 * scale }
      }
      ends[2 * end] = x; ends[2 * end + 1] = y
    }
  }

  /**
   * In: a set of grains, whether they are corrections, and seconds since the last frame. Out: nothing; every grain
   * has moved on along its path by the same number of pixels (its speed times dt), whatever the path's shape, so
   * nothing speeds up, slows down or stops. A grain at the end of its trip starts again at the other end.
   */
  function advance(g: Grains, rising: boolean, dt: number): void {
    const far = (rising ? RISE : SPEED) * scale * dt
    for (let i = 0; i < g.n; i++) {
      let leg = g.leg[i], t = g.t[i]
      endsOf(g, i, leg)
      const along = Math.max(20 * scale, Math.hypot((ends[2] - ends[0]) * bendSlope(t), ends[3] - ends[1]))
      t += (rising ? -1 : 1) * far * g.pace[i] / along
      if (t >= 1) { t = 0; leg++ } else if (t < 0) { t = 1; leg-- }
      if (leg > 2 || leg < 0) {
        leg = rising ? 2 : 0
        aimOf(g, i)
        for (let e = 0; e < 6; e++) { g.way[6 * i + e] = aim[e]; g.vel[6 * i + e] = 0 }
        if (!rising) g.show[i] = 1
      }
      g.leg[i] = leg; g.t[i] = t
    }
  }

  /**
   * In: a set of grains, one grain's index, the time, and how much of the loose sway it takes (corrections take
   * less, so they read as travelling back). Out: `at`, its x, y on screen.
   * Down a leg it runs straight, swings across in one S and arrives straight (`bend`), so paths meet each plane
   * upright. On top of that sit the loose sway, which is one slow field over the whole figure so that neighbours
   * drift together as a current, and the pointer's soft push.
   */
  function place(g: Grains, i: number, time: number, slack: number): void {
    const leg = g.leg[i], t = g.t[i], s = leg + t
    endsOf(g, i, leg)
    let x = ends[0] + (ends[2] - ends[0]) * bend(t), y = ends[1] + (ends[3] - ends[1]) * t
    // a current is a little wider half-way between two stops and gathered again on each
    x += g.nx[i] * Math.sin(Math.PI * t) * 2.4 * scale
    const sway = smooth(clamp(s / 0.7)) * smooth(clamp((3 - s) / 0.8)) * loose * slack * S
    if (sway > 0.05) {
      const fx = (x - cx) / S, fy = (y - planeY[0]) / S
      x += (Math.sin(fx * 2.1 + fy * 1.3 - time * 0.27) + 0.6 * Math.sin(fy * 2.6 - fx * 1.4 + time * 0.19 + 1.7)) * sway * 0.08
      y += Math.sin(fx * 1.7 - fy * 2.2 + time * 0.23 + 0.6) * sway * 0.028
    }
    if (pointer.on > 0.01) {
      const dx = x - pointer.x, dy = y - pointer.y, r2 = dx * dx + dy * dy, push = pointer.on * 22 * scale * Math.exp(-r2 / (9000 * scale * scale)), r = Math.sqrt(r2) + 0.01
      x += dx / r * push; y += dy / r * push
    }
    at[0] = x; at[1] = y
  }

  /**
   * In: a plane's index. Draws it as a measured field, not an object: a square in projection with a hairline
   * frame and ticks, a 6 × 6 grid (one cell a unit) whose two directions carry two faint hues, and in each cell
   * a small mark whose area and ink are how far that unit is on for the hand on screen. Over that, two fine lines
   * cross where the hand's activity is centred, and on layer 2 a thread winds in to the crossing as the run's error falls.
   */
  function plane(layer: number): void {
    const p = (u: number, v: number) => onPlane(layer, u, v)
    const seg = (a: [number, number], b: [number, number]) => { ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]) }
    const square = () => { ctx.beginPath(); const c = [p(-1, -1), p(1, -1), p(1, 1), p(-1, 1)]; ctx.moveTo(c[0][0], c[0][1]); for (let i = 1; i < 4; i++) ctx.lineTo(c[i][0], c[i][1]); ctx.closePath() }
    square(); ctx.fillStyle = `rgba(255, 255, 255, ${1 - UNDER})`; ctx.fill()
    ctx.lineWidth = 1
    ctx.beginPath(); for (let i = 1; i < SIDE; i++) { const g = i / SIDE * 2 - 1; seg(p(g, -1), p(g, 1)) }
    ctx.strokeStyle = `rgba(${HUE_U}, 0.24)`; ctx.stroke()
    ctx.beginPath(); for (let i = 1; i < SIDE; i++) { const g = i / SIDE * 2 - 1; seg(p(-1, g), p(1, g)) }
    ctx.strokeStyle = `rgba(${HUE_V}, 0.28)`; ctx.stroke()
    square(); ctx.strokeStyle = `rgba(${INK}, 0.3)`; ctx.stroke()
    // ticks on the two near edges, one per grid line: the frame reads as a scale
    ctx.beginPath(); for (let i = 0; i <= SIDE; i++) { const g = i / SIDE * 2 - 1; seg(p(g, 1), p(g, 1.03)); seg(p(1, g), p(1.03, g)) }
    ctx.strokeStyle = `rgba(${INK}, 0.3)`; ctx.stroke()
    // units are drawn in the plane's own space, so a round mark lies flat like the plane does. A mark's area and its
    // ink are the unit's output for this hand: off is a faint point, and only the one or two that fire hardest reach full ink.
    const round = (u: number, v: number, r: number) => { ctx.save(); ctx.transform(AX * S, AY * S, BX * S, BY * S, cx, planeY[layer]); ctx.moveTo(u + r, v); ctx.arc(u, v, r, 0, 6.2832); ctx.restore() }
    ctx.beginPath(); for (let j = 0; j < H; j++) if (act[layer][j] < 0.02) { const [u, v] = cell(j); round(u, v, 0.008) }
    ctx.fillStyle = `rgba(${INK}, 0.2)`; ctx.fill()
    for (let j = 0; j < H; j++) {
      const [u, v] = cell(j), a = act[layer][j]
      if (a < 0.02) continue
      ctx.beginPath(); round(u, v, MARK * Math.sqrt(a)); ctx.fillStyle = `rgba(${INK}, ${(0.16 + 0.62 * a * a).toFixed(3)})`; ctx.fill()
    }
    // the crossing: two fine lines through the centre of the hand's activity
    const { u, v } = cross[layer]
    ctx.beginPath(); seg(p(u, -1.045), p(u, 1.045)); seg(p(-1.045, v), p(1.045, v))
    ctx.strokeStyle = `rgba(${INK}, 0.4)`; ctx.lineWidth = 0.75; ctx.stroke()
    if (layer === 0) return
    // the thread, on the last layer: the run's error wound in around the crossing. Its distance from the crossing is
    // the error left (THREAD.far of the half-side at step 0, nothing at the last step) and it turns steadily as the
    // error falls, so training draws one smooth curve that curls to rest where the lines cross.
    const spot = (e: number): [number, number] => { const a = 2.2 + THREAD.turns * 6.2832 * (1 - e), r = THREAD.far * e; return p(u + Math.cos(a) * r, v + Math.sin(a) * r) }
    ctx.save(); square(); ctx.clip()
    ctx.lineWidth = 0.75; ctx.lineCap = 'round'
    const pieces = Math.ceil((1 - left) * 90)
    for (let i = 0; i < pieces; i++) {
      // drawn in short pieces so it can fade in from nothing at its far end
      const e0 = 1 - (1 - left) * i / pieces, e1 = 1 - (1 - left) * (i + 1) / pieces, a = spot(e0), b = spot(e1)
      ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1])
      ctx.strokeStyle = `rgba(${INK}, ${(0.5 * smooth(clamp((1 - e1) / 0.45))).toFixed(3)})`; ctx.stroke()
    }
    ctx.restore()
    const c = spot(left)
    ctx.beginPath(); ctx.arc(c[0], c[1], 2.2 * scale, 0, 6.2832); ctx.fillStyle = '#fff'; ctx.fill(); ctx.strokeStyle = `rgba(${INK}, 0.8)`; ctx.lineWidth = 0.9; ctx.stroke()
  }

  /**
   * In: which gap (0 cards to layer 1, 1 layer 1 to layer 2, 2 layer 2 to answer). Draws the weight lines in it:
   * only the lines grains are drawn from (each card's and each unit's strongest two into units that are on), each as
   * dark as the share of grains on it, and none at all while the network is untrained: a scatter has no route.
   * Over them, in blue, the lines the corrections travel back up, as dark as their share of the corrections.
   * Same curve as the grains, so a grain rides its line.
   */
  function paths(gap: number): void {
    const order = clamp(1 - loose * 1.1)
    const from = gap === 0 ? 4 : H, to = gap === 2 ? 2 : H
    ctx.lineWidth = 0.75
    for (let a = 0; a < from; a++) for (let b = 0; b < to; b++) {
      const share = lines[gap][a * to + b], back = blame[gap][a * to + b]
      const ink = share < 0.004 ? 0 : order * Math.min(0.42, 0.05 + share * 1.6), blue = back < 0.004 ? 0 : Math.min(0.36, 0.03 + back * 1.3)
      if (ink < 0.01 && blue < 0.01) continue
      const x0 = gap === 0 ? cardX[a] : unitXY[((gap - 1) * H + a) * 2], y0 = gap === 0 ? cardY[a] + 1 : unitXY[((gap - 1) * H + a) * 2 + 1]
      const x1 = gap === 2 ? outX[b] : unitXY[(gap * H + b) * 2], y1 = gap === 2 ? yOut : unitXY[(gap * H + b) * 2 + 1]
      ctx.beginPath(); ctx.moveTo(x0, y0)
      for (let i = 1; i <= 24; i++) { const t = i / 24; ctx.lineTo(x0 + (x1 - x0) * bend(t), y0 + (y1 - y0) * t) }
      if (ink >= 0.01) { ctx.strokeStyle = gap === 2 ? `rgba(${TONES[b === 0 ? 3 : 7]}, ${ink})` : `rgba(${INK}, ${ink})`; ctx.stroke() }
      if (blue >= 0.01) { ctx.strokeStyle = `rgba(${TONES[TONES.length - 1]}, ${blue})`; ctx.stroke() }
    }
  }

  /** one path per gap, tone and step of opacity, filled once per frame: thousands of grains cost a few dozen fills */
  const piles: (Path2D | null)[] = new Array(3 * TONES.length * LEVELS).fill(null)
  /** the corrections' tails, one path per gap, drawn only while the gradient step asks for them */
  const tails: (Path2D | null)[] = [null, null, null]

  /**
   * In: the time. Out: nothing; every grain has been put on its gap's pile for its tone and opacity.
   * A falling grain fades in out of its card, dims as it sinks into a plane, takes its answer's colour on the last
   * stretch and sinks into the answer. A correction is blue and fades with this hand's miss. The story's two
   * emphases act here and only on ink: at the gradient step every falling grain dims, and at the last step a
   * grain dims as its strand's share of all grains falls under `QUIET_UNDER`.
   */
  function gather(time: number): void {
    piles.fill(null); tails.fill(null)
    const add = (gap: number, tone: number, alpha: number, r: number) => {
      if (alpha < 0.03) return
      const key = (gap * TONES.length + tone) * LEVELS + Math.min(LEVELS - 1, Math.floor(alpha * LEVELS))
      const pile = piles[key] ?? (piles[key] = new Path2D())
      pile.moveTo(at[0] + r, at[1]); pile.arc(at[0], at[1], r, 0, 6.2832)
    }
    for (let i = 0; i < DOWN; i++) {
      const gap = down.leg[i], t = down.t[i]
      place(down, i, time, 1)
      let alpha = 0.84 * down.show[i] * (1 - HUSH * scene.hush), tone = 0
      if (scene.firm > 0.01) {
        const r = down.route, line = gap === 0 ? r[4 * i] * H + r[4 * i + 1] : gap === 1 ? r[4 * i + 1] * H + r[4 * i + 2] : r[4 * i + 2] * 2 + r[4 * i + 3]
        alpha *= 1 - QUIET_BY * scene.firm * (1 - clamp(lines[gap][line] / QUIET_UNDER))
      }
      if (gap === 0) alpha *= smooth(clamp(t / 0.14))
      if (gap === 2) { alpha *= smooth(clamp((1 - t) / 0.12)); const m = Math.round(smooth(clamp((t - 0.2) / 0.5)) * 4); if (m) tone = (down.route[4 * i + 3] === 0 ? 0 : 4) + m }
      if (gap < 2) alpha *= 1 - (1 - UNDER) * smooth(clamp((t - 0.88) / 0.12))
      add(gap, tone, alpha, down.r[i] * scale)
    }
    for (let i = 0; i < UP; i++) {
      if (up.show[i] < 0.02) continue
      const gap = up.leg[i], t = up.t[i]
      place(up, i, time, 0.35)
      let alpha = 0.9 * up.show[i]
      if (gap === 2) alpha *= smooth(clamp((1 - t) / 0.14))
      if (gap === 0) alpha *= smooth(clamp(t / 0.2))
      add(gap, TONES.length - 1, alpha, up.r[i] * scale * (1 + SWELL * scene.hush))
      if (scene.hush < 0.05 || alpha < 0.3) continue
      // the tail runs down the grain's own path, back the way it came
      const x = at[0], y = at[1], drop = Math.max(20 * scale, ends[3] - ends[1])
      up.t[i] = Math.min(1, t + TAIL * scale * scene.hush / drop)
      place(up, i, time, 0.35)
      up.t[i] = t
      const tail = tails[gap] ?? (tails[gap] = new Path2D())
      tail.moveTo(x, y); tail.lineTo(at[0], at[1])
    }
  }

  /** In: which gap. Fills that gap's piles: its grains appear, each tone and opacity as one path, over the corrections' tails. */
  function grains(gap: number): void {
    const tail = tails[gap]
    if (tail) { ctx.lineWidth = 1.3 * scale; ctx.strokeStyle = `rgba(${TONES[TONES.length - 1]}, ${(0.26 * scene.hush).toFixed(3)})`; ctx.stroke(tail) }
    for (let tone = 0; tone < TONES.length; tone++) for (let level = 0; level < LEVELS; level++) {
      const pile = piles[(gap * TONES.length + tone) * LEVELS + level]
      if (!pile) continue
      ctx.fillStyle = `rgba(${GRAIN_TONES[tone]}, ${((level + 0.5) / LEVELS).toFixed(3)})`; ctx.fill(pile)
    }
  }

  /**
   * In: seconds since the last frame (0 when nothing may move). Draws one frame, back to front: what is
   * under layer 2, layer 2, what is between the layers, layer 1, what is above it. The planes let a
   * little through, so a grain is seen sinking into one and coming out beneath.
   */
  function draw(dt: number): void {
    const known = !!run && run.count > 0
    read(first ? 0 : dt)
    const arrive = first || dt === 0
    steer(down, arrive ? 0 : dt); steer(up, arrive ? 0 : dt)
    if (known) first = false
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
    ctx.clearRect(0, 0, width, height)
    if (!known) return
    gather(clock)
    paths(2); grains(2)
    plane(1)
    paths(1); grains(1)
    plane(0)
    paths(0); grains(0)

    const share = Math.round(bet * 100)
    if (pctEls[0].textContent !== `${share}%`) { pctEls[0].textContent = `${share}%`; pctEls[1].textContent = `${100 - share}%` }
    const bar = `${bet.toFixed(3)} ${tableBet.toFixed(3)}`
    if (bar !== barShown) {
      barShown = bar
      outEls.forEach((el, i) => { el.style.setProperty('--gf-v', (i ? 1 - bet : bet).toFixed(3)); el.style.setProperty('--gf-t', (i ? 1 - tableBet : tableBet).toFixed(3)) })
    }
    outEls.forEach((el, i) => el.style.setProperty('--gf-o', (0.62 + 0.38 * clamp((i ? 1 - bet : bet) * 1.6)).toFixed(3)))
    canvas.style.opacity = scene.aside > 0.001 ? (1 - STAND_BACK * scene.aside).toFixed(3) : ''
    if (set) {
      const answer = `${share} ${Math.round(tableBet * 100)}`
      if (answer !== told) { told = answer; options.onAnswer(share, Math.round(tableBet * 100)) }
    }
    if (!trained && fallCurve && intro >= 1) { trained = true; options.onTrained() }
    if (clock - meterAt > 0.1 || dt === 0) {
      meterAt = clock
      const step = Math.round(moment.step)
      meterEl.textContent = `demonstration · step ${step.toLocaleString('en-US')} of ${TOTAL.toLocaleString('en-US')} · off by ${off.toFixed(1)} points, lower is better ↓`
    }
  }

  /** One animation frame: follow the scroll and the pointer, move every grain along, deal the next hand when due, draw. */
  function tick(now: number): void {
    const dt = Math.min(0.05, (now - last) / 1000 || 0.016)
    last = now
    clock += dt
    follow(scroll, scrollTarget, dt, FOLLOW)
    if (Math.abs(scroll.x - lastScroll) > 1e-5) { lastScroll = scroll.x; options.onScroll(scroll.x) }
    const stage = stepAt(scroll.x)
    if (stage !== lastStage) { lastStage = stage; options.onStage(stage) }
    // On arrival the run plays once by itself, untrained to trained in about four seconds; any scroll ends it.
    if (intro < 1 && fallCurve) intro = scrollTarget > 0.01 ? 1 : Math.min(1, intro + dt / INTRO)
    // (the play-through is training, so its corrections are drawn whatever the story's first step shows)
    scene = intro < 1 ? { ...storyAt(scroll.x), back: 1 } : storyAt(scroll.x)
    const learned = intro < 1 ? Math.min(scene.learned, settle(intro)) : scene.learned
    position += (recordAt(fallCurve ? learned : 0) - position) * (1 - Math.exp(-dt / 0.1))
    // records a second the moment on screen is moving at: quick to notice training, slow (about a second) to call it over
    const moving = clamp(Math.abs(position - positionBefore) / dt / 4)
    positionBefore = position
    training += (moving - training) * (1 - Math.exp(-dt / (moving > training ? 0.15 : 1.1)))
    pointer.x += (pointer.tx - pointer.x) * (1 - Math.exp(-dt / 0.09)); pointer.y += (pointer.ty - pointer.y) * (1 - Math.exp(-dt / 0.09))
    pointer.on += (pointer.want - pointer.on) * (1 - Math.exp(-dt / 0.25))
    if (!first) { advance(down, false, dt); advance(up, true, dt) }
    // a hand is never swapped under a reader who is scrolling: the scroll's story is about one hand learning
    handClock = Math.abs(scroll.v) > 0.01 ? Math.min(handClock, HAND_EVERY - 2.5) : handClock + dt
    if (handClock > HAND_EVERY && set) nextHand()
    draw(dt)
  }

  /** The still version's one redraw: put the scroll's moment on screen at once, with the grains standing along their paths. */
  function stillFrame(): void {
    intro = 1
    scroll.x = scrollTarget; scene = storyAt(scrollTarget); position = recordAt(scene.learned)
    options.onScroll(scroll.x)
    const stage = stepAt(scroll.x)
    if (stage !== lastStage) { lastStage = stage; options.onStage(stage) }
    first = true
    draw(0)
  }

  const onMove = (e: PointerEvent) => {
    if (e.pointerType === 'touch') return
    const box = host.getBoundingClientRect()
    pointer.tx = e.clientX - box.left; pointer.ty = e.clientY - box.top
    if (pointer.want === 0) { pointer.x = pointer.tx; pointer.y = pointer.ty }
    pointer.want = 1
  }
  const onLeave = () => { pointer.want = 0 }
  const resize = new ResizeObserver(() => { layout(); if (motion.matches) stillFrame() })
  /** takes the page's scroll and resize listeners off again; set by `bindScroll` */
  let unbind = (): void => {}

  /** Takes the figure out of the page for good: see `FigureHandle.destroy`. Safe to call twice. */
  function destroy(): void {
    if (gone) return
    gone = true
    frames?.stop(); resize.disconnect(); run?.stop(); unbind()
    host.removeEventListener('pointermove', onMove); host.removeEventListener('pointerleave', onLeave)
    canvas.remove(); labels.remove()
    host.classList.remove('gf', 'gf-ready', 'gf-compact')
  }

  /**
   * In: what went wrong, in words. Out: nothing. The figure cannot show the network (no table, no worker, or a
   * worker that crashed), so it is removed whole, not left as loose labels, and the page is told once.
   */
  function fail(message: string): void {
    if (gone) return
    destroy()
    options.onError(message)
  }
  host.addEventListener('pointermove', onMove)
  host.addEventListener('pointerleave', onLeave)
  tool.addEventListener('click', nextHand)
  resize.observe(host); resize.observe(options.frame)

  layout()
  const [h0, b0] = HANDS[0].split('|')
  showHand(h0.match(/../g)!, b0)

  loadExamples().then((examples) => {
    if (gone) return
    set = examples
    showHand(hold.map((c) => c.label), board.label)
    run = startRun(examples, {
      seed: SEED, total: TOTAL,
      onError: fail,
      onRecord: (_count, done) => {
        if (run && !fallCurve && run.count > 0) offStart = Math.max(1e-6, run.offAt(0))
        if (done) chart()
        host.classList.add('gf-ready')
        if (motion.matches) stillFrame()
      },
    })
  }).catch((error: unknown) => fail(error instanceof Error ? error.message : String(error)))
  frames = createFrames(host, { frame: tick, still: stillFrame })

  return {
    destroy,
    bindScroll(track) {
      const read = () => {
        const span = track.offsetHeight - innerHeight
        const last = STEPS.length - 1
        scrollTarget = span > 0 ? stepFor((scrollY - track.offsetTop) / span, Math.round(scrollTarget * last)) / last : 0
        if (motion.matches) stillFrame()
      }
      addEventListener('scroll', read, { passive: true }); addEventListener('resize', read)
      unbind = () => { removeEventListener('scroll', read); removeEventListener('resize', read) }
      read()
      // Arriving part-way down (a reload, the back button): be there already, do not animate to it.
      scroll.x = scrollTarget; scene = storyAt(scrollTarget); position = recordAt(scene.learned)
      if (scrollTarget > 0.01) intro = 1
    },
    landing() {
      let stretch = 0, toBet = 0, toCheck = 0, wrong = 0
      for (let i = 0; i < DOWN; i++) {
        if (down.leg[i] !== 2 || down.t[i] < 0.75) continue
        stretch++
        if (down.show[i] < 0.5) continue
        place(down, i, clock, 1)
        const near = Math.abs(at[0] - outX[0]) < Math.abs(at[0] - outX[1]) ? 0 : 1
        if (near === 0) toBet++; else toCheck++
        if (near !== down.route[4 * i + 3]) wrong++
      }
      return { stretch, bet: toBet, check: toCheck, wrong, printed: parseInt(pctEls[0].textContent ?? '0') / 100, clock }
    },
  }
}
