import { REFIT_ARMS } from '../deep'
import { perHundred } from '../research'
import { Bars } from './Plot'

/**
 * Refit steps and learning rate at one million hands: the same net on the
 * same hands, only the fit changed. Two groups, one per net; the lowest grade
 * is the subject.
 */

const cut = (from: number, to: number) => `−${Math.round((1 - to / from) * 100)}%`
const lrWord = (lr: number) => (lr === 0.001 ? '1e-3' : lr === 0.0005 ? '5e-4' : String(lr))

export function RefitChart() {
  const best = REFIT_ARMS.reduce((a, b) => (b.exact < a.exact ? b : a))
  const most = Math.max(...REFIT_ARMS.map((a) => a.exact))
  const rows = REFIT_ARMS.map((a, i) => {
    const before = REFIT_ARMS[i - 1]?.net === a.net ? REFIT_ARMS[i - 1] : undefined
    return {
      group: before ? undefined : a.net,
      name: `${a.steps.toLocaleString()} steps, lr ${lrWord(a.lr)}`,
      f: a.exact / most,
      value: perHundred(a.exact).toFixed(1),
      note: before && `${cut(before.exact, a.exact)} against the ${before.steps.toLocaleString()}-step fit`,
      subject: a === best,
    }
  })
  return <Bars measure="exploitability at 1M hands per seat, chips per 100 hands" better="lower" label="Exact average of five refit settings at one million hands per seat" step={36} rows={rows} />
}
