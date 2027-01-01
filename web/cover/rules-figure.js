/**
 * The Rules page's figure: one holding, read two ways.
 *
 * Five held cards stand at the top and five board cards lie on a plane below. Strands of fine
 * grains run from every card that plays to the result it plays in: two held cards and three board
 * cards meet at the Omaha half, all five held cards pass around the board to the draw half. One
 * held card reaches for the board and stops at a ring: only two held cards may play there.
 *
 * The page's generator writes the cards, the labels and the two results as plain HTML, and says
 * which card plays where in `data-plays`; with no JavaScript that HTML simply reads top to bottom.
 * This module lays those elements out over one canvas and draws what connects them. It holds no
 * card and no hand name of its own. Each playing card carries the same number of grains, so each
 * half of the pot is the same five-card share: half the pot.
 */
import { INK, clamp, clock, drawNode, drawPlane, ease, grainBatch, makeGrains, mix, planeAt, smooth, stage, strand } from './strands.js'

/** The figure at its design size, in CSS px; everything below is written at this size and scaled to the host. */
const W = 680, H = 760
/** Grains a playing card sends to a result: five cards a half, so a grain is a thousandth of the pot. */
const PER_CARD = 100
/** Grains on the strand that stops: few, because it carries nothing to a result. */
const STOPPED = 16
/** px a second along a strand, slowest and fastest grain, at the design size. */
const SLOW = 18, FAST = 26
/** The share of a strand over which a grain fades in at its card and out at its result. */
const FADE = 0.08
/** Under this host width the two results are too wide to sit under their strands and stay in the page's flow instead. */
const COMPACT = 600
/** x of the centre of held card `i` (0 to 4), at the design size. */
const heldX = (i) => 262 + i * 56

/**
 * In: for the five held and the five board cards, the halves each plays in (`['omaha', 'draw']`,
 * `['draw']`, `[]`), the held slot whose strand stops (or -1), and the scale.
 * Out: `{ plane, board, strands }`: the board plane's `at`, the five board cards' centres on it, and
 * one entry a strand, `{ half: 'omaha' | 'draw' | 'stop', from: 'held' | 'board', slot, path, grains }`.
 * Purpose: all of the figure's geometry in one pure place, so the test can hold it to the rules
 * (two held and three board cards to Omaha, five held to the draw) without a browser.
 */
export function routes(held, board, stopSlot, k = 1) {
  const p = (x, y) => [x * k, y * k], c = (kind, ...n) => [kind, ...n.map((v) => v * k)]
  const plane = planeAt(56 * k, 420 * k, 330 * k, 190 * k)
  const spots = board.map((_, i) => plane(0.1 + i * 0.2, 0.5))
  const strands = []
  // the draw half: every held card that plays in it passes outside the board, to the right
  held.forEach((plays, i) => {
    if (!plays.includes('draw')) return
    strands.push({ half: 'draw', from: 'held', slot: i, grains: PER_CARD, path: strand(p(heldX(i), 92), c('C', heldX(i), 200 - i * 8, 540 + i * 22, 250 - i * 12, 566 + i * 20, 390), c('S', 530 + i * 2, 560, 520 + i * 2, 628)) })
  })
  // the Omaha half: the held cards that play go down past the board, each on its own bend
  const BEND = [[230, 190, 300, 196, 440, 214, 570, 216], [250, 286, 330, 282, 450, 222, 570, 220]]
  held.map((plays, i) => (plays.includes('omaha') ? i : -1)).filter((i) => i >= 0).forEach((i, j) => {
    const b = BEND[Math.min(j, BEND.length - 1)]
    strands.push({ half: 'omaha', from: 'held', slot: i, grains: PER_CARD, path: strand(p(heldX(i), 92), c('C', heldX(i), b[0], b[1], b[2], b[3], b[4]), c('S', b[5], b[6], b[7], 628)) })
  })
  // and the board cards that play leave the plane to join them
  board.map((plays, i) => (plays.includes('omaha') ? i : -1)).filter((i) => i >= 0).forEach((i, j) => {
    const [x, y] = spots[i]
    strands.push({ half: 'omaha', from: 'board', slot: i, grains: PER_CARD, path: strand([x, y], ['C', x, y + 100 * k, (212 + j * 5) * k, 560 * k, (212 + j * 4) * k, 628 * k]) })
  })
  if (stopSlot >= 0) strands.push({ half: 'stop', from: 'held', slot: stopSlot, grains: STOPPED, path: strand(p(heldX(stopSlot), 92), c('C', heldX(stopSlot), 190, 196, 250, 176, 318)) })
  return { plane, board: spots, strands }
}

