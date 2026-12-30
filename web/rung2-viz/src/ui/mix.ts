import type { Act } from '../leduc'
import { AGGRESSION } from '../play'

/** One spot's mixed strategy: a share for each action it allows. */
export type Row = Partial<Record<Act, number>>

/** The actions a row holds, the bet or raise first and the fold last. */
export const actsOf = (row: Row): Act[] => AGGRESSION.filter((a) => a in row)

/** A share as a whole percent. */
export const pct = (x: number): string => `${(x * 100).toFixed(0)}%`
