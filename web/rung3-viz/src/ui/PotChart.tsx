import { POT_SERIES } from '../deep'
import { perHundred } from '../research'
import type { Ink } from './chart'
import { Axes, Columns, Draw, Ends, Line, Marker, Plot, Readout, endsPad, usePick } from './Plot'
import { POT_DOMAIN, fmtHands, logScale } from './scales'

/**
 * The regret targets divided by pot^k before the refit, as curves: each arm's
 * exact average against hands per seat, the same 4 × 256 net and 16,000-step
 * refit throughout. The raw arm at 5e-4 is drawn out to its
 * five-million-hand floor, and the ÷ pot arm, the one run on, out to the
 * race's endpoint at twenty million, so the √pot arm, stopped at two million,
 * can be read against both. Every line is named where it ends; the arm that
 * is the accent here is the accent in Figure 9.
 */

const kWord = (k: number) => (k === 0 ? 'raw chips' : k === 0.5 ? '÷ √pot' : k === 1 ? '÷ pot' : `÷ pot^${k}`)
const lrWord = (lr: number) => (lr === 0.001 ? '1e-3' : lr === 0.0005 ? '5e-4' : String(lr))
const ink = (k: number, lr: number): Ink => (k === 1 ? 'second' : k > 0 ? 'third' : lr === 0.0005 ? 'subject' : 'control')
/** the end label: the two raw arms are told apart by their rate, the two pot arms by k */
const endWord = (k: number, lr: number) => (k > 0 ? kWord(k) : `raw, ${lrWord(lr)}`)

/** every mark any arm was graded at, in order: the hover columns */
const MARKS = [...new Set(POT_SERIES.flatMap((s) => s.points.map((p) => p.hands)))].sort((a, b) => a - b)

export function PotChart() {
  const pick = usePick(MARKS.length, MARKS.indexOf(2_000_000))
  const lines = POT_SERIES.map((s) => {
    const pts = s.points.map((p) => ({ hands: p.hands, v: perHundred(p.exact) }))
    return { id: s.arm.id, k: s.potPower, lr: s.lr, pts, end: { name: endWord(s.potPower, s.lr), value: pts.at(-1)!.v.toFixed(1), ink: ink(s.potPower, s.lr) }, last: pts.at(-1)! }
  })
  const lastMark = MARKS.at(-1)!
  return (
    <>
      <Plot measure="exploitability of the exact average, chips per 100 hands" better="lower" more="both axes log" label="Exact average of the regret targets over pot^k against hands per seat" h={380} pick={pick}>
        {(w) => {
          const box = { l: 44, t: 8, r: w - endsPad(lines.filter((s) => s.last.hands === lastMark).map((s) => s.end)), b: 350 }
          const x = logScale(...POT_DOMAIN.hands, box.l, box.r)
          const y = logScale(...POT_DOMAIN.per100, box.b, box.t)
          return (
            <>
              <Axes box={box} x={{ ticks: [1e5, 1e6].map((h) => ({ x: x(h), text: fmtHands(h) })), end: '20M hands per seat' }} y={[50, 10].map((v) => ({ y: y(v), text: String(v) }))} grid={[y(50), y(10)]} />
              <Marker x={x(MARKS[pick.at])} box={box} />
              <Draw>
                {lines.map((s) => (
                  <Line key={s.id} ink={s.end.ink} pts={s.pts.map((p) => [x(p.hands), y(p.v)] as const)} at={s.pts.findIndex((p) => p.hands === MARKS[pick.at])} />
                ))}
              </Draw>
              {lines.map((s) => (
                // of the two arms that stop at two million, raw is named between its neighbours' lines and ÷ √pot to the left, under them
                <Ends key={s.id} left={s.k === 0.5} x={x(s.last.hands)} ends={[{ ...s.end, y: y(s.last.v) + (s.k === 0.5 ? 16 : s.end.ink === 'control' ? 9 : 0) }]} />
              ))}
              <Columns xs={MARKS.map(x)} box={box} pick={pick} />
            </>
          )
        }}
      </Plot>
      <Readout
        title={`At ${MARKS[pick.at].toLocaleString()} hands per seat`}
        rows={lines.map((s) => {
          const p = s.pts.find((q) => q.hands === MARKS[pick.at])
          return { name: `${kWord(s.k)}, lr ${lrWord(s.lr)}`, value: p ? p.v.toFixed(1) : 'not graded' }
        })}
      />
    </>
  )
}
