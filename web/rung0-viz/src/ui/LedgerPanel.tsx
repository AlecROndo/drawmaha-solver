import { useState } from 'react'
import { Switch } from '../bench/parts'
import type { Engine } from '../sim/engine'
import { ACTIONS, exploitability } from '../sim/game'
import { averageStrategy, strategy } from '../sim/ledger'
import { fmt, fmtIter } from './format'
import { TracePanel } from './TracePanel'

const W = 280
const H = 188
/** The zero line all three stages share, and how far a full bar reaches from it. */
const ZERO = 84
const REACH = 58

/**
 * Three thin bars about a zero line. A negative one is hollow: R⁺ clips it, so
 * it never drives play. Nothing eases: at a thousand rounds a second a bar on
 * its way would disagree with the number over it.
 */
function Bars({ title, values, top, digits, third }: { title: string; values: readonly number[]; top: number; digits: number; third?: boolean }) {
  return (
    <div className="chart">
      <p className="c-title">
        <b>{title}</b>
      </p>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`${title}: ${ACTIONS.map((a, i) => `${a} ${fmt(values[i], digits)}`).join(', ')}`}>
        <path className="c-axis" d={`M0 ${ZERO}H${W}`} />
        {third && <path className="c-mark" d={`M0 ${ZERO - REACH / 3}H${W}`} />}
        {values.map((v, i) => {
          const x = 50 + i * 90
          const h = Math.max((Math.abs(v) / top) * REACH, 1)
          const low = v < 0
          return (
            <g key={ACTIONS[i]} className="r-subject">
              <rect className={low ? 'c-bar hollow' : 'c-bar'} x={x - 4} y={low ? ZERO : ZERO - h} width={8} height={h} />
              <text className="c-end" x={x} y={low ? ZERO + h + 16 : ZERO - h - 7} textAnchor="middle">
                {fmt(v, digits)}
              </text>
              <text className="c-tick" x={x} y={H - 4} textAnchor="middle">
                {ACTIONS[i]}
              </text>
            </g>
          )
        })}
        {third && (
          <text className="c-tick" x={W} y={ZERO - REACH / 3 - 6} textAnchor="end">
            ⅓
          </text>
        )}
      </svg>
    </div>
  )
}

/** One learner's whole state: cumulative regret, the strategy it makes, the average that converges. */
export function LedgerPanel({ engine, running }: { engine: Engine; running: boolean }) {
  const [shown, setShown] = useState(0)
  const selfPlay = engine.config.mode === 'self-play'
  const player = selfPlay ? shown : 0
  const L = engine.ledgers[player]
  const avg = averageStrategy(L)

  return (
    <section className="sec" id="ledger">
      <p className="eyebrow">The ledger of {selfPlay ? `player ${player}` : engine.config.mode === 'vs-you' ? 'the bot' : 'the learner'}</p>
      <h2>Positive regret sets the next throw.</h2>
      <p className="lede">
        σ is built from R⁺ = max(R, 0) only, so a regret below zero never drives play; its bar is drawn hollow.
      </p>
      <div className="row ledger-row">
        {selfPlay && (
          <Switch
            label="Player shown"
            options={[0, 1].map((id) => ({ id, label: `Player ${id}` }))}
            value={player}
            onChange={setShown}
          />
        )}
        <span className="mono">
          {engine.iteration === 0 ? (
            'Before the first round nothing is regretted, so every throw has a third.'
          ) : (
            <>
              After round <b>{fmtIter(engine.iteration)}</b>, the average is exploitable for{' '}
              <b>{fmt(exploitability(avg), 4)}</b> chips per round.
            </>
          )}
        </span>
      </div>
      <div className="flow">
        <Bars title="Cumulative regret R" values={L.R} top={Math.max(1, ...L.R.map(Math.abs))} digits={1} />
        <span aria-hidden>→</span>
        <Bars title="Current σ = R⁺ / ΣR⁺" values={strategy(L)} top={1} digits={2} />
        <span aria-hidden>→</span>
        <Bars title="Average S / n" values={avg} top={1} digits={3} third />
      </div>
      <TracePanel engine={engine} running={running} />
    </section>
  )
}
