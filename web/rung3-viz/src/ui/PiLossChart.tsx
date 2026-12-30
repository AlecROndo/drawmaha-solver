import { PI_REFERENCE, PI_SWEEP, RAW, markOf, piArm, type Loss } from '../deep'
import { perHundred } from '../research'
import type { Ink } from './chart'
import { type End, Axes, Draw, Ends, Line, Plot, Readout, endsPad } from './Plot'
import { fmtHands, linScale, logScale } from './scales'

/**
 * The policy-net loss sweep, two charts. First: Π refit on the mark-500
 * memory under each loss against the refit's step count. Second: the same
 * cross-entropy refit on the memory of marks 100, 200 and 500 beside the
 * exact average and the run's own Π, which is what pins the stall on the fit.
 * The exact average is the accent and the run's Π the draw blue, as in
 * Figure 14.
 */

const LOSSES: { loss: Loss; name: string; ink: Ink }[] = [
  { loss: 'ce', name: 'cross-entropy', ink: 'subject' },
  { loss: 'mse', name: 'squared error', ink: 'control' },
  { loss: 'is', name: 'Itakura–Saito', ink: 'third' },
]
const STEPS = [16_000, 64_000, 128_000, 256_000]
const EXACT = perHundred(PI_REFERENCE.exact)
const grade = (id: string) => perHundred(piArm(id).exploitability)

/** The refits at mark 500 on the run's own 4 × 256 net, by loss, in step order. */
const BY_STEPS = LOSSES.map((l) => ({
  ...l,
  pts: PI_SWEEP.filter((a) => a.t === 500 && a.width === 256 && a.depth === 4 && a.loss === l.loss && !(a.loss === 'mse' && a.head === 'softmax'))
    .sort((a, b) => a.steps - b.steps)
    .map((a) => ({ steps: a.steps, v: perHundred(a.exploitability) })),
}))

const MARKS = [100, 200, 500]
const handsAt = (t: number) => markOf(RAW, t).hands
const atMark = (id: string, t: number) => grade(t === 500 ? id : `${id}@t${t}`)
const BY_MARK: { name: string; ink: Ink; pts: { t: number; v: number }[] }[] = [
  { name: "the run's Π", ink: 'third', pts: MARKS.map((t) => ({ t, v: perHundred(markOf(RAW, t).pi.exploitability) })) },
  { name: 'squared-error refit', ink: 'control', pts: [200, 500].map((t) => ({ t, v: atMark('mse-linear-64k-cos', t) })) },
  { name: 'cross-entropy refit', ink: 'subject', pts: MARKS.map((t) => ({ t, v: atMark('ce-softmax-64k-cos', t) })) },
  { name: 'exact average', ink: 'second', pts: MARKS.map((t) => ({ t, v: perHundred(markOf(RAW, t).exact.exploitability) })) },
]