/** In: an element. Out: the halves its `data-plays` names, as a list. */
const playsOf = (el) => (el.dataset.plays || '').split(/\s+/).filter(Boolean)

/**
 * In: the figure's host, as the generator wrote it. Out: `{ destroy() }`.
 * Lays the host's cards, labels and results out at the figure's design positions scaled to the
 * host's width, puts one canvas under them, and runs the grains while the figure is in view.
 * Pointing at or focusing a result lights its route and fades the cards outside it.
 */
export function mountRulesFigure(host) {
  if (host.dataset.live !== undefined) return { destroy() {} }
  const part = (name) => [...host.querySelectorAll(`[data-part="${name}"]`)]
  const heldEls = [...(part('hand')[0]?.children ?? [])], boardEls = [...(part('board')[0]?.children ?? [])]
  const results = part('result'), note = part('stop-note')[0], handLabel = part('hand-label')[0], boardLabel = part('board-label')[0]
  const stopSlot = note ? heldEls.findIndex((el) => el.dataset.card === note.dataset.card) : -1
  const held = heldEls.map(playsOf), board = boardEls.map(playsOf)

  host.dataset.live = ''
  host.style.position = 'relative'
  for (const name of ['hand', 'board']) part(name).forEach((el) => { el.style.display = 'contents' })
  const { ctx, size } = stage(host)
  const batch = grainBatch(), at = new Float32Array(4)
  let k = 1, width = 0, geo = routes(held, board, stopSlot, 1)
  const sets = geo.strands.map((s, i) => makeGrains(s.grains, i + 1, s.half === 'stop' ? { spread: 2.4 } : { spread: 5 }))
  /** How lit each half is, 0 to 1, and where it is heading; both are lit until a result is pointed at. */
  const lit = { omaha: 1, draw: 1 }, want = { omaha: 1, draw: 1 }

  /** In: an element and a design-size left and top. Out: nothing; the element sits there, scaled. */
  const put = (el, left, top) => { if (el) Object.assign(el.style, { position: 'absolute', left: `${left * k}px`, top: `${top * k}px`, margin: '0' }) }

  /** Reads the host's width and places everything for it: the canvas, the cards, the labels, the results. */
  function layout() {
    width = host.clientWidth
    if (!width) return
    k = width / W
    geo = routes(held, board, stopSlot, k)
    heldEls.forEach((el, i) => { el.style.setProperty('--w', `${44 * k}px`); put(el, heldX(i) - 22, 28) })
    boardEls.forEach((el, i) => { el.style.setProperty('--w', `${34 * k}px`); Object.assign(el.style, { position: 'absolute', left: `${geo.board[i][0] - 17 * k}px`, top: `${geo.board[i][1] - 44 * k}px`, margin: '0' }) })
    put(handLabel, 240, 0); put(boardLabel, 56, 468)
    if (note) {
      // its last line sits beside the ring; when a narrow host wraps it, the extra lines grow upward into empty space
      Object.assign(note.style, { position: 'absolute', left: 'auto', right: `${width - 162 * k}px`, margin: '0', textAlign: 'right', maxWidth: `${158 * k}px` })
      note.style.top = `${Math.max(100 * k, 340 * k - note.offsetHeight)}px`
    }
    const compact = width < COMPACT
    let height = H * k
    if (compact) {
      // the results keep their place in the page's flow, under the drawing
      results.forEach((el) => Object.assign(el.style, { position: '', left: '', top: '', width: '' }))
      host.style.paddingTop = `${656 * k}px`; host.style.height = ''
      height = 656 * k
    } else {
      results.forEach((el) => { const left = el.dataset.half === 'omaha' ? 120 : 488; put(el, left, 664); el.style.width = `${(el.dataset.half === 'omaha' ? 344 : W - 488) * k}px` })
      height = Math.max(height, ...results.map((el) => 664 * k + el.offsetHeight))
      host.style.paddingTop = ''; host.style.height = `${height}px`
    }
    size(width, height)
    time.wake()
  }

  /**
   * In: seconds since the last frame (0 for the still) and seconds of motion shown so far.
   * Draws one frame: the board plane, every strand as a hairline, its grains wherever the time puts
   * them, the ring where the stopped strand ends and the two short stems into the results.
   */
  function frame(dt, t) {
    if (!width) return true
    lit.omaha = ease(lit.omaha, want.omaha, dt); lit.draw = ease(lit.draw, want.draw, dt)
    ctx.clearRect(0, 0, width, host.offsetHeight)
    drawPlane(ctx, geo.plane, 5, 3)
    ctx.lineWidth = 0.75
    geo.strands.forEach((s) => {
      const on = s.half === 'stop' ? 0 : lit[s.half]
      ctx.beginPath(); s.path.trace(ctx)
      ctx.globalAlpha = s.half === 'stop' ? 0.7 : 0.8 + 0.2 * on
      ctx.strokeStyle = mix(INK.strand, INK.lit, on); ctx.stroke()
    })
    ctx.globalAlpha = 1
    const grow = Math.max(k, 0.8)
    geo.strands.forEach((s, j) => {
      const g = sets[j], len = s.path.length, stop = s.half === 'stop'
      const shade = stop ? 0.8 : 0.3 + 0.7 * lit[s.half], out = stop ? 0.3 : FADE
      for (let i = 0; i < g.n; i++) {
        const u = g.rest[i] + ((SLOW + (FAST - SLOW) * g.pace[i]) * k * t) / len, f = u - Math.floor(u)
        s.path.at(f * len, at)
        const fade = smooth(clamp(f / FADE)) * smooth(clamp((1 - f) / out))
        batch.add(at[0] + at[2] * g.off[i] * k, at[1] + at[3] * g.off[i] * k, g.r[i] * grow, g.ink[i] * fade * shade)
      }
    })
    batch.fill(ctx, INK.grain)
    if (stopSlot >= 0) drawNode(ctx, 176 * k, 322 * k, Math.max(k, 0.75), false)
    ctx.lineWidth = 0.75
    for (const [x, half] of [[216, 'omaha'], [524, 'draw']]) {
      ctx.beginPath(); ctx.moveTo(x * k, 628 * k); ctx.lineTo(x * k, 648 * k); ctx.strokeStyle = mix(INK.strand, INK.lit, lit[half]); ctx.stroke()
    }
    return true
  }
  const time = clock(host, frame)

  /** In: 'omaha', 'draw' or null. Out: nothing; that route is the lit one, or both are again. */
  function light(half) {
    want.omaha = half === 'draw' ? 0 : 1; want.draw = half === 'omaha' ? 0 : 1
    if (half) host.dataset.lit = half; else delete host.dataset.lit
    for (const el of [...heldEls, ...boardEls]) {
      if (!time.still) el.style.transition = 'opacity 220ms ease'
      el.style.opacity = half && !playsOf(el).includes(half) ? '0.38' : ''
    }
    time.wake()
  }
  const offs = results.flatMap((el) => {
    const on = () => light(el.dataset.half), off = () => light(results.find((r) => r !== el && r.matches(':hover, :focus'))?.dataset.half ?? null)
    const pairs = [['pointerenter', on], ['pointerleave', off], ['focus', on], ['blur', off]]
    pairs.forEach(([type, fn]) => el.addEventListener(type, fn))
    return () => pairs.forEach(([type, fn]) => el.removeEventListener(type, fn))
  })

  const resize = new ResizeObserver(() => { if (host.clientWidth !== width) layout() })
  resize.observe(host)
  layout()
  // a result's height depends on its fonts; place once more when they are in
  document.fonts?.ready.then(layout)

  /** Stops the clock and the observers; the markup stays as it was laid out. */
  function destroy() { time.stop(); resize.disconnect(); offs.forEach((off) => off()) }
  return { destroy }
}

if (typeof document !== 'undefined') document.querySelectorAll('[data-figure="two-readings"]').forEach((host) => mountRulesFigure(host))
