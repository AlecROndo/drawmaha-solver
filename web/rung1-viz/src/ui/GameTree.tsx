import { useEffect, useRef } from 'react'
import { onReducedMotion, reducedMotion } from '../../../rung0-viz/src/bench/motion'
import {
  CARDS,
  CARD_SYMBOL,
  DECISION_NODES,
  NODE_H,
  TERMINAL_NODES,
  TREE_H,
  TREE_W,
  actionLabel,
  infosetKey,
  type BetProbability,
  type Card,
} from '../kuhn'
import { GRAINS_PER_HAND, branches, drift, edgeShare, fade, grain, measure, pathOf, pointOn } from './GameTreeGrains'
import './GameTree.css'

/**
 * The whole game and the whole strategy in one picture.
 *
 * Kuhn's tree is four decisions and five ways to finish, so it fits on screen intact and every
 * information set can be drawn where it sits. Each decision is a box of three bars, one per card
 * the acting player might hold: how often they bet there, or call where they face a bet. The
 * twelve bars are the twelve information sets: the strategy table, laid out as the tree it belongs to.
 *
 * The tick on each bar is whatever answer the caller grades against (the closed-form equilibrium
 * on the solve tab, the exact best response on the exploit tab), which is why the numbers arrive
 * as props. A branch is a strand whose grains are the share of all hands that take it, read from
 * the same strategy; while the playhead runs they drift from node to node.
 */

/** Inside a decision box: where the bars start and stop, and the rows' pitch. */
const BAR_X = 44
const BAR_END = 58
const BAR_H = 3
const ROW_TOP = 44
const ROW_H = 20
/** Opacity steps grains are sorted into, one fill each. */
const LEVELS = 10

const BRANCHES = branches()
const MEASURED = BRANCHES.map(measure)
const POOL = BRANCHES.map((_, b) => Array.from({ length: GRAINS_PER_HAND }, (_, i) => grain(i, b)))

export interface GameTreeProps {
  index: number
  /** infoset label ("K", "Jpb", ...) to P(bet) at each checkpoint */
  bet: Record<string, number[]>
  /** where each bar belongs, or null when no ground truth applies */
  hairline: Record<string, number> | null
  /** infosets the visitor has pinned, label to P(bet): exploit tab only */
  locked?: Record<string, number>
  /** provided only when rows are clickable; absence makes the tree read-only */
  onToggleLock?: (key: string) => void
  /** whether the playhead is running: grains drift and bars ease only then */
  playing?: boolean
}

interface NodeBoxProps extends GameTreeProps {
  node: (typeof DECISION_NODES)[number]
}

/**
 * One decision: a hairline box, its caption, and a row per card with the card's letter, a 3 px bar
 * of how often it bets (red) or calls (green) on a hairline track, a tick at the graded answer and
 * the number. On the exploit tab a row is a button that pins or frees that information set.
 */
function NodeBox({ node, index, bet, hairline, locked, onToggleLock }: NodeBoxProps) {
  const left = node.cx - node.w / 2
  const top = node.cy - NODE_H / 2
  const barW = node.w - BAR_X - BAR_END
  const kind = node.key.endsWith('b') ? 'call' : 'bet'
  return (
    <g>
      <rect className="gt-node" x={left} y={top} width={node.w} height={NODE_H} rx={2} />
      <text className="gt-caption" x={left + 14} y={top + 22}>
        {node.caption.toUpperCase()}
      </text>
      {CARDS.map((card, row) => {
        const key = infosetKey(card as Card, node.key)
        const pinned = locked?.[key]
        const p = pinned ?? bet[key][index]
        const exact = hairline?.[key]
        const y = top + ROW_TOP + row * ROW_H
        return (
          <g
            key={key}
            className="gt-row"
            onClick={onToggleLock ? () => onToggleLock(key) : undefined}
            // A row that announces itself as a button has to behave like one: reachable by Tab,
            // and fired by Enter or Space.
            tabIndex={onToggleLock ? 0 : undefined}
            onKeyDown={
              onToggleLock
                ? (event) => {
                    if (event.key !== 'Enter' && event.key !== ' ') return
                    // Space would otherwise scroll the page out from under the row just activated.
                    event.preventDefault()
                    onToggleLock(key)
                  }
                : undefined
            }
            role={onToggleLock ? 'button' : undefined}
            aria-pressed={onToggleLock ? pinned !== undefined : undefined}
            aria-label={onToggleLock ? `Lock ${key}` : undefined}
          >
            {/* Hit area: the bar alone is 3 px tall, too small to click at. */}
            {onToggleLock && <rect className="gt-hit" x={left + 6} y={y - ROW_H / 2} width={node.w - 12} height={ROW_H} rx={2} />}
            <text className="gt-letter" x={left + 14} y={y + 4}>
              {CARD_SYMBOL[card]}
            </text>
            <line className="gt-track" x1={left + BAR_X} x2={left + BAR_X + barW} y1={y} y2={y} />
            <rect
              className="gt-fill"
              data-kind={kind}
              data-locked={pinned === undefined ? undefined : ''}
              x={left + BAR_X}
              y={y - BAR_H / 2}
              width={barW}
              height={BAR_H}
              style={{ transform: `scaleX(${Math.max(0, Math.min(1, p))})` }}
            />
            {exact !== undefined && (
              <line className="gt-tick" x1={left + BAR_X} x2={left + BAR_X} y1={y - 6} y2={y + 6} style={{ transform: `translateX(${exact * barW}px)` }} />
            )}
            <text className="gt-value" data-locked={pinned === undefined ? undefined : ''} x={left + node.w - 14} y={y + 4} textAnchor="end">
              {p.toFixed(2)}
            </text>
          </g>
        )
      })}
    </g>
  )
}

