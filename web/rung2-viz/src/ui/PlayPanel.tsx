import type { Dispatch, SetStateAction } from 'react'
import { legal, potAfter, roundInFor, word, BETS, type Rank } from '../leduc'
import { nextHand, playAct, roundLine, type Hand, type PlayRow, type Session } from '../play'
import { SOLVE } from '../solve'
import { MixBar } from './MixBar'
import { actsOf, pct } from './mix'

type ActionRow = Extract<PlayRow, { kind: 'action' }>

/** One of Leduc's cards, by rank alone: face up, face down, or not dealt yet. */
function LetterCard({ rank, hidden }: { rank?: Rank | null; hidden?: boolean }) {
  if (hidden) return <span className="cardface back" role="img" aria-label="a card, face down" />
  if (!rank) return <span className="cardface empty" role="img" aria-label="no card yet" />
  return (
    <span className="cardface letter" role="img" aria-label={rank}>
      <b>{rank}</b>
    </span>
  )
}

/** Your decision after the fact: the solver's mix there, where the roll fell in it, and how far off you were. */
function Graded({ row }: { row: ActionRow }) {
  const off = Math.round(row.mistake ?? 0)
  return (
    <div>
      <h3>{row.label}</h3>
      <MixBar row={row.mix} line={row.line} roll={row.roll} />
      <p className="mono nums">
        {actsOf(row.mix).filter((a) => a === row.act || row.mix[a]! >= 0.005).map((a) => {
          const said = `${word(a, row.line)} ${pct(row.mix[a]!)}`
          return <span key={a}>{a === row.act ? <b>{said}</b> : said}</span>
        })}
      </p>
      {row.roll !== null && (
        <p className="mono">
          roll {row.roll}{' '}
          <b>{off === 0 ? 'Matches the solver at this roll' : `${off} point${off === 1 ? '' : 's'} off; at this roll the solver would ${word(row.correct!, row.line)}`}</b>
        </p>
      )}
    </div>
  )
}

/** The hand row by row. Your rows carry the grade; the solver's mix stays hidden, like its card. */
function Coach({ hand, outcome }: { hand: Hand; outcome: string | null }) {
  // The rows round their mistakes, so the total adds up what a reader sees.
  const mistakes = hand.rows.reduce((sum, r) => sum + (r.kind === 'action' ? Math.round(r.mistake ?? 0) : 0), 0)
  return (
    <aside className="told coach" aria-label="The hand, decision by decision">
      <span className="label">Coach · the solver's mix at your spots</span>
      <ol aria-live="polite">
        {hand.rows.map((row, i) => (
          <li key={i}>
            <span className="label">{row.kind === 'board' ? 'Board' : row.human ? 'You' : 'Solver'}</span>
            {row.kind === 'board' ? <LetterCard rank={row.rank} /> : row.human ? <Graded row={row} /> : <h3>{row.label}</h3>}
          </li>
        ))}
        {outcome === null ? (
          <li className="wait">
            <span className="label">You</span>
            <h3>Your move</h3>
          </li>
        ) : (
          <li>
            <span className="label">Result</span>
            <div>
              <h3>{outcome}</h3>
              <p className="mono">
                {`you held ${hand.cards[hand.humanSeat].rank}, the solver ${hand.cards[1 - hand.humanSeat].rank}`}
              </p>
            </div>
          </li>
        )}
      </ol>
      <p className="mono total">
        <span>Points off, lower is better ↓</span> <b>{mistakes}</b>
      </p>
    </aside>
  )
}

/** What a finished hand paid, in words. */
const outcomeOf = (result: number): string =>
  result === 0 ? 'A push' : result > 0 ? `You win ${result}` : `The solver wins ${-result}`

/**
 * One hand against the committed solve, which samples its final average
 * strategy and never adapts. The session lives in App, so switching views
 * keeps a hand in progress; the moves are `play.ts`'s pure functions, applied
 * as updaters so a doubled click cannot act on a stale hand.
 */
