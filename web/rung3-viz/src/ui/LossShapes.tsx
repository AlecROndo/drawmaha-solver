import { Axes, Draw, Plot } from './Plot'
import { linScale } from './scales'

/**
 * Why cross-entropy: how squared error and cross-entropy price the same 0.03
 * miss at a rare action and at a coin flip. Two curves a panel, computed here
 * from the two losses' definitions (nothing read from a file): squared error
 * (q − p)² + ((1 − q) − (1 − p))², and cross-entropy minus its floor,
 * p·log(p/q) + (1 − p)·log((1 − p)/(1 − q)), which is the KL divergence.
 */

const mse = (p: number, q: number) => (q - p) ** 2 + (1 - q - (1 - p)) ** 2
const kl = (p: number, q: number) => p * Math.log(p / q) + (1 - p) * Math.log((1 - p) / (1 - q))

/** How many times more the rare action's miss costs under cross-entropy: the number the caption quotes. */
export const RARE_MISS_RATIO = kl(0.04, 0.01) / mse(0.04, 0.01)

const PANELS = [
  { p: 0.04, miss: 0.01, lo: 0.002, hi: 0.12, said: 'the action happens 4% of the time, Π says 1%' },
  { p: 0.5, miss: 0.53, lo: 0.38, hi: 0.62, said: 'the action happens 50% of the time, Π says 53%' },
]
const LOSSES = [
  { f: kl, ink: 'subject', name: 'cross-entropy' },
  { f: mse, ink: 'control', name: 'squared error' },
] as const
const Y_MAX = 0.06

export function LossShapes() {
  return (
    <div className="pair">
      {PANELS.map((panel) => (
        <Plot key={panel.p} measure="loss" better="lower" more={panel.said} label={`Squared error and cross-entropy for a 0.03 miss: ${panel.said}`} h={270}>
          {(w) => {
            const box = { l: 44, t: 8, r: w - 8, b: 240 }
            const x = linScale(panel.lo, panel.hi, box.l, box.r)
            const y = linScale(0, Y_MAX, box.b, box.t)
            const qs = Array.from({ length: 160 }, (_, i) => panel.lo + ((panel.hi - panel.lo) * i) / 159)
            const curve = (f: typeof mse) =>
              qs
                .filter((q) => f(panel.p, q) <= Y_MAX)
                .map((q, i) => `${i ? 'L' : 'M'}${x(q).toFixed(1)} ${y(f(panel.p, q)).toFixed(1)}`)
                .join('')
            return (
              <>
                <Axes box={box} x={{ ticks: [{ x: x(panel.p), text: `truth ${panel.p}` }], end: w < 330 ? "Π's" : "Π's probability" }} y={[0.04, 0.02, 0].map((v) => ({ y: y(v), text: v ? v.toFixed(2) : '0' }))} grid={[y(0.04), y(0.02)]} />
                <path className="c-guide" d={`M${x(panel.p)} ${box.t}V${box.b}`} />
                <Draw>
                  {LOSSES.map((l) => (
                    <g key={l.name} className={`r-${l.ink}`}>
                      <path className="c-line" d={curve(l.f)} />
                      <circle className="c-dot" cx={x(panel.miss)} cy={y(l.f(panel.p, panel.miss))} r={3} />
                    </g>
                  ))}
                </Draw>
                {LOSSES.map((l, i) => (
                  <text key={l.name} className={`c-end c-halo r-${l.ink}`} x={x(panel.p) - 58} y={box.b - 84 + i * 16}>
                    {l.name} <tspan>{l.f(panel.p, panel.miss).toFixed(4)}</tspan>
                  </text>
                ))}
              </>
            )
          }}
        </Plot>
      ))}
    </div>
  )
}
