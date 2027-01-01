import { Big } from '../bench/parts'
import type { Engine } from '../sim/engine'
import { ACTIONS, PAYOFF, exploitability } from '../sim/game'
import { averageStrategy } from '../sim/ledger'
import { actionName, fmt, fmtIter, fmtSigned } from './format'

/** What the page calls the learner: the bot when the other player is you. */
const whoOf = (engine: Engine) => (engine.config.mode === 'vs-you' ? 'bot' : 'learner')

const resultOf = (chips: number) => (chips > 0 ? 'won' : chips < 0 ? 'lost' : 'tied')

/**
 * The page's three numbers. Self-play is graded by exploitability; the scored
 * modes ask a second thing, how much the learner is winning.
 */
export function Numbers({ engine }: { engine: Engine }) {
  const n = engine.iteration
  const now = n > 0 ? fmt(exploitability(averageStrategy(engine.ledgers[0])), 4) : '—'
  if (engine.config.mode === 'self-play') {
    return (
      <dl className="bigs">
        <Big name="Round">{fmtIter(n)}</Big>
        <Big name="Exploitability ↓" note="this run's average, chips/round">
          {now}
        </Big>
        <Big name="Graded run ↓" note="in Python, 100,000 rounds">
          0.0009
        </Big>
      </dl>
    )
  }
  const last = engine.lastRound
  return (
    <>
      <dl className="bigs">
        <Big name="Round">{fmtIter(n)}</Big>
        <Big name={`The ${whoOf(engine)}'s chips`}>{fmtSigned(engine.chips, 0)}</Big>
        <Big name="Per round">{n > 0 ? fmtSigned(engine.chips / n, 3) : '—'}</Big>
      </dl>
      {engine.config.mode === 'vs-you' && (
        <p className="said" aria-live="polite">
          {last
            ? `You threw ${actionName(last.oppAction)}, the bot threw ${actionName(last.playerAction)}: ${
                last.payoff > 0 ? 'the bot wins 1.' : last.payoff < 0 ? 'you win 1.' : 'a tie.'
              }`
            : 'Throw rock, paper or scissors above to start the record.'}
        </p>
      )}
    </>
  )
}

/** The scored modes' record: the finding, what the learner is measured against, and the last ten rounds. */
export function LastTen({ engine }: { engine: Engine }) {
  const vsYou = engine.config.mode === 'vs-you'
  const who = whoOf(engine)
  const rows = [...engine.recent].reverse()

  // The ceiling the learner is chasing: the best pure reply to the fixed
  // opponent's mix, worked out from the payoff table (+0.25, paper, at 50% rock).
  const dist = engine.config.fixedDist ?? [1 / 3, 1 / 3, 1 / 3]
  const replyEv = ACTIONS.map((_, a) => dist.reduce((s, q, b) => s + q * PAYOFF[a][b], 0))
  const best = replyEv.indexOf(Math.max(...replyEv))
  // only the even mix gives every reply the same, which is nothing
  const even = replyEv[best] < 0.0005

  return (
    <section className="sec">
      <p className="eyebrow">The last ten rounds</p>
      <h2>
        {vsYou
          ? 'The bot counters whatever you throw too often.'
          : 'Regret alone finds the counter to a fixed opponent.'}
      </h2>
      <div className="beside">
        {rows.length === 0 ? (
          <p className="body">
            {vsYou ? 'Throw rock, paper or scissors to start the record.' : 'Step or run to start the record.'}
          </p>
        ) : (
          <table className="hair recent" aria-label="The last ten rounds">
            <thead>
              <tr>
                <th>Round</th>
                <th>The {who}</th>
                <th>{vsYou ? 'You' : 'Opponent'}</th>
                <th>Result</th>
                <th className="r">Chips</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.t} className={r.payoff > 0 ? undefined : 'dim'}>
                  <td className="n">{fmtIter(r.t)}</td>
                  <td>{actionName(r.playerAction)}</td>
                  <td>{actionName(r.oppAction)}</td>
                  <td>{resultOf(r.payoff)}</td>
                  <td className="r n">{fmtSigned(r.payoff, 0)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        <div className="words">
          <p className="body">
            {vsYou ? (
              "The bot's chips against you, and your last ten rounds."
            ) : even ? (
              'The opponent is throwing the even mix, the Nash: every reply to it earns 0 a round.'
            ) : (
              <>
                The learner's chips against the fixed mix. The best reply to it, pure {ACTIONS[best]}, earns{' '}
                <b>{fmtSigned(replyEv[best], 3)}</b> a round.
              </>
            )}
          </p>
        </div>
      </div>
    </section>
  )
}
