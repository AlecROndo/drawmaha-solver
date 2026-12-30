import { OBJECTIVES, OBJECTIVE_NAME, RAW } from '../deep'
import { OBJ_INK, OBJ_WORD } from '../inks'
import { perHundred } from '../research'
import { Axes, Columns, Draw, Ends, Line, Marker, Plot, Readout, endsPad, usePick } from './Plot'
import { fmtHands, logScale } from './scales'

/**
 * The three averages of one arm, mark by mark: the exact own-reach average, Π
 * fit fresh on the policy memory, and the current iterate. The readout gives
 * each object's grade and both seats' best responses.
 */

const signed = (v: number) => `${v >= 0 ? '+' : '−'}${Math.abs(v).toFixed(3)}`

export function AveragesChart() {
  const marks = RAW.marks
  const pick = usePick(marks.length)
  const mark = marks[pick.at]
  const lines = OBJECTIVES.map((o) => {
    const pts = marks.map((m) => perHundred(m[o].exploitability))
    return { o, pts, end: { name: OBJ_WORD[o], value: pts.at(-1)!.toFixed(1), ink: OBJ_INK[o] } }
  })
  return (
    <>
      <Plot measure="exploitability, chips per 100 hands" better="lower" more="both axes log" label="Three graded objects of one Deep CFR arm against hands per seat" h={350} pick={pick}>
        {(w) => {
          const box = { l: 44, t: 8, r: w - endsPad(lines.map((l) => l.end)), b: 320 }
          const x = logScale(marks[0].hands, marks.at(-1)!.hands, box.l, box.r)
          const y = logScale(8, 80, box.b, box.t)
          return (
            <>
              <Axes box={box} x={{ ticks: [1e5, 1e6].map((h) => ({ x: x(h), text: fmtHands(h) })), end: '5M hands per seat' }} y={[50, 10].map((v) => ({ y: y(v), text: String(v) }))} grid={[y(50), y(10)]} />
              <Marker x={x(mark.hands)} box={box} />
              <Draw>
                {[...lines].reverse().map((l) => (
                  <Line key={l.o} ink={l.end.ink} pts={l.pts.map((v, i) => [x(marks[i].hands), y(v)] as const)} at={pick.at} />
                ))}
              </Draw>
              <Ends x={box.r} ends={lines.map((l) => ({ ...l.end, y: y(l.pts.at(-1)!) }))} floor={box.b} />
              <Columns xs={marks.map((m) => x(m.hands))} box={box} pick={pick} />
            </>
          )
        }}
      </Plot>
      <Readout
        title={`At ${mark.hands.toLocaleString()} hands, iteration ${mark.t}`}
        rows={lines.map((l) => ({
          name: OBJECTIVE_NAME[l.o],
          value: l.pts[pick.at].toFixed(1),
          note: `BR₀ ${signed(mark[l.o].br0)} · BR₁ ${signed(mark[l.o].br1)}`,
        }))}
      />
    </>
  )
}
