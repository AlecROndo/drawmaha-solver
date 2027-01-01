import { ARMS, FINAL, OBJECTIVES, OBJECTIVE_NAME, lcfrAt } from '../deep'
import { OBJ_INK, OBJ_WORD } from '../inks'
import { UNIFORM_RANDOM, perHundred, series } from '../research'
import { type End, Axes, Columns, Draw, Ends, Guide, Line, Marker, Plot, Readout, endsPad, usePick } from './Plot'
import { fmtHands, logScale } from './scales'

/**
 * The race at equal hands: rung 3's LCFR line with the final Deep CFR arm's
 * three graded objects on the same axes, out to the race's endpoint at twenty
 * million hands, and under them the price, the net's exact average divided by
 * the table's at the same hands, with a dotted line at 1 where the two are
 * even; the strip runs past 1 because the last mark is above it. The spec's
 * default net, 3 × 64, is the faint line.
 */

const RANDOM = perHundred(UNIFORM_RANDOM.exploitability)
const SMALL = ARMS['mac-3x64']
const STRIP = { t: 344, b: 420 }

export function DeepRaceChart() {
  const marks = FINAL.marks
  const pick = usePick(marks.length)
  const mark = marks[pick.at]
  const lcfr = series('lcfr').map((p) => ({ hands: p.hands, v: perHundred(p.exploitability) }))
  const small = SMALL.marks.map((m) => ({ hands: m.hands, v: perHundred(m.exact.exploitability) }))
  const price = marks.map((m) => m.exact.exploitability / lcfrAt(m.hands))
  const named: (Omit<End, 'y'> & { v: number })[] = [
    { name: 'random', value: RANDOM.toFixed(0), ink: 'control', v: RANDOM },
    { name: 'LCFR', value: lcfr.at(-1)!.v.toFixed(1), ink: 'subject', v: lcfr.at(-1)!.v },
    ...OBJECTIVES.map((o) => {
      const v = perHundred(marks.at(-1)![o].exploitability)
      return { name: OBJ_WORD[o], value: v.toFixed(1), ink: OBJ_INK[o], v }
    }),
  ]
  const priceEnd = { name: 'price', value: price.at(-1)!.toFixed(2), ink: OBJ_INK.exact }
  return (
    <>
      <Plot
        measure="exploitability, chips per 100 hands"
        better="lower"
        more="both axes log"
        label="Exploitability of LCFR and Deep CFR against hands per seat, and their ratio"
        h={450}
        pick={pick}
      >
        {(w) => {
          const box = { l: 44, t: 8, r: w - endsPad([...named, priceEnd]), b: 300 }
          const x = logScale(1e5, 2e7, box.l, box.r)
          const y = logScale(4, 500, box.b, box.t)
          const yp = logScale(0.07, 1.6, STRIP.b, STRIP.t)
          const px = (pts: readonly { hands: number; v: number }[]) => pts.map((p) => [x(p.hands), y(p.v)] as const)
          // the table's marks start two decades before the net's: the one being read is found by its hands
          const lcfrAtPick = lcfr.findIndex((p) => p.hands === mark.hands)
          return (
            <>
              <path className="c-grid" d={`M${box.l} ${y(100)}H${box.r}M${box.l} ${y(10)}H${box.r}`} />
              <path className="c-axis" d={`M${box.l} ${box.t}V${box.b}H${box.r}`} />
              {[100, 10].map((v) => (
                <text key={v} className="c-tick" x={box.l - 10} y={y(v) + 4} textAnchor="end">
                  {v}
                </text>
              ))}
              <Guide from={[box.l, y(RANDOM)]} to={[box.r, y(RANDOM)]} />

              <Axes box={{ ...box, ...STRIP }} x={{ ticks: [1e5, 1e6].map((h) => ({ x: x(h), text: fmtHands(h) })), end: '20M hands per seat' }} y={[1, 0.1].map((v) => ({ y: yp(v), text: String(v) }))} />
              <Guide from={[box.l, yp(1)]} to={[box.r, yp(1)]} />

              <Marker x={x(mark.hands)} box={{ ...box, b: STRIP.b }} />
              <text className="c-tick c-halo" x={0} y={STRIP.t - 16}>
                <tspan className="c-strong">price, net ÷ table</tspan>
                {w < 560 ? ' · lower is better ↓' : ' at equal hands · lower is better ↓ · dotted: even'}
              </text>
              <Draw>
                <Line ink="faint" pts={px(small)} />
                <Line ink="subject" pts={px(lcfr)} at={lcfrAtPick} />
                {[...OBJECTIVES].reverse().map((o) => (
                  <Line key={o} ink={OBJ_INK[o]} pts={px(marks.map((m) => ({ hands: m.hands, v: perHundred(m[o].exploitability) })))} at={pick.at} />
                ))}
              </Draw>
              <Draw>
                <Line ink={OBJ_INK.exact} pts={price.map((v, i) => [x(marks[i].hands), yp(v)] as const)} at={pick.at} />
              </Draw>
              {/* on a phone the table's line passes close by, so the name goes under its own line */}
              <Ends x={w < 560 ? box.l : x(small.at(-1)!.hands)} ends={[{ name: SMALL.net, value: small.at(-1)!.v.toFixed(1), ink: 'control', y: y(small.at(-1)!.v) + (w < 560 ? 20 : 0) }]} />
              <Ends x={box.r} ends={named.map((e) => ({ ...e, y: y(e.v) }))} floor={box.b} />
              <Ends x={box.r} ends={[{ ...priceEnd, y: yp(price.at(-1)!) }]} />
              <Columns xs={marks.map((m) => x(m.hands))} box={{ ...box, b: STRIP.b }} pick={pick} />
            </>
          )
        }}
      </Plot>
      <Readout
        title={`At ${mark.hands.toLocaleString()} hands per seat`}
        rows={[
          { name: 'LCFR, the table', value: perHundred(lcfrAt(mark.hands)).toFixed(1) },
          ...OBJECTIVES.map((o) => ({ name: OBJECTIVE_NAME[o], value: perHundred(mark[o].exploitability).toFixed(1) })),
          { name: 'price, exact', value: price[pick.at].toFixed(2) },
        ]}
      />
    </>
  )
}
