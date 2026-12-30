import { Big } from '../../../rung0-viz/src/bench/parts'
import { CARDS, CARD_NAME, CARD_SYMBOL, DECISIONS, infosetKey } from '../kuhn'
import { num } from './format'
import { SOLVE } from './useSolve'

const SPOT_NAME: Record<(typeof DECISIONS)[number], string> = {
  '': 'Opening',
  p: 'Checked to',
  b: 'Facing a bet',
  pb: 'Check, then a bet',
}

/** The largest |CFR − closed form| over the twelve spots at one checkpoint. */
const largestGap = (index: number): number =>
  Math.max(...Object.keys(SOLVE.closedForm).map((key) => Math.abs(SOLVE.bet[key][index] - SOLVE.closedForm[key])))

const FINAL_GAP = largestGap(SOLVE.iterations.length - 1)

/**
 * The tree's twelve bars to the third decimal, each over Kuhn's closed form.
 * That form is a family in α, read at the α this run found, so the jack's
 * opening cell agrees by construction and the other eleven are the test.
 */
export function AnswerSheet({ index }: { index: number }) {
  return (
    <section className="sec" aria-labelledby="sheet">
      <p className="eyebrow">The ticks are the known answer</p>
      <h2 id="sheet">All twelve spots end within {FINAL_GAP.toFixed(3)} of the closed form.</h2>
      <div className="beside">
        <table className="hair sheet">
          <thead>
            <tr>
              <th>Card</th>
              {DECISIONS.map((h) => (
                <th key={h} className="r">
                  {SPOT_NAME[h]}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {CARDS.map((card) => (
              <tr key={card}>
                <td className="k">
                  {CARD_SYMBOL[card]} <small>{CARD_NAME[card]}</small>
                </td>
                {DECISIONS.map((h) => {
                  const key = infosetKey(card, h)
                  return (
                    <td key={h} className="r n">
                      {SOLVE.bet[key][index].toFixed(3)}
                      <small>{SOLVE.closedForm[key].toFixed(3)}</small>
                    </td>
                  )
                })}
              </tr>
            ))}
          </tbody>
        </table>
        <div className="words">
          <dl className="bigs small">
            <Big name="Largest gap now ↓">{largestGap(index).toFixed(4)}</Big>
            <Big name="Game value at 100k" note={`against −1/18 = ${num(SOLVE.gameValueExact, 5)}`}>
              {num(SOLVE.gameValue, 5)}
            </Big>
          </dl>
          <p className="mono">
            P(bet), or P(call) facing a bet, at iteration {SOLVE.iterations[index].toLocaleString('en-US')}: CFR's
            average over the closed form, in grey. The closed form is a family in α, the jack's opening bluff rate; it
            is read at the α = {SOLVE.alpha.toFixed(3)} this run found, so the jack's opening cell agrees by
            construction and the other eleven are the test.
          </p>
        </div>
      </div>
    </section>
  )
}
