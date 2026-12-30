import { inkFor } from '../inks'
import { CATEGORY_NAME, type SpotFigure } from '../research'

/**
 * What the frozen strategy does, by inner category: one bar a category split
 * by its mix, one block a spot, and every share written out over the bar in
 * its own column. The bars average each spot's strategy over every physical
 * deal of the category with equal weight, so they show what the solution does
 * holding that hand, not how often the line happens.
 */

/** A column's head: an action's own word, and the draw's four in one syllable each. */
const HEAD: Record<string, string> = { 'stand pat': 'pat', 'throw low': 'low', 'throw mid': 'mid', 'throw top': 'top' }

/** A share as printed: whole percents, and "<1" for one that rounds to nothing but is not. */
const share = (v: number): string => (v * 100 >= 0.5 ? (v * 100).toFixed(0) : v * 100 >= 0.05 ? '<1' : '0')

function Spot({ fig }: { fig: SpotFigure }) {
  return (
    <table className="spot" style={{ '--n': fig.columns.length } as React.CSSProperties}>
      <caption>{fig.title}</caption>
      <thead>
        <tr>
          <th>hand</th>
          {fig.columns.map((c) => (
            <th key={c} scope="col" title={c}>
              <i style={{ background: inkFor(c) }} />
              {HEAD[c] ?? c}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {fig.rows.map((row) => (
          <tr key={row.category}>
            <th scope="row">{CATEGORY_NAME[row.category]}</th>
            {row.mix.map((v, i) => (
              <td key={fig.columns[i]}>{share(v)}</td>
            ))}
            <td className="mix" aria-hidden="true">
              {row.mix.map((v, i) => (
                <i key={fig.columns[i]} style={{ flex: `${v} 0 0`, background: inkFor(fig.columns[i]) }} />
              ))}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

export function SpotBars({ figures, more }: { figures: SpotFigure[]; more?: string }) {
  return (
    <div className="chart">
      <p className="c-title">
        <b>share of each action, %</b>
        <span> · by the three cards held, commonest first{more && ` · ${more}`}</span>
      </p>
      <div className="spots">
        {figures.map((fig) => (
          <Spot key={fig.key} fig={fig} />
        ))}
      </div>
    </div>
  )
}
