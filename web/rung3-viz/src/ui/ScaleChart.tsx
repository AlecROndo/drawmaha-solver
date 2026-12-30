import { DEALS, DECISION_NODES, FINAL_ITERATION, SIZES, WORKERS } from '../research'
import { Bars } from './Plot'

/**
 * How big the game is, on one log axis: the information sets of the three
 * solved games, mini-drawmaha's deals and full decision tree, and how many
 * hands the race actually sampled against it, both seats. The sampler saw a
 * few hundredths of a percent of the tree and still drove exploitability to 6
 * chips per hundred hands, which is the whole case for sampling.
 */

const say = (n: number): string => {
  if (n >= 1e9) return `${(n / 1e9).toFixed(1)}B`
  if (n >= 1e6) return `${(n / 1e6).toFixed(n >= 1e7 ? 0 : 2)}M`
  if (n >= 1e3) return `${(n / 1e3).toFixed(0)}k`
  return String(n)
}

export function ScaleChart() {
  const rows = [
    ...SIZES.map((s) => ({ name: `${s.game}, infosets`, n: s.infosets, subject: s.rung === 3 })),
    { name: 'mini-drawmaha, deals', n: DEALS, subject: false },
    { name: 'mini-drawmaha, tree nodes', n: DECISION_NODES, subject: true },
    { name: 'hands sampled per rule', n: FINAL_ITERATION * WORKERS * 2, subject: true },
  ]
  const most = Math.log10(Math.max(...rows.map((r) => r.n)))
  return (
    <Bars
      measure="how many, counted from 1"
      more="log axis, each step to the right is a multiple"
      label="The size of each game on a log axis"
      step={36}
      rows={rows.map((r) => ({ name: r.name, f: Math.log10(r.n) / most, value: say(r.n), subject: r.subject }))}
    />
  )
}