export function PlayPanel({ session, setSession }: { session: Session; setSession: Dispatch<SetStateAction<Session>> }) {
  const { hand, chips, hands } = session
  const you = hand.humanSeat
  const bot = (1 - you) as 0 | 1
  const over = hand.result !== null
  const outcome = over ? outcomeOf(hand.result!) : null
  const line = roundLine(hand)
  const size = BETS[hand.board === null ? 0 : 1]
  const inFor = roundInFor(line, size)

  /** The seat's last action, and the chips it has in front of it this round. */
  const did = (seat: 0 | 1): string => {
    const last = hand.rows.findLast((r): r is ActionRow => r.kind === 'action' && r.seat === seat)
    const front = !over && inFor[seat] > 0 ? `${inFor[seat]} in front` : ''
    return [last?.label, front].filter(Boolean).join(' · ')
  }

  return (
    <section className="sat" aria-label="Play a hand against the solver">
      <div className="table">
        <div>
          <h2 className="turn">
            {outcome ?? 'You to act'}
            <span>{`· hand ${over ? hands : hands + 1}, you are P${you}, round ${hand.board === null ? 1 : 2}`}</span>
          </h2>
          <div className="place">
            <span className="label">
              The solver<b>P{bot}</b>
            </span>
            <LetterCard key={`${hands}-${over}`} rank={hand.cards[bot].rank} hidden={!over} />
            <span className="did">{did(bot)}</span>
          </div>
          <div className="place">
            <span className="label">Board</span>
            <LetterCard key={hand.board} rank={hand.board} />
            <span className="pot">
              <span className="label">Pot</span> <b>{potAfter(hand.l1, hand.board, hand.l2)}</b>
            </span>
          </div>
          <div className="place">
            <span className="label">
              You<b>P{you}</b>
            </span>
            <LetterCard rank={hand.cards[you].rank} />
            <span className="did">{did(you)}</span>
          </div>
          {/* the buttons keep their places, so the keyboard keeps its focus from one hand to the next */}
          <div className="moves">
            {over ? (
              <button
                key={0}
                type="button"
                className="move plain"
                onClick={() => setSession((s) => nextHand(s, SOLVE.strategy))}
              >
                Deal the next hand
              </button>
            ) : (
              legal(line).map((a, i) => {
                const price = roundInFor(line + a, size)[you] - inFor[you]
                return (
                  <button
                    key={i}
                    type="button"
                    className={`move ${word(a, line)}`}
                    onClick={() => setSession((s) => playAct(s, a, SOLVE.strategy))}
                  >
                    {word(a, line)} {price > 0 && <b>{price}</b>}
                  </button>
                )
              })
            )}
          </div>
          <p className="mono">
            {over ? (
              'Both cards are shown after every hand, a fold included.'
            ) : (
              <>
                <b>{`Roll ${hand.pendingRoll}.`}</b> A low roll takes the aggressive action, a high roll gives up; the
                coach grades your choice against the solver's mix once you have made it.
              </>
            )}
          </p>

          <div className="sitting">
            <dl className="tally">
              <div>
                <dt>Hands</dt>
                <dd>{hands}</dd>
              </div>
              <div>
                <dt>Your chips</dt>
                <dd>{chips > 0 ? `+${chips}` : chips < 0 ? `−${-chips}` : 0}</dd>
              </div>
              <div>
                <dt>Per hand</dt>
                <dd>{hands === 0 ? '—' : (chips / hands).toFixed(3).replace('-', '−')}</dd>
              </div>
            </dl>
            <p className="mono">
              The solver samples the committed {SOLVE.iterations.toLocaleString('en-US')}-iteration average strategy,
              exploitable by {SOLVE.exploitabilityAverage.toFixed(3)} chips/hand. It never adapts. Seats alternate each hand.
            </p>
          </div>
        </div>
        <Coach hand={hand} outcome={outcome} />
      </div>
    </section>
  )
}
