import { FINAL_COLUMNS, RULES, RULE_NAME, perHundred, type Column } from '../research'
import { Bars } from './Plot'

/**
 * Which average to read out of a run. Every rule banks its primary, linear
 * (weight t) average and may bank further columns of the very same play at
 * other weights, uniform (weight 1) or quadratic (weight t²), for free, since
 * nothing reads an average while training. Here they are at the end of the
 * race: linear beats uniform under vanilla and CFR+, and DCFR's own quadratic
 * average edges its linear one.
 */

const COLUMN_WORD: Record<Column, string> = { linear: 'linear, weight t', uniform: 'uniform, weight 1', quadratic: 'quadratic, weight t²' }

export function ColumnsChart() {
  const bars = RULES.flatMap((rule) =>
    (['linear', 'uniform', 'quadratic'] as const)
      .flatMap((column) => FINAL_COLUMNS.filter((p) => p.rule === rule && p.column === column))
      .map((p, i) => ({ v: perHundred(p.exploitability), name: COLUMN_WORD[p.column], subject: p.column === 'linear', group: i === 0 ? RULE_NAME[rule] : undefined })),
  )
  const most = Math.max(...bars.map((b) => b.v))
  return (
    <Bars
      measure="exploitability at 20M hands per seat, chips per 100 hands"
      better="lower"
      label="Exploitability of each averaging column at the end of the race"
      step={24}
      rows={bars.map((b) => ({ ...b, f: b.v / most, value: b.v.toFixed(1) }))}
    />
  )
}
