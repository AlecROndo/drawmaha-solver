import { FROZEN } from '../research'
import { Draw, Plot, Readout } from './Plot'
import { linScale } from './scales'

/**
 * Two seats, two best responses, on one line of chips. Exploitability is the
 * mean of what a perfect P0 wins against the strategy's P1 and what a perfect
 * P1 wins against its P0. The game is not symmetric (P1 acts last in both
 * rounds and at the draw), so the two are read against the seats' own values
 * in self-play, not against zero: a perfect P0 still loses 0.034 a hand,
 * because the seat is worth −0.091 to begin with.
 */

const signed = (v: number, d = 3) => `${v >= 0 ? '+' : '−'}${Math.abs(v).toFixed(d)}`

const SEATS = [
  { seat: 'P0', own: FROZEN.value_p0, best: FROZEN.br0, y: 40 },
  { seat: 'P1', own: -FROZEN.value_p0, best: FROZEN.br1, y: 100 },
]
const AXIS = 140

export function SeatsChart() {
  const gain = SEATS.map((s) => s.best - s.own)
  return (
    <>
      <Plot
        measure="value of the seat, chips per hand"
        more="ring: self-play, dot: best response · a shorter line is better"
        label="Each seat's value in self-play and a perfect adversary's result in it, on a line of chips per hand"
        h={170}
      >
        {(w) => {
          const narrow = w < 560
          const x = linScale(-0.32, 0.42, 0, w)
          const own = narrow ? 'self' : 'self-play'
          const best = narrow ? 'best' : 'best response'
          return (
            <>
              <path className="c-axis" d={`M0 ${AXIS}H${w}`} />
              <path className="c-axis" d={`M${x(0)} 8V${AXIS}`} />
              {(narrow ? [-0.2, 0, 0.2] : [-0.2, 0, 0.2, 0.4]).map((v) => (
                <g key={v}>
                  <path className="c-axis" d={`M${x(v)} ${AXIS}v5`} />
                  <text className="c-tick" x={x(v)} y={AXIS + 20} textAnchor="middle">
                    {v === 0 ? '0' : signed(v, 1)}
                  </text>
                </g>
              ))}
              {SEATS.map((s, i) => (
                <g key={s.seat} className="r-subject">
                  <text className="c-group" x={0} y={narrow ? s.y - 14 : s.y + 4}>
                    {s.seat}
                  </text>
                  <Draw>
                    <path className="c-line" d={`M${x(s.own) + 4} ${s.y}H${x(s.best)}`} />
                    <circle className="c-ring" cx={x(s.own)} cy={s.y} r={4} />
                    <circle className="c-dot" cx={x(s.best)} cy={s.y} r={4} />
                  </Draw>
                  <text className="c-tick c-halo" x={x(s.own) - 12} y={s.y + 4} textAnchor="end">
                    {own} {signed(s.own)}
                  </text>
                  <text className="c-tick c-halo" x={x(s.best) + 12} y={s.y + 4}>
                    {best} {signed(s.best)}
                  </text>
                  <text className="c-value c-halo" x={(x(s.own) + x(s.best)) / 2} y={s.y - 14} textAnchor="middle">
                    gains {signed(gain[i])}
                  </text>
                </g>
              ))}
            </>
          )
        }}
      </Plot>
      <Readout
        live={false}
        rows={[
          { name: 'exploitability', value: FROZEN.exploitability.toFixed(4) },
          { name: '(BR₀ + BR₁) / 2', value: `(${signed(SEATS[0].best)} ${SEATS[1].best >= 0 ? '+' : '−'} ${Math.abs(SEATS[1].best).toFixed(3)}) / 2` },
          { name: 'mean gain', value: `(${signed(gain[0])} + ${gain[1].toFixed(3)}) / 2` },
        ]}
      />
    </>
  )
}
