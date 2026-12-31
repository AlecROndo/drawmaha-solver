import { ACTIONS, type Action } from '../sim/game'

/** The action's name, in lower case. */
export function actionName(a: Action): string {
  return ACTIONS[a]
}

/** What a chart says under itself before the first round. */
export const noRounds = (vsYou: boolean): string =>
  vsYou ? 'No rounds yet: pick a throw to start the lines.' : 'No rounds yet: press Run or Step to start the lines.'

/** Fixed-decimals number, e.g. 0.333. */
export function fmt(x: number, digits = 3): string {
  return x.toFixed(digits)
}

/** Signed fixed-decimals number, e.g. +1.000 / −0.500. */
export function fmtSigned(x: number, digits = 3): string {
  const s = x.toFixed(digits)
  return x >= 0 ? `+${s}` : s
}

/** Vector as (a, b, c). */
export function fmtVec(v: readonly number[], digits = 3, signed = false): string {
  const f = signed ? (x: number) => fmtSigned(x, digits) : (x: number) => fmt(x, digits)
  return `(${v.map(f).join(', ')})`
}

/** Iteration count grouped by a space that never breaks, e.g. 52 400. */
export function fmtIter(t: number): string {
  return t.toLocaleString('en-US').replace(/,/g, '\u00a0')
}

/** Speed like 10, 250, 1.2k, 50k. */
export function fmtSpeed(s: number): string {
  if (s >= 1000) {
    const k = s / 1000
    return `${k >= 10 ? Math.round(k) : k.toFixed(1)}k`
  }
  return String(Math.round(s))
}