/**
 * In: the canvas, its width in CSS px, how many grains each branch shows (fractions allowed: the
 * last grain is that much visible) and the seconds the tree has played. Draws every grain where
 * its even drift puts it, batched by opacity so a frame is ten fills.
 */
function paint(canvas: HTMLCanvasElement, width: number, counts: number[], seconds: number): void {
  const ctx = canvas.getContext('2d')
  if (!ctx || !width) return
  const dpr = Math.min(3, window.devicePixelRatio || 1)
  const k = width / TREE_W
  const w = Math.round(width * dpr), h = Math.round(TREE_H * k * dpr)
  if (canvas.width !== w || canvas.height !== h) {
    canvas.width = w
    canvas.height = h
  }
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
  ctx.clearRect(0, 0, width, TREE_H * k)
  const piles: (Path2D | null)[] = new Array(LEVELS).fill(null)
  const at = new Float32Array(2)
  BRANCHES.forEach((_, b) => {
    const m = MEASURED[b], n = counts[b]
    for (let i = 0; i < n; i++) {
      const g = POOL[b][i]
      const f = drift(g.rest, g.pace, m.length * k, seconds)
      const alpha = g.ink * fade(f) * Math.min(1, n - i)
      if (alpha < 0.03) continue
      pointOn(m, f, g.across, at)
      const level = Math.min(LEVELS - 1, Math.floor(alpha * LEVELS))
      const pile = piles[level] ?? (piles[level] = new Path2D())
      pile.moveTo(at[0] * k + g.r, at[1] * k)
      pile.arc(at[0] * k, at[1] * k, g.r, 0, Math.PI * 2)
    }
  })
  ctx.fillStyle = getComputedStyle(canvas).getPropertyValue('--ink').trim() || '#10141a'
  piles.forEach((pile, level) => {
    if (!pile) return
    ctx.globalAlpha = (level + 0.5) / LEVELS
    ctx.fill(pile)
  })
  ctx.globalAlpha = 1
}

/** What the grains stand at between frames. */
export interface Grains {
  /** grains on each branch now, on the way to `target`'s share of them */
  counts: number[]
  target: number[]
  /** how long the tree has played */
  seconds: number
  width: number
  /** whether the tree is in view */
  seen: boolean
}

/**
 * Keeps the canvas drawn until the returned function is called. A frame loop drifts the grains only
 * while the tree is playing, in view, in a visible tab and the reader does not ask for reduced
 * motion; each of these is obeyed as it changes. Otherwise the grains stand still.
 */
