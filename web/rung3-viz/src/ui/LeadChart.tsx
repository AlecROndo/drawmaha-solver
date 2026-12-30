import { FINAL } from '../deep'
import { OBJ_INK, RULE_INK } from '../inks'
import { RULES, perHundred, series } from '../research'
import { type End, Axes, Draw, Ends, Line, Plot, endsPad } from './Plot'
import { logScale } from './scales'

/**
 * The whole write-up in one frame, beside its title: the table under LCFR
 * falling to the end, the rules that discard negative regret stopping four
 * times higher, vanilla faint between them, and Deep CFR starting a tenth as
 * exploitable and going flat. A still chart: the readouts are in Figures 2
 * and 9.
 */

const LCFR = series('lcfr')
const last = (pts: readonly { v: number }[]) => pts.at(-1)!.v

export function LeadChart() {
  const rules = RULES.map((rule) => ({ rule, pts: series(rule).map((p) => ({ hands: p.hands, v: perHundred(p.exploitability) })) }))
  const net = FINAL.marks.map((m) => ({ hands: m.hands, v: perHundred(m.exact.exploitability) }))
  const at = (rule: string) => last(rules.find((r) => r.rule === rule)!.pts)
  return (
    <Plot
      measure="exploitability, chips per 100 hands"
      better="lower"
      more="both axes log"
      label="Exploitability against hands per seat: the table under four regret rules, and Deep CFR's exact average"
      h={400}
    >
      {(w) => {
        const named: Omit<End, 'y'>[] = [
          { name: 'CFR+ · DCFR', value: at('cfrplus').toFixed(0), ink: 'control' },
          { name: 'vanilla', value: at('vanilla').toFixed(1), ink: 'control' },
          { name: 'Deep CFR', value: last(net).toFixed(1), ink: OBJ_INK.exact },
          { name: 'Table, LCFR', value: at('lcfr').toFixed(1), ink: RULE_INK.lcfr },
        ]
        const box = { l: 40, t: 8, r: w - endsPad(named), b: 370 }
        const x = logScale(LCFR[0].hands, LCFR.at(-1)!.hands, box.l, box.r)
        const y = logScale(4, 500, box.b, box.t)
        const px = (pts: readonly { hands: number; v: number }[]) => pts.map((p) => [x(p.hands), y(p.v)] as const)
        const ys = [at('cfrplus'), at('vanilla'), last(net), at('lcfr')].map(y)
        return (
          <>
            <Axes box={box} x={{ ticks: [{ x: x(1e5), text: '100k' }, { x: x(1e6), text: '1M' }], end: '20M hands per seat' }} y={[100, 10].map((v) => ({ y: y(v), text: String(v) }))} grid={[y(100), y(10)]} />
            <Draw>
              {rules
                .filter((r) => r.rule !== 'lcfr')
                .map((r) => (
                  <Line key={r.rule} ink={r.rule === 'vanilla' ? 'faint' : RULE_INK[r.rule]} pts={px(r.pts)} rings={false} />
                ))}
              <Line ink={RULE_INK.lcfr} pts={px(rules.find((r) => r.rule === 'lcfr')!.pts)} rings={false} />
              <Line ink={OBJ_INK.exact} pts={px(net)} />
            </Draw>
            <Ends x={box.r} ends={named.map((e, i) => ({ ...e, y: ys[i] }))} floor={box.b} />
          </>
        )
      }}
    </Plot>
  )
}
