import { FINAL, lcfrMarkAt } from '../deep'
import { perHundred } from '../research'
import { labelPad } from './chart'
import { Columns, Draw, Line, Marker, Plot, Readout, usePick } from './Plot'
import { EQUAL_DOMAIN, fmtHands, hoursAt, logScale } from './scales'

/**
 * Two clocks on one ruler. The ruler is hands per seat on a log axis, with a
 * notch at each of the final arm's five graded marks, from a million hands to
 * the race's endpoint at twenty million. Above it reads Deep CFR's clock, the
 * iteration and the hours of training that iteration had cost; below it the
 * table's clock, the lockstep iteration read from rung 3's grade at the same
 * hands. One lockstep iteration samples W hands per seat (`WORKERS` in
 * research.ts) and a Deep CFR iteration walks 10,000, so the table's
 * iteration is 1,000 t on this grid; deep.test.ts pins both. The line at the
 * foot is the table's own grade at each notch, the denominator of the next
 * figure's price.
 */

const ROW = { deep: 12, hours: 34, ruler: 66, hands: 88, table: 122 }
const GRADE = { t: 170, b: 290 }

export function EqualHandsChart() {
  const marks = FINAL.marks
  const pick = usePick(marks.length)
  const mark = marks[pick.at]
  const table = lcfrMarkAt(mark.hands)
  const grades = marks.map((m) => perHundred(lcfrMarkAt(m.hands).exploitability))
  return (
    <>
      <Plot
        measure="two clocks on one axis of hands per seat"
        more="log"
        label="Deep CFR's iteration and the table's lockstep iteration on one axis of hands per seat, with the table's grade at each mark"
        h={300}
        pick={pick}
      >
        {(w) => {
          const narrow = w < 560
          const rows = [
            { y: ROW.deep, text: narrow ? 'net iteration' : 'Deep CFR iteration' },
            { y: ROW.hours, text: 'hours trained' },
            { y: ROW.hands, text: 'hands per seat' },
            { y: ROW.table, text: narrow ? 'table iter.' : "the table's iteration" },
          ]
          const l = labelPad(rows.map((r) => r.text)) + 22
          const box = { l, t: 0, r: w - 36, b: GRADE.b }
          const x = logScale(EQUAL_DOMAIN.hands[0], EQUAL_DOMAIN.hands[1], box.l, box.r)
          const y = logScale(EQUAL_DOMAIN.per100[0], EQUAL_DOMAIN.per100[1], GRADE.b, GRADE.t)
          return (
            <>
              {rows.map((r) => (
                <text key={r.text} className="c-tick" x={0} y={r.y}>
                  {r.text}
                </text>
              ))}
              <text className="c-tick" x={0} y={GRADE.t - 16}>
                <tspan className="c-strong">{narrow ? "the table's grade" : "the table's grade, chips per 100 hands"}</tspan> · lower is better ↓ · log
              </text>
              <Marker x={x(mark.hands)} box={{ ...box, t: ROW.hands + 40 }} />
              <path className="c-axis" d={`M${box.l - 22} ${ROW.ruler}H${box.r + 22}`} />
              <path className="c-axis" d={`M${box.l - 22} ${GRADE.b}H${box.r + 22}`} />
              {marks.map((m, i) => {
                const cls = i === pick.at ? 'c-value' : 'c-tick'
                const iteration = lcfrMarkAt(m.hands).iteration
                const cell = (cy: number, text: string) => (
                  <text className={cls} x={x(m.hands)} y={cy} textAnchor="middle">
                    {text}
                  </text>
                )
                return (
                  <g key={m.t}>
                    {cell(ROW.deep, narrow && m.t >= 1000 ? fmtHands(m.t) : m.t.toLocaleString())}
                    {cell(ROW.hours, narrow ? hoursAt(m.wallClockS).replace(' ', '') : hoursAt(m.wallClockS))}
                    <path className={i === pick.at ? 'c-here' : 'c-axis'} d={`M${x(m.hands)} ${ROW.ruler - 6}v12`} />
                    {cell(ROW.hands, fmtHands(m.hands))}
                    {cell(ROW.table, narrow ? fmtHands(iteration) : iteration.toLocaleString())}
                  </g>
                )
              })}
              <Draw>
                <Line ink="subject" pts={marks.map((m, i) => [x(m.hands), y(grades[i])] as const)} at={pick.at} />
              </Draw>
              {marks.map((m, i) => (
                <text key={m.t} className={i === pick.at ? 'c-value c-halo' : 'c-tick c-halo'} x={x(m.hands) + 8} y={y(grades[i]) - 8}>
                  {grades[i].toFixed(1)}
                </text>
              ))}
              <Columns xs={marks.map((m) => x(m.hands))} box={{ ...box, l: box.l - 22, r: w }} pick={pick} />
            </>
          )
        }}
      </Plot>
      <Readout
        title={`At ${mark.hands.toLocaleString()} hands per seat`}
        rows={[
          { name: 'Deep CFR iteration', value: mark.t.toLocaleString() },
          { name: 'lockstep iteration', value: table.iteration.toLocaleString() },
          { name: 'LCFR, chips per 100', value: perHundred(table.exploitability).toFixed(1) },
          { name: 'trained for', value: hoursAt(mark.wallClockS) },
        ]}
      />
    </>
  )
}
