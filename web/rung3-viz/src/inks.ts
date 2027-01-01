/**
 * Which ink each series wears, the same in every figure of the write-up.
 * LCFR's table is the subject; Deep CFR's exact average is the accent, its
 * policy net Π the draw's blue, dotted, and the current iterate the muted
 * dash. The two rules that throw negative regret away share the muted ink,
 * CFR+ dashed and DCFR solid, because the finding is that they became one
 * rule. Kept out of the component files so fast refresh has only components
 * to refresh.
 */

import type { Objective } from './deep'
import type { Rule } from './research'
import type { Ink } from './ui/chart'

export const RULE_INK: Record<Rule, Ink> = { lcfr: 'subject', vanilla: 'third', cfrplus: 'control', dcfr: 'control-solid' }

export const OBJ_INK: Record<Objective, Ink> = { exact: 'second', pi: 'third', current: 'control' }

/** The three objects as a line's end names them. */
export const OBJ_WORD: Record<Objective, string> = { exact: 'exact', pi: 'Π', current: 'current' }

/**
 * An action's colour by its word, the site's action colours: the bet and the
 * raise red, the call and the check green, the fold slate. At the draw,
 * standing pat has a colour of its own and the three throws are the draw's
 * blue at three depths, low to top.
 */
export function inkFor(column: string): string {
  switch (column) {
    case 'bet':
    case 'raise':
      return 'var(--act-bet)'
    case 'call':
      return 'var(--act-call)'
    case 'check':
      return 'var(--act-check)'
    case 'fold':
      return 'var(--act-fold)'
    case 'stand pat':
      return 'var(--act-pat)'
    case 'throw low':
      return 'var(--throw-low)'
    case 'throw mid':
      return 'var(--throw-mid)'
    case 'throw top':
      return 'var(--throw-top)'
    default:
      return 'var(--ink-3)'
  }
}
