import { useState } from 'react'
import { CARD_SYMBOL, DEALS, actionLabel, actor, infosetKey, isTerminal, returns, type Act, type Card } from '../kuhn'
import { SOLVE } from './useSolve'
import { num } from './format'

const FINAL = SOLVE.iterations.length - 1

export interface Hand {
  cards: [Card, Card]
  you: 0 | 1
  history: string
  /** chips to you, once the hand is over */
  result: number | null
}

/** A fresh deal with you in this seat, before anyone has acted. */
export function dealHand(you: 0 | 1): Hand {
  return { cards: DEALS[Math.floor(Math.random() * DEALS.length)], you, history: '', result: null }
}

/** Let the bot act while it is its turn, by the solved average strategy, and settle a finished hand. */
function advance(hand: Hand): Hand {
  let { history } = hand
  while (!isTerminal(history) && actor(history) !== hand.you) {
    const bet = SOLVE.bet[infosetKey(hand.cards[1 - hand.you], history)][FINAL]
    history += Math.random() < bet ? 'b' : 'p'
  }
  return { ...hand, history, result: isTerminal(history) ? returns(history, hand.cards)[hand.you] : null }
}

/** Your action, then whatever the bot does about it. */
export const play = (hand: Hand, act: Act): Hand => advance({ ...hand, history: hand.history + act })

/** One of Kuhn's cards, which have ranks and no suits; no rank is a card lying face down. */
function LetterCard({ rank, name }: { rank?: string; name: string }) {
  return (
    <span
      className={rank ? 'cardface letter' : 'cardface back'}
      role="img"
      aria-label={rank ? `${name}: ${rank}` : `${name}, face down`}
    >
      {rank && <b>{rank}</b>}
    </span>
  )
}

/** Every action so far, with who took it. */
const actions = (hand: Hand) =>
  [...hand.history].map((act, i) => ({
    who: actor(hand.history.slice(0, i)) === hand.you ? 'You' : 'Bot',
    label: actionLabel(act as Act, hand.history.slice(0, i)),
  }))

/** One hand: the two seats, the card left in the deck, the actions open to you, and the hand told row by row. */
export function HandTable({
  hand,
  number,
  onAct,
  onNext,
  children,
}: {
  hand: Hand
  number: number
  onAct: (act: Act) => void
  onNext: () => void
  /** what goes under the actions: the sitting so far */
  children?: React.ReactNode
}) {
  const { cards, you, history, result } = hand
  const over = result !== null
  const told = actions(hand)
  const lastBy = (who: string) => told.findLast((a) => a.who === who)?.label
  const botCard = CARD_SYMBOL[cards[1 - you]]
  const youCard = CARD_SYMBOL[cards[you]]
  const outcome = over ? (result > 0 ? `You win ${result}` : `The bot wins ${-result}`) : null
  const pot = 2 + [...history].filter((a) => a === 'b').length

  return (
    <div className="table">
      <div>
        <h3 className="turn">
          {outcome ?? 'You to act'}
          <span>
            · hand {number}, you are P{you}
          </span>
        </h3>
        <div className="place">
          <span className="label">
            The bot<b>P{1 - you}</b>
          </span>
          <LetterCard key={`${number}-${over}`} rank={over ? botCard : undefined} name="The bot's card" />
          <span className="did">{lastBy('Bot')}</span>
        </div>
        <div className="place">
          <span className="label">
            Left over<b>unseen</b>
          </span>
          <LetterCard key={number} name="The third card" />
          <span className="pot">
            <span className="label">Pot</span> <b>{pot}</b>
          </span>
        </div>
        <div className="place">
          <span className="label">
            You<b>P{you}</b>
          </span>
          <LetterCard key={number} rank={youCard} name="Your card" />
          <span className="did">{lastBy('You')}</span>
        </div>
        {/* the buttons keep their places, so the keyboard keeps its focus from one hand to the next */}
        <div className="moves">
          {over ? (
            <button key={0} type="button" className="move plain" onClick={onNext}>
              Next hand
            </button>
          ) : (
            (['p', 'b'] as const).map((act, i) => {
              const label = actionLabel(act, history)
              return (
                <button key={i} type="button" className={`move ${label}`} onClick={() => onAct(act)}>
                  {label} {act === 'b' && <b>1</b>}
                </button>
              )
            })
          )}
        </div>
        {children}
      </div>

      <div className="told hand-told" aria-live="polite">
        <span className="label">The hand so far</span>
        <ol>
          {told.map((a, i) => (
            <li key={i}>
              <span className="label">{a.who}</span>
              <h3>{a.label}</h3>
            </li>
          ))}
          {over ? (
            <li>
              <span className="label">Result</span>
              <div>
                <h3>{outcome}</h3>
                <p className="mono">
                  you held {youCard}, the bot {botCard}
                </p>
              </div>
            </li>
          ) : (
            <li className="wait">
              <span className="label">You</span>
              <h3>Your move</h3>
            </li>
          )}
        </ol>
      </div>
    </div>
  )
}

/**
 * Hands against the solved average strategy, which is an equilibrium and does
 * not adapt. Seats alternate, since the first player's value is −1/18 and one
 * fixed seat would mix your mistakes with the seat's own edge.
 */
export function PlayPanel() {
  const [hand, setHand] = useState<Hand>(() => dealHand(0))
  const [chips, setChips] = useState(0)
  const [hands, setHands] = useState(0)
  const over = hand.result !== null

  const act = (a: Act) => {
    const played = play(hand, a)
    setHand(played)
    if (played.result === null) return
    setChips(chips + played.result)
    setHands(hands + 1)
  }

  return (
    <section className="sec" id="play">
      <p className="eyebrow">Play against it</p>
      <h2>You against the equilibrium.</h2>
      <p className="cap after">
        The bot plays the solved average strategy, exploitable for {SOLVE.exploitabilityAverage[FINAL].toFixed(5)} chips
        a hand, and never adapts to you.
      </p>
      <HandTable
        hand={hand}
        number={over ? hands : hands + 1}
        onAct={act}
        onNext={() => setHand(advance(dealHand((1 - hand.you) as 0 | 1)))}
      >
        <div className="sitting">
          <dl className="tally">
            <div>
              <dt>Hands</dt>
              <dd>{hands}</dd>
            </div>
            <div>
              <dt>Your chips</dt>
              <dd>{chips > 0 ? `+${chips}` : num(chips, 0)}</dd>
            </div>
            <div>
              <dt>Per hand</dt>
              <dd>{hands ? num(chips / hands, 3) : '—'}</dd>
            </div>
          </dl>
          <p className="mono">
            Seats alternate because Kuhn is asymmetric: the first player's game value is −1/18, and a fixed seat would mix
            your mistakes with the seat's own edge.
          </p>
        </div>
      </HandTable>
    </section>
  )
}
