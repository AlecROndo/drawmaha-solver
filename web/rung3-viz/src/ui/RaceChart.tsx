import { RULE_INK } from '../inks'
import { CHECKPOINTS, RULES, RULE_NAME, UNIFORM_RANDOM, WORKERS, perHundred, series } from '../research'
import { Axes, Columns, Draw, Ends, Guide, Line, Marker, Plot, Readout, endsPad, usePick } from './Plot'
import { fmtHands, logScale } from './scales'

/**
 * The race: exploitability against hands per seat, both axes log, one line a
 * regret rule. The two rules that keep negative regret (vanilla, LCFR) pull
 * away from the two that throw it away (CFR+, DCFR), which lie on top of each
 * other. Uniform random play is the dotted line at the top, and the dotted
 * slope is 1/√N through vanilla's first point.
 */

const HANDS = CHECKPOINTS.map((it) => it * WORKERS)
const RANDOM = perHundred(UNIFORM_RANDOM.exploitability)

export function RaceChart() {
  const pick = usePick(CHECKPOINTS.length)
  const lines = RULES.map((rule) => ({ rule, pts: series(rule).map((p) => perHundred(p.exploitability)) }))
  const first = perHundred(series('vanilla')[0].exploitability)
  const guide = (hands: number) => first * Math.sqrt(HANDS[0] / hands)
  const named = [
    { name: 'random', value: RANDOM.toFixed(0), ink: 'control' as const, v: RANDOM },
    ...lines.map(({ rule, pts }) => ({ name: RULE_NAME[rule], value: pts.at(-1)!.toFixed(1), ink: RULE_INK[rule], v: pts.at(-1)! })),
  ]
  return (
    <>
      <Plot measure="exploitability, chips per 100 hands" better="lower" more="both axes log" label="Exploitability of the four regret rules against hands per seat" h={370} pick={pick}>
        {(w) => {
          const box = { l: 44, t: 8, r: w - endsPad(named), b: 340 }
          const x = logScale(HANDS[0], HANDS.at(-1)!, box.l, box.r)
          const y = logScale(4, 500, box.b, box.t)
          return (
            <>
              <Axes box={box} x={{ ticks: [1e5, 1e6].map((h) => ({ x: x(h), text: fmtHands(h) })), end: '20M hands per seat' }} y={[100, 10].map((v) => ({ y: y(v), text: String(v) }))} grid={[y(100), y(10)]} />
              <Guide from={[box.l, y(RANDOM)]} to={[box.r, y(RANDOM)]} />
              <Guide from={[box.l, y(first)]} to={[box.r, y(guide(HANDS.at(-1)!))]} />
              <text className="c-tick" x={x(3e5) - 8} y={y(guide(3e5)) + 18} textAnchor="end">
                1/√N
              </text>
              <Marker x={x(HANDS[pick.at])} box={box} />
              <Draw>
                {lines.map(({ rule, pts }) => (
                  <Line key={rule} ink={RULE_INK[rule]} pts={pts.map((v, i) => [x(HANDS[i]), y(v)] as const)} at={pick.at} />
                ))}
              </Draw>
              <Ends x={box.r} ends={named.map((e) => ({ ...e, y: y(e.v) }))} floor={box.b} />
              <Columns xs={HANDS.map(x)} box={box} pick={pick} />
            </>
          )
        }}
      </Plot>
      <Readout
        title={`At ${HANDS[pick.at].toLocaleString()} hands per seat`}
        rows={[
          ...lines.map(({ rule, pts }) => ({ name: RULE_NAME[rule], value: pts[pick.at].toFixed(1) })),
          { name: 'P0 value (LCFR)', value: series('lcfr')[pick.at].value_p0.toFixed(4).replace('-', '−') },
        ]}
      />
    </>
  )
}
