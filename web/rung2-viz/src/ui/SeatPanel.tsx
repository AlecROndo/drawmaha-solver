import { useState } from 'react'
import { Slider } from '../../../rung0-viz/src/bench/parts'
import { keyFor, rankWeights, word, RANKS, type Act, type Rank } from '../leduc'
import { SOLVE } from '../solve'
import { boardPending, lineOver, stateAt, type Line, type Walk } from '../timeline'
import { MixBar } from './MixBar'
import { NextActions } from './Timeline'
import { actsOf, pct, type Row } from './mix'
import { activeStrategy, type Exploit } from './useExploit'

const SAME = 1e-4

/** Whether two rows are different strategies, past rounding. */
const rowsDiffer = (a: Row, b: Row): boolean => actsOf(a).some((act) => Math.abs((a[act] ?? 0) - (b[act] ?? 0)) > SAME)

/**
 * What the seat likely holds, before a word about what it does: a row can bet
 * every king while kings are nearly gone from the range, filtered out by the
 * deal, the board and the line. It reads the response once a run exists,
 * since edited strategies move ranges too.
 */
function Holding({ seat, s, x }: { seat: 0 | 1; s: Line; x: Exploit }) {
  const weights = rankWeights(seat, s, activeStrategy(x.run))
  return (
    <div className="holding mono">
      <span>Likely holding</span>
      <span>
        {RANKS.map((r, i) => (
          <span key={r}>
            {r} <b>{pct(weights[i])}</b>
          </span>
        ))}
      </span>
      <div className="range">
        {RANKS.map(
          (r, i) => weights[i] > 0.0005 && <i key={r} className={r} style={{ width: `${(weights[i] * 100).toFixed(2)}%` }} />,
        )}
      </div>
    </div>
  )
}

interface Spot {
  board: Rank | null
  l1: string
  l2: string
  /** the round line the spot's actor is reading */
  ctx: string
  /** set when this is a look BACK at an action already taken */
  took: Act | null
}

/** Seats alternate within a round, so index parity names the actor. */
const lastIndexBySeat = (line: string, seat: number): number => {
  for (let i = line.length - 1; i >= 0; i--) if (i % 2 === seat) return i
  return -1
}

/**
 * The spot a waiting seat last acted at — its own action, not merely the
 * line's last one, which after a call belongs to the other seat. Searches the
 * current round first, then round 1 once the board is out.
 */
function lastActed(seat: number, s: Line): Spot | null {
  if (s.board !== null) {
    const i = lastIndexBySeat(s.l2, seat)
    if (i >= 0) {
      const ctx = s.l2.slice(0, i)
      return { board: s.board, l1: s.l1, l2: ctx, ctx, took: s.l2[i] as Act }
    }
  }
  const i = lastIndexBySeat(s.l1, seat)
  if (i < 0) return null
  const ctx = s.l1.slice(0, i)
  return { board: null, l1: ctx, l2: '', ctx, took: s.l1[i] as Act }
}

/**
 * One seat at the node the cursor is on: its actions when it is to act, what
 * it likely holds, then a row per rank. A row can be locked (◇ to ◆) and
 * edited; a locked row is what the exploit run holds still. Wherever a row has
 * moved off Nash, the Nash mix stays under it as a slim lane.
 */
export function SeatPanel({
  seat,
  walk,
  setWalk,
  x,
}: {
  seat: 0 | 1
  walk: Walk
  setWalk: (walk: Walk) => void
  x: Exploit
}) {
  const [editing, setEditing] = useState<string | null>(null)
  const s = stateAt(walk.path, walk.cur)
  const line = s.board === null ? s.l1 : s.l2
  const over = lineOver(s)
  // Between rounds it is the deck's turn, so neither seat is to act.
  const acting = !over && !boardPending(s) && seat === line.length % 2
  const spot: Spot | null = acting ? { board: s.board, l1: s.l1, l2: s.l2, ctx: line, took: null } : lastActed(seat, s)

  return (
    <section className={acting ? 'seat acting' : 'seat'} aria-label={`Player ${seat}`}>
      <h2>{`P${seat}${acting ? ' is to act' : over ? ': the hand is over' : ' is waiting'}`}</h2>
      <p className="cap">
        {acting
          ? 'What each rank does at this spot. Pick an action to follow it.'
          : spot
            ? 'What each rank did at this seat’s last decision on the line.'
            : 'This seat has not acted yet in the hand.'}
      </p>
      {acting && <NextActions walk={walk} setWalk={setWalk} />}
      <Holding seat={seat} s={s} x={x} />
      {spot !== null &&
        RANKS.map((r) => {
          const key = keyFor(r, spot.board, spot.l1, spot.l2)
          const nash = SOLVE.strategy[key]
          if (!nash) return null
          const locked = x.locked[key]
          // A lock being edited shows at once; else the run's response; else Nash.
          const row = locked ?? x.run?.strategy[key] ?? nash
          const most = Math.max(...actsOf(row).map((a) => row[a]!))
          return (
            <div key={r} className="rankrow">
              <span className="rank">{r}</span>
              <div>
                <MixBar row={row} line={spot.ctx} className={locked ? 'held' : ''} />
                {rowsDiffer(row, nash) && (
                  <MixBar row={nash} line={spot.ctx} className="was" label="the Nash baseline before your edit" />
                )}
              </div>
              <span className="mono nums">
                {spot.took !== null ? (
                  <span>
                    took <b>{`${word(spot.took, spot.ctx)} ${pct(row[spot.took] ?? 0)}`}</b>
                  </span>
                ) : (
                  actsOf(row).map((a) => {
                    const said = `${word(a, spot.ctx)} ${pct(row[a]!)}`
                    return <span key={a}>{row[a] === most ? <b>{said}</b> : said}</span>
                  })
                )}
              </span>
              <button
                type="button"
                className="lockbtn"
                title={locked ? 'Clear this lock' : 'Lock this row and edit it'}
                aria-label={`Lock ${r} at this spot`}
                aria-pressed={locked !== undefined}
                onClick={() => {
                  x.toggleLock(key)
                  setEditing(locked ? null : key)
                }}
              >
                {locked ? '◆' : '◇'}
              </button>
              {locked && editing === key && (
                <div className="editor mono">
                  {actsOf(locked).map((a) => (
                    <div key={a}>
                      <span>{word(a, spot.ctx)}</span>
                      <Slider
                        label={`${r}: how often to ${word(a, spot.ctx)}, in percent`}
                        min={0}
                        max={100}
                        value={Math.round(locked[a]! * 100)}
                        onChange={(v) => x.setLockValue(key, a, v / 100)}
                      />
                      <b>{pct(locked[a]!)}</b>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )
        })}
    </section>
  )
}
