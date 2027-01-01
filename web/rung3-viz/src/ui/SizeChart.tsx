import { SIZE_SWEEP, lcfrAt } from '../deep'
import { perHundred } from '../research'
import { Bars } from './Plot'

/**
 * Width against depth at one million hands: five nets, one bar each, the
 * exact average in chips per hundred hands. The lowest bar, the finding, is
 * the subject. The percentages the finding rests on are computed from the
 * bars they sit beside.
 */

const cut = (from: number, to: number) => `−${Math.round((1 - to / from) * 100)}%`

export function SizeChart() {
  const at = (net: string) => SIZE_SWEEP.find((s) => s.net === net)!.exact
  const best = SIZE_SWEEP.reduce((a, b) => (b.exact < a.exact ? b : a))
  const most = Math.max(...SIZE_SWEEP.map((s) => s.exact))
  const notes: Record<string, string> = {
    '4 × 64': `${cut(at('3 × 64'), at('4 × 64'))} from a fourth layer`,
    '3 × 128': `${cut(at('3 × 64'), at('3 × 128'))} from doubling the width`,
    '4 × 128': `${cut(at('3 × 128'), at('4 × 128'))} from a fourth layer`,
    '4 × 256': `${cut(at('4 × 128'), at('4 × 256'))} from doubling again`,
  }
  return (
    <Bars
      measure="exploitability at 1M hands per seat, chips per 100 hands"
      better="lower"
      label="Exact average of five net sizes at one million hands per seat"
      step={40}
      rows={SIZE_SWEEP.map((s) => ({ name: s.net, f: s.exact / most, value: perHundred(s.exact).toFixed(1), note: notes[s.net], subject: s === best }))}
      foot={`LCFR at the same hands: ${perHundred(lcfrAt(1_000_000)).toFixed(1)}, off the scale`}
    />
  )
}