export function runGrains(canvas: HTMLCanvasElement, s: Grains, playing: boolean): () => void {
  let frame = 0, last = 0
  /** Draws the grains as they stand; with `dt` it first moves the clock and eases the counts. */
  const draw = (dt: number) => {
    s.counts = s.counts.map((c, b) => {
      const want = s.target[b] * GRAINS_PER_HAND
      return dt > 0 ? c + (want - c) * (1 - Math.exp((-dt * 3) / 0.22)) : want
    })
    s.seconds += dt
    paint(canvas, s.width, s.counts, s.seconds)
  }
  const tick = (now: number) => {
    draw(Math.min(0.05, (now - last) / 1000 || 0.016))
    last = now
    frame = requestAnimationFrame(tick)
  }
  /** Starts or stops the frames to match what the reader can see; stopped, it draws the still once. */
  const sync = () => {
    cancelAnimationFrame(frame)
    if (playing && !reducedMotion() && s.seen && !document.hidden) {
      last = performance.now()
      frame = requestAnimationFrame(tick)
    } else draw(0)
  }
  const resize = new ResizeObserver(() => {
    s.width = canvas.clientWidth
    draw(0)
  })
  const watch = new IntersectionObserver((entries) => {
    s.seen = entries[entries.length - 1].isIntersecting
    sync()
  })
  resize.observe(canvas)
  watch.observe(canvas)
  document.addEventListener('visibilitychange', sync)
  const deaf = onReducedMotion(sync)
  s.width = canvas.clientWidth
  sync()
  return () => {
    cancelAnimationFrame(frame)
    resize.disconnect()
    watch.disconnect()
    document.removeEventListener('visibilitychange', sync)
    deaf()
  }
}

/**
 * In: the share of hands on each branch and whether the playhead runs. Out: a ref for the canvas.
 * How many grains each branch carries follows the strategy on screen, easing over 220 ms while
 * playing and at once when paused.
 */
function useGrains(shares: number[], playing: boolean) {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const state = useRef<Grains>({ counts: shares.map((s) => s * GRAINS_PER_HAND), target: shares, seconds: 0, width: 0, seen: true })
  const signature = shares.map((s) => s.toFixed(4)).join()

  useEffect(() => (canvasRef.current ? runGrains(canvasRef.current, state.current, playing) : undefined), [playing])

  // a new strategy on screen: the running loop eases towards it; a paused tree is redrawn with it at once
  useEffect(() => {
    const s = state.current
    s.target = shares
    if (canvasRef.current && !playing) {
      s.counts = shares.map((v) => v * GRAINS_PER_HAND)
      paint(canvasRef.current, s.width, s.counts, s.seconds)
    }
    // `signature` stands for `shares`, which is a new array on every render
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [signature, playing])

  return canvasRef
}

export function GameTree(props: GameTreeProps) {
  const { index, bet, locked, onToggleLock, playing = false } = props
  const betAt: BetProbability = (card, history) => {
    const key = infosetKey(card, history)
    return locked?.[key] ?? bet[key][index]
  }
  const shares = BRANCHES.map((b) => edgeShare(b.from, b.act, betAt))
  const canvasRef = useGrains(shares, playing)

  return (
    <div className="gt-frame">
      <p className="mono gt-hint">Swipe the tree sideways to follow a hand to its end.</p>
      <div className="gt">
        <div className="gt-inner" data-playing={playing ? '' : undefined}>
          <canvas ref={canvasRef} aria-hidden="true" />
          <svg
            viewBox={`0 0 ${TREE_W} ${TREE_H}`}
            role={onToggleLock ? 'group' : 'img'}
            aria-label="The Kuhn poker tree: four decisions, each with a bar for jack, queen and king showing how often the strategy bets or calls there, and five ways the hand ends."
          >
            {BRANCHES.map((b) => {
              const c = b.curve
              // the action's name sits at the arriving end: above a branch that climbs, below one that falls
              const above = c[7] <= c[1] && b.from !== 'pb'
              return (
                <g key={`${b.from}-${b.act}`}>
                  <path className="gt-strand" d={pathOf(b)} />
                  <text className="gt-act" x={c[6] - 10} y={c[7] + (above ? -12 : 20)} textAnchor="end">
                    {actionLabel(b.act, b.from)}
                  </text>
                </g>
              )
            })}
            {TERMINAL_NODES.map((leaf) => (
              <g key={leaf.key}>
                <text className="gt-leaf-code" x={leaf.x + 12} y={leaf.y - 4}>
                  {leaf.key}
                </text>
                <text className="gt-leaf-text" x={leaf.x + 12} y={leaf.y + 13}>
                  {leaf.text}
                </text>
              </g>
            ))}
            {DECISION_NODES.map((node) => (
              <NodeBox key={node.key || 'root'} node={node} {...props} />
            ))}
          </svg>
        </div>
      </div>
    </div>
  )
}
