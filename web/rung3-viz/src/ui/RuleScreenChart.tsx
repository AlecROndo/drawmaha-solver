import { RULE_SCREEN, SIGN_FLIPS } from '../deep'
import { UNIFORM_RANDOM, perHundred } from '../research'
import type { Ink } from './chart'
import { Axes, Bars, Draw, Ends, Guide, Line, Plot, endsPad } from './Plot'
import { logScale } from './scales'

/**
 * The per-sample regret rules under a net, two charts. First: the exact
 * average of the 4 × 256 net under linear, DCFR and CFR+ weighting against
 * iteration. Second, the mechanism: the share of seat 0's bad cells (negative
 * under linear weights) that each rule turns positive, by mark, with what the
 * rule kept of the negative regret mass written beside it. Regret matching
 * plays every positive cell.
 */

const RULES: { rule: keyof typeof RULE_SCREEN; name: string; ink: Ink }[] = [
  { rule: 'cfrplus', name: 'CFR+', ink: 'control' },
  { rule: 'dcfr', name: 'DCFR', ink: 'control-solid' },
  { rule: 'linear', name: 'linear', ink: 'subject' },
]
const RANDOM = perHundred(UNIFORM_RANDOM.exploitability)
const pct = (v: number) => `${(v * 100).toFixed(1)}%`

export function RuleScreenChart() {
  const lines = RULES.map((r) => {
    const pts = RULE_SCREEN[r.rule].map((p) => ({ t: p.t, v: perHundred(p.exact) }))
    return { ...r, pts, last: pts.at(-1)!, end: { name: r.name, value: pts.at(-1)!.v.toFixed(1), ink: r.ink } }
  })
  const atEnd = lines.filter((l) => l.last.t === 100)
  const short = lines.filter((l) => l.last.t < 100)
  const flips = [10, 20, 50].flatMap((t) =>
    (['dcfr', 'cfrplus'] as const).map((rule, i) => ({ rule, first: i === 0, ...SIGN_FLIPS[rule].find((f) => f.t === t && f.seat === 0)! })),
  )
  const most = Math.max(...flips.map((f) => f.flipped))
  return (
    <div className="stack">
      <Plot measure="exploitability, chips per 100 hands" better="lower" more="both axes log" label="Per-sample regret rules under a net: exploitability by iteration" h={290}>
        {(w) => {
          const box = { l: 44, t: 8, r: w - endsPad([...atEnd.map((l) => l.end), { name: 'random', value: RANDOM.toFixed(0) }]), b: 260 }
          const x = logScale(10, 100, box.l, box.r)
          const y = logScale(10, 500, box.b, box.t)
          return (
            <>
              <Axes box={box} x={{ ticks: [10, 20, 50].map((t) => ({ x: x(t), text: `t = ${t}` })), end: 't = 100' }} y={[100, 10].map((v) => ({ y: y(v), text: String(v) }))} grid={[y(100)]} />
              <Guide from={[box.l, y(RANDOM)]} to={[box.r, y(RANDOM)]} />
              <Draw>
                {lines.map((l) => (
                  <Line key={l.rule} ink={l.ink} pts={l.pts.map((p) => [x(p.t), y(p.v)] as const)} />
                ))}
              </Draw>
              <Ends x={x(short[0].last.t)} ends={short.map((l) => ({ ...l.end, name: w < 560 ? l.name : `${l.name}, per sample`, y: y(l.last.v) }))} />
              <Ends x={box.r} ends={[{ name: 'random', value: RANDOM.toFixed(0), ink: 'control', y: y(RANDOM) }, ...atEnd.map((l) => ({ ...l.end, y: y(l.last.v) }))]} />
            </>
          )
        }}
      </Plot>
      <Bars
        measure="seat 0's bad cells turned positive, %"
        better="lower"
        label="The share of seat 0's bad cells each rule turns positive, by iteration"
        step={24}
        rows={flips.map((f) => ({
          group: f.first ? `t = ${f.t}` : undefined,
          name: f.rule === 'dcfr' ? 'DCFR' : 'CFR+',
          f: f.flipped / most,
          value: pct(f.flipped),
          note: `keeps ${pct(f.negativeKept)} of the negative mass`,
        }))}
      />
    </div>
  )
}
