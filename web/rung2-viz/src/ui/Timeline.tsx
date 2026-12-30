import { legal, potAfter, reach, word, RANKS, ANTE } from '../leduc'
import { SOLVE } from '../solve'
import { advance, boardPending, handOver, jump, lineOver, stateAt, type Walk } from '../timeline'

interface WalkProps {
  walk: Walk
  setWalk: (walk: Walk) => void
}

interface Station {
  label: string
  /** the pot, where this event changed it or a round began */
  pot: number | null
  board: boolean
}

/** One station per event: the deal, each action, the board card. */
function stations(walk: Walk): Station[] {
  const out: Station[] = [{ label: 'Deal', pot: 2 * ANTE, board: false }]
  walk.path.forEach((step, i) => {
    const before = stateAt(walk.path, i)
    const after = stateAt(walk.path, i + 1)
    const pot = potAfter(after.l1, after.board, after.l2)
    if (step.k === 'b') {
      out.push({ label: `Board ${step.v}`, pot, board: true })
      return
    }
    const line = before.board === null ? before.l1 : before.l2
    const moved = pot !== potAfter(before.l1, before.board, before.l2)
    out.push({ label: `P${line.length % 2} ${word(step.v, line)}`, pot: moved ? pot : null, board: false })
  })
  return out
}

/** Who the hand is waiting for at the cursor. */
function next(walk: Walk): string {
  const s = stateAt(walk.path, walk.cur)
  if (boardPending(s)) return 'Board to come'
  return `P${(s.board === null ? s.l1 : s.l2).length % 2} to act`
}

/**
 * The line so far as chips: press one to rewind to it. The stations ahead
 * stay, faint, until a different action replaces them.
 */
export function Path({ walk, setWalk }: WalkProps) {
  const waiting = walk.cur === walk.path.length && !handOver(walk.path, walk.cur)
  return (
    <div className="tl" role="group" aria-label="The line so far">
      <button type="button" className="btn" disabled={walk.cur === 0} onClick={() => setWalk(jump(walk, walk.cur - 1))}>
        ‹ Back
      </button>
      <button
        type="button"
        className="btn over"
        disabled={walk.path.length === 0}
        onClick={() => setWalk({ path: [], cur: 0 })}
      >
        Start over
      </button>
      {stations(walk).map((st, i) => (
        <button
          key={i}
          type="button"
          className={i > walk.cur ? 'stn ahead' : 'stn'}
          title={
            st.board
              ? 'Press to change the board card.'
              : 'Rewinding keeps the stations ahead. Choosing a different action at a station replaces them.'
          }
          // A board station is the card, so pressing it offers the card: it
          // goes to just before the board, not to the seat acting after it.
          onClick={() => setWalk(jump(walk, st.board ? i - 1 : i))}
          aria-current={i === walk.cur && !waiting ? 'step' : undefined}
        >
          {st.label}
          {st.pot !== null && <small> pot {st.pot}</small>}
        </button>
      ))}
      {waiting && (
        <span className="stn" aria-current="step">
          {next(walk)}
        </span>
      )}
    </div>
  )
}

/** The warning before a fork: what a different choice here would drop. */
function ForkNote({ walk }: { walk: Walk }) {
  const ahead = walk.path.length - walk.cur
  if (ahead === 0) return null
  return (
    <p className="mono fork">
      A different choice here replaces the {ahead} step{ahead > 1 ? 's' : ''} ahead.
    </p>
  )
}

/** The acting seat's choices; the one already on the explored line is marked. */
export function NextActions({ walk, setWalk }: WalkProps) {
  const s = stateAt(walk.path, walk.cur)
  const line = s.board === null ? s.l1 : s.l2
  const onPath = walk.path[walk.cur]
  return (
    <>
      <div className="next">
        {legal(line).map((a) => (
          <button
            key={a}
            type="button"
            className={`move ${word(a, line)}${onPath?.v === a ? ' onpath' : ''}`}
            onClick={() => setWalk(advance(walk, { k: 'a', v: a }))}
          >
            {word(a, line)}
            {/* `reach` is a round-1 pass, so round 2 carries no percentage */}
            {s.board === null && <small>{(reach(s.l1 + a, SOLVE.strategy) * 100).toFixed(0)}%</small>}
          </button>
        ))}
      </div>
      <ForkNote walk={walk} />
    </>
  )
}

/** Between the rounds the deck acts: pick the board card. After the hand, say that it is over. */
export function BoardChoice({ walk, setWalk }: WalkProps) {
  const s = stateAt(walk.path, walk.cur)
  if (lineOver(s)) return <p className="mono between">The hand is over on this line. Press a station to go back.</p>
  if (!boardPending(s)) return null
  const onPath = walk.path[walk.cur]
  return (
    <div className="between">
      <div className="next" role="group" aria-label="The board card">
        <span className="label">The board card</span>
        {RANKS.map((b) => (
          <button
            key={b}
            type="button"
            className={`move plain${onPath?.v === b ? ' onpath' : ''}`}
            onClick={() => setWalk(advance(walk, { k: 'b', v: b }))}
          >
            {b}
            {/* two of the six cards are of each rank */}
            <small>{(100 / 3).toFixed(0)}%</small>
          </button>
        ))}
      </div>
      <ForkNote walk={walk} />
    </div>
  )
}
