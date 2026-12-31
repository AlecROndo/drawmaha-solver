import { useEffect, useRef, useState } from 'react'
import type { Engine, HistoryPoint } from '../sim/engine'
import type { Vec3 } from '../sim/game'
import { ACTIONS } from '../sim/game'
import { BIG, SMALL, SX_H, SX_W, WHOLE, ZOOM, cornerShare, grainInk, grainOf, magnify, project, type Corners, type Point } from './SimplexGeometry'
import './Simplex.css'

/** The figure's greys, the same as the site's other figures: a plane's frame, a quiet strand, a lit one. */
const PLANE = '#9aa3af'
const WARM = '#e9e1d4'
const LIT = '#6f7986'
/** Opacity steps grains are sorted into, one fill each. */
const LEVELS = 10
/** Rounds of the current strategy's orbit kept on screen. */
const ORBIT = 300
const CORNERS: Vec3[] = [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
const CENTRE: Vec3 = [1 / 3, 1 / 3, 1 / 3]
/** The corners' names as written beside the small triangle. */
const NAMES = ACTIONS.map((a) => a[0].toUpperCase() + a.slice(1))

/** In: an element and a custom property's name. Out: its value, so the canvas wears the theme's inks. */
function cssVar(el: HTMLElement, name: string): string {
  return getComputedStyle(el).getPropertyValue(name).trim()
}

/** In: a triangle at the design size and a scale. Out: the same triangle in CSS px. */
function scaled(corners: Corners, k: number): Corners {
  return corners.map(([x, y]) => [x * k, y * k]) as Corners
}

/** In: a context and three corners. Out: nothing; the triangle is the current path. */
function outline(ctx: CanvasRenderingContext2D, c: Corners): void {
  ctx.beginPath()
  ctx.moveTo(c[0][0], c[0][1])
  ctx.lineTo(c[1][0], c[1][1])
  ctx.lineTo(c[2][0], c[2][1])
  ctx.closePath()
}

/** In: a context, the points of a path, a width and an ink. Out: nothing; one fine line through them. */
function thread(ctx: CanvasRenderingContext2D, points: Point[], width: number, ink: string, alpha: number): void {
  if (points.length < 2) return
  ctx.beginPath()
  ctx.moveTo(points[0][0], points[0][1])
  for (let i = 1; i < points.length; i++) ctx.lineTo(points[i][0], points[i][1])
  ctx.lineWidth = width
  ctx.lineJoin = 'round'
  ctx.strokeStyle = ink
  ctx.globalAlpha = alpha
  ctx.stroke()
  ctx.globalAlpha = 1
}

/** In: a context, a point and a half-length. Draws the registration cross that marks the Nash. */
function cross(ctx: CanvasRenderingContext2D, [x, y]: Point, s: number, ink: string): void {
  ctx.beginPath()
  ctx.moveTo(x - s, y)
  ctx.lineTo(x + s, y)
  ctx.moveTo(x, y - s)
  ctx.lineTo(x, y + s)
  ctx.lineWidth = 1
  ctx.strokeStyle = ink
  ctx.stroke()
}

/** In: a context, a point, the paper and the ink. Draws "the average now": a 5 px paper ring with a 2 px ink dot. */
function ring(ctx: CanvasRenderingContext2D, [x, y]: Point, paper: string, ink: string): void {
  ctx.beginPath()
  ctx.arc(x, y, 5, 0, Math.PI * 2)
  ctx.fillStyle = paper
  ctx.fill()
  ctx.lineWidth = 0.9
  ctx.strokeStyle = LIT
  ctx.stroke()
  ctx.beginPath()
  ctx.arc(x, y, 2, 0, Math.PI * 2)
  ctx.fillStyle = ink
  ctx.fill()
}

/**
 * In: a context, the run's history, the large triangle, the magnification and the ink.
 * Draws one grain per recorded round at that round's average strategy, the newest in full ink and
 * the oldest thinned towards 30%. Grains are filled in batches by opacity, so a long run is ten fills.
 */
function grains(ctx: CanvasRenderingContext2D, history: HistoryPoint[], big: Corners, z: number, ink: string): void {
  const piles: (Path2D | null)[] = new Array(LEVELS).fill(null)
  const n = history.length
  for (let i = 0; i < n; i++) {
    const [x, y] = project(magnify(history[i].avg, z), big)
    const [dx, dy, r] = grainOf(i)
    const level = Math.min(LEVELS - 1, Math.floor(grainInk(i, n) * LEVELS))
    const pile = piles[level] ?? (piles[level] = new Path2D())
    pile.moveTo(x + dx + r, y + dy)
    pile.arc(x + dx, y + dy, r, 0, Math.PI * 2)
  }
  ctx.fillStyle = ink
  piles.forEach((pile, level) => {
    if (!pile) return
    ctx.globalAlpha = (level + 0.5) / LEVELS
    ctx.fill(pile)
  })
  ctx.globalAlpha = 1
}

/**
 * In: a context, text, a point, an alignment and the canvas width. Writes the text there, moved
 * just enough to stay on the canvas, so a corner's name is whole on a phone too.
 */
function label(ctx: CanvasRenderingContext2D, text: string, x: number, y: number, align: CanvasTextAlign, width: number): void {
  const w = ctx.measureText(text).width
  const left = align === 'center' ? x - w / 2 : align === 'right' || align === 'end' ? x - w : x
  ctx.textAlign = 'left'
  // the type keeps its size while the figure scales, so on a phone a corner's name is held above the canvas's foot
  ctx.fillText(text, Math.max(1, Math.min(width - w - 1, left)), Math.min(y, (width * SX_H) / SX_W - 4))
}

/**
 * In: the canvas's context, its width in CSS px, the run, and the theme's inks.
 * Draws the whole figure for the run as it stands. In self-play: a small whole triangle as locator
 * (the average's path, the current strategy's orbit, an ink outline of the middle sixth) and a large
 * triangle that is that middle, six times over, with one grain a round spiralling in to the cross.
 * Against a fixed mix or a person there is no centre to magnify, so the whole triangle is drawn large.
 */
function paint(ctx: CanvasRenderingContext2D, width: number, engine: Engine, inks: { ink: string; muted: string; paper: string; rule: string; mono: string }): void {
  const k = width / SX_W
  const history = engine.history
  const selfPlay = engine.config.mode === 'self-play'
  const z = selfPlay ? ZOOM : 1
  const big = scaled(selfPlay ? BIG : WHOLE, k)
  ctx.clearRect(0, 0, width, SX_H * k)

  if (selfPlay) {
    const small = scaled(SMALL, k)
    outline(ctx, small)
    ctx.lineWidth = 0.9
    ctx.strokeStyle = PLANE
    ctx.stroke()
    ctx.save()
    outline(ctx, small)
    ctx.clip()
    // the current strategy never settles: its last rounds, older ones fainter
    const from = Math.max(0, history.length - ORBIT)
    thread(ctx, history.slice(from).map((h) => project(h.cur, small)), 0.6, PLANE, 0.7)
    thread(ctx, history.map((h) => project(h.avg, small)), 0.75, LIT, 1)
    ctx.restore()
    const inner = CORNERS.map((c) => project(magnify(c, 1 / ZOOM), small)) as Corners
    // two dotted guides say that the large triangle is this small one
    ctx.setLineDash([1, 4])
    ctx.lineWidth = 1
    ctx.strokeStyle = PLANE
    ctx.beginPath()
    ctx.moveTo(inner[0][0], inner[0][1])
    ctx.lineTo(big[0][0], big[0][1])
    ctx.moveTo(inner[2][0], inner[2][1])
    ctx.lineTo(big[2][0], big[2][1])
    ctx.stroke()
    ctx.setLineDash([])
    outline(ctx, inner)
    ctx.lineWidth = 0.9
    ctx.strokeStyle = inks.ink
    ctx.stroke()
    if (history.length > 0) {
      const [x, y] = project(history[history.length - 1].avg, small)
      ctx.beginPath()
      ctx.arc(x, y, 1.6, 0, Math.PI * 2)
      ctx.fillStyle = inks.ink
      ctx.fill()
    }
    ctx.font = `400 12px ${inks.mono}`
    ctx.fillStyle = inks.muted
    label(ctx, NAMES[0], small[0][0], small[0][1] + 18, 'left', width)
    label(ctx, NAMES[1], small[1][0], small[1][1] + 18, 'right', width)
    label(ctx, NAMES[2], small[2][0], Math.max(10, small[2][1] - 8), 'center', width)
  }

  // the large triangle: a hairline frame over a faint grid, every other family of lines warm
  outline(ctx, big)
  ctx.fillStyle = inks.paper
  ctx.fill()
  ctx.save()
  outline(ctx, big)
  ctx.clip()
  for (let i = 0; i < 3; i++) {
    ctx.beginPath()
    for (const share of [0.25, 0.5, 0.75]) {
      const a: Vec3 = [0, 0, 0], b: Vec3 = [0, 0, 0]
      a[i] = share
      a[(i + 1) % 3] = 1 - share
      b[i] = share
      b[(i + 2) % 3] = 1 - share
      const p = project(a, big), q = project(b, big)
      ctx.moveTo(p[0], p[1])
      ctx.lineTo(q[0], q[1])
    }
    ctx.lineWidth = 0.8
    ctx.strokeStyle = i === 2 ? WARM : inks.rule
    ctx.stroke()
  }
  if (!selfPlay) {
    const from = Math.max(0, history.length - ORBIT)
    thread(ctx, history.slice(from).map((h) => project(h.cur, big)), 0.6, PLANE, 0.7)
  }
  thread(ctx, history.map((h) => project(magnify(h.avg, z), big)), 0.75, LIT, 0.7)
  grains(ctx, history, big, z, inks.ink)
  ctx.restore()
  outline(ctx, big)
  ctx.lineWidth = 0.9
  ctx.strokeStyle = PLANE
  ctx.stroke()

  cross(ctx, project(CENTRE, big), 9, inks.ink)
  if (history.length > 0) {
    const now = magnify(history[history.length - 1].avg, z)
    // early in a run the average is still outside the magnified view: the locator's dot shows it then
    if (Math.min(...now) >= -0.02) ring(ctx, project(now, big), inks.paper, inks.ink)
  }

  const pct = selfPlay ? ` ${Math.round(cornerShare(z) * 100)}%` : ''
  ctx.font = `500 12px ${inks.mono}`
  ctx.letterSpacing = '0.08em'
  ctx.fillStyle = inks.muted
  label(ctx, `${ACTIONS[0]}${pct}`.toUpperCase(), big[0][0], big[0][1] + 24, 'center', width)
  label(ctx, `${ACTIONS[1]}${pct}`.toUpperCase(), big[1][0], big[1][1] + 24, 'center', width)
  label(ctx, `${ACTIONS[2]}${pct}`.toUpperCase(), big[2][0], big[2][1] - 14, 'center', width)
  ctx.letterSpacing = '0px'
}

/** What a reader who cannot see the triangle is told it shows, by mode. */
const SAYS = {
  'self-play':
    'A triangle whose corners are pure rock, paper and scissors, drawn small and whole, and its centre drawn large, six times over. The average strategy spirals in to the centre, the uniform Nash; the current strategy keeps orbiting it.',
  'vs-fixed':
    'A triangle whose corners are pure rock, paper and scissors. Against a fixed opponent the average strategy leaves the centre for the corner that beats it.',
  'vs-you':
    'A triangle whose corners are pure rock, paper and scissors. Against you the average strategy follows your habits around the triangle.',
} as const

/**
 * The strategy triangle. In: the run (`engine`, replaced on reset), `version`, which changes
 * whenever the run has moved, and whether it is running.
 * It moves only when the run does: each recorded round adds one grain at the new average and
 * extends the strand, and at ×100 and ×10k the figure is redrawn once per update. Paused is its
 * rest state, so reduced motion needs nothing more than the page opening paused.
 */
export function SimplexPlot({ engine, version }: { engine: Engine; version: number; running?: boolean }) {
  const hostRef = useRef<HTMLDivElement>(null)
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const [width, setWidth] = useState(0)

  useEffect(() => {
    const host = hostRef.current
    if (!host) return
    const watch = new ResizeObserver(() => setWidth(host.clientWidth))
    watch.observe(host)
    return () => watch.disconnect()
  }, [])

  useEffect(() => {
    const canvas = canvasRef.current
    const ctx = canvas?.getContext('2d')
    if (!canvas || !ctx || !width) return
    const dpr = Math.min(3, window.devicePixelRatio || 1)
    const w = Math.round(width * dpr), h = Math.round(((width * SX_H) / SX_W) * dpr)
    if (canvas.width !== w || canvas.height !== h) {
      canvas.width = w
      canvas.height = h
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
    paint(ctx, width, engine, {
      ink: cssVar(canvas, '--ink'),
      muted: cssVar(canvas, '--ink-3'),
      paper: cssVar(canvas, '--paper'),
      rule: cssVar(canvas, '--rule'),
      mono: cssVar(canvas, '--mono'),
    })
  }, [engine, version, width])

  return (
    <div className="sx" ref={hostRef} role="img" aria-label={SAYS[engine.config.mode]}>
      <canvas ref={canvasRef} aria-hidden="true" />
    </div>
  )
}