export function PiLossChart() {
  const exactEnd = { name: 'exact average', value: EXACT.toFixed(1), ink: 'second' as const }
  const ends: (Omit<End, 'y'> & { v: number })[] = BY_MARK.map((s) => ({ name: s.name, ink: s.ink, value: s.pts.at(-1)!.v.toFixed(1), v: s.pts.at(-1)!.v }))
  return (
    <div className="stack">
      <Plot measure="Π refit on the 5M-hand memory, chips per 100 hands" better="lower" more="by Adam steps, log" label="Policy-net refits by loss and step count" h={270}>
        {(w) => {
          const narrow = w < 560
          const word = (s: (typeof BY_STEPS)[number]) => ({ name: narrow && s.loss === 'ce' ? 'cross-ent.' : s.name, value: s.pts.at(-1)!.v.toFixed(2), ink: s.ink })
          const exact = { ...exactEnd, name: narrow ? 'exact' : exactEnd.name }
          const box = { l: 44, t: 8, r: w - endsPad([word(BY_STEPS[0]), exact]), b: 240 }
          const x = logScale(STEPS[0], STEPS.at(-1)!, box.l, box.r)
          const y = linScale(10, 14.2, box.b, box.t)
          return (
            <>
              <Axes box={box} x={{ ticks: STEPS.slice(0, 3).map((s) => ({ x: x(s), text: `${s / 1000}k` })), end: narrow ? '256k' : '256k steps' }} y={[13, 11].map((v) => ({ y: y(v), text: String(v) }))} grid={[y(13), y(11)]} />
              <Draw>
                <g className="r-second">
                  <path className="c-line" d={`M${box.l} ${y(EXACT)}H${box.r}`} />
                </g>
                {[...BY_STEPS].reverse().map((s) => (
                  <Line key={s.loss} ink={s.ink} pts={s.pts.map((p) => [x(p.steps), y(p.v)] as const)} />
                ))}
              </Draw>
              {BY_STEPS.filter((s) => s.loss !== 'is').flatMap((s) =>
                s.pts.slice(0, -1).map((p, i) => (
                  // cross-entropy is written under its line, clear of the exact average; squared error over its own
                  <text key={`${s.loss}${p.steps}`} className="c-tick c-halo" x={x(p.steps) + (i ? 0 : 8)} y={s.loss === 'ce' ? (i ? y(EXACT) + 18 : y(p.v) + (narrow ? 42 : 26)) : y(p.v) - 9} textAnchor={i && !(narrow && s.loss === 'mse') ? 'middle' : 'start'}>
                    {p.v.toFixed(2)}
                  </text>
                )),
              )}
              <Ends x={box.r} ends={[{ ...word(BY_STEPS[0]), y: y(BY_STEPS[0].pts.at(-1)!.v) - 8 }, { ...exact, y: y(EXACT) }]} />
              {BY_STEPS.slice(1).map((s) => (
                <Ends key={s.loss} x={x(s.pts.at(-1)!.steps)} ends={[{ ...word(s), y: y(s.pts.at(-1)!.v) - 12 }]} />
              ))}
            </>
          )
        }}
      </Plot>
      <Plot measure="Π refit on each mark's own memory, chips per 100 hands" better="lower" more="hands log" label="Policy-net refits across marks, beside the exact average and the run's own policy net" h={270}>
        {(w) => {
          const box = { l: 44, t: 8, r: w - endsPad(ends), b: 240 }
          const x = logScale(handsAt(100), handsAt(500), box.l, box.r)
          const y = linScale(10, 17, box.b, box.t)
          return (
            <>
              <Axes box={box} x={{ ticks: [100, 200].map((t) => ({ x: x(handsAt(t)), text: fmtHands(handsAt(t)) })), end: w < 560 ? '5M' : '5M hands per seat' }} y={[15, 11].map((v) => ({ y: y(v), text: String(v) }))} grid={[y(15), y(11)]} />
              <Draw>
                {BY_MARK.map((s) => (
                  <Line key={s.name} ink={s.ink} pts={s.pts.map((p) => [x(handsAt(p.t)), y(p.v)] as const)} />
                ))}
              </Draw>
              <Ends x={box.r} ends={ends.map((e) => ({ ...e, y: y(e.v) }))} floor={box.b} />
            </>
          )
        }}
      </Plot>
      <Readout
        live={false}
        title="At 64k steps, 5M hands"
        rows={[
          { name: 'cross-entropy', value: grade('ce-softmax-64k-cos').toFixed(2), note: 'softmax head' },
          { name: 'Itakura–Saito', value: grade('is-softmax-64k-cos').toFixed(2), note: 'softmax head' },
          { name: 'squared error', value: grade('mse-linear-64k-cos').toFixed(2), note: 'linear head' },
          { name: "the run's Π", value: perHundred(PI_REFERENCE.runPi).toFixed(2), note: 'squared error, 16k steps' },
          { name: 'exact average', value: EXACT.toFixed(2) },
        ]}
      />
    </div>
  )
}
