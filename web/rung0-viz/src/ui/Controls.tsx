import { useEffect, useState } from 'react'
import type { Mode } from '../sim/engine'
import type { Action, Vec3 } from '../sim/game'
import { ACTIONS } from '../sim/game'
import { Slider, Switch } from '../bench/parts'
import { fmtSpeed } from './format'
import type { Simulation } from './useSimulation'

const MODES: { id: Mode; label: string }[] = [
  { id: 'self-play', label: 'Self-play' },
  { id: 'vs-fixed', label: 'Vs a fixed mix' },
  { id: 'vs-you', label: 'Vs you' },
]

const SPEED_MIN = 10
const SPEED_MAX = 50_000

/** The slider's 0 to 100 as rounds a second, on a log scale from 10 to 50k. */
function sliderToSpeed(v: number): number {
  const s = SPEED_MIN * (SPEED_MAX / SPEED_MIN) ** (v / 100)
  return Math.round(s)
}

/** The inverse: where a speed sits on the slider. */
function speedToSlider(s: number): number {
  return (Math.log(s / SPEED_MIN) / Math.log(SPEED_MAX / SPEED_MIN)) * 100
}

/**
 * Everything that drives the run: run and step (or, against you, the three
 * throws), who the learner plays, the fixed opponent's mix, speed and seed.
 */
export function Console({ sim }: { sim: Simulation }) {
  const auto = sim.mode !== 'vs-you'
  const [seedText, setSeedText] = useState(String(sim.seed))

  useEffect(() => setSeedText(String(sim.seed)), [sim.seed])

  const commitSeed = () => {
    const s = Number.parseInt(seedText, 10)
    if (Number.isFinite(s) && s !== sim.seed) sim.setSeed(s)
    else setSeedText(String(sim.seed))
  }

  // space = run/pause, → = step ×1 (never while typing in a field)
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement
      if (target.tagName === 'INPUT' || target.tagName === 'TEXTAREA') return
      if (!auto) return
      if (e.code === 'Space') {
        e.preventDefault()
        sim.setRunning(!sim.running)
      } else if (e.code === 'ArrowRight') {
        e.preventDefault()
        sim.stepN(1)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [auto, sim])

  // Raw slider weights; the opponent distribution is their normalization, so
  // dragging one slider never fights the user by rescaling itself.
  const [weights, setWeights] = useState<Vec3>([50, 25, 25])

  const setWeight = (i: number, w: number) => {
    const next = [...weights] as Vec3
    next[i] = w
    setWeights(next)
    const sum = next[0] + next[1] + next[2]
    if (sum > 0) sim.setFixedDist([next[0] / sum, next[1] / sum, next[2] / sum] as Vec3)
  }

  return (
    <div className="console" role="group" aria-label="Run controls">
      <div className="row">
        {auto ? (
          <>
            <button type="button" className="btn primary run" onClick={() => sim.setRunning(!sim.running)}>
              {sim.running ? 'Pause' : 'Run'}
            </button>
            <button type="button" className="btn" onClick={() => sim.stepN(1)}>
              Step ×1
            </button>
            <button type="button" className="btn" onClick={() => sim.stepN(100)}>
              ×100
            </button>
            <button type="button" className="btn" onClick={() => sim.stepN(10_000)}>
              ×10k
            </button>
          </>
        ) : (
          ACTIONS.map((name, i) => (
            <button type="button" className="btn" key={name} onClick={() => sim.playUserAction(i as Action)}>
              {name[0].toUpperCase() + name.slice(1)}
            </button>
          ))
        )}
        <button type="button" className="btn push" onClick={sim.reset}>
          Reset
        </button>
      </div>

      <div className="row">
        <Switch label="Opponent" options={MODES} value={sim.mode} onChange={sim.setMode} />
      </div>

      {sim.mode === 'vs-fixed' && (
        <div className="row weights" role="group" aria-label="Opponent distribution">
          <span className="label">The opponent throws</span>
          {ACTIONS.map((name, i) => (
            <span className="weight mono" key={name}>
              {name}
              <Slider label={`Weight of ${name}`} min={0} max={100} value={weights[i]} onChange={(w) => setWeight(i, w)} />
              <b>{Math.round(sim.fixedDist[i] * 100)}%</b>
            </span>
          ))}
        </div>
      )}

      <div className="row speed">
        {auto && (
          <>
            <span className="label">Speed</span>
            <Slider
              label="Speed, rounds a second"
              min={0}
              max={100}
              value={speedToSlider(sim.speed)}
              onChange={(v) => sim.setSpeed(sliderToSpeed(v))}
            />
            <span className="mono rate">{fmtSpeed(sim.speed)} rounds / s</span>
          </>
        )}
        <label className="row">
          <span className="label">Seed</span>
          <input
            type="text"
            inputMode="numeric"
            value={seedText}
            onChange={(e) => setSeedText(e.target.value)}
            onBlur={commitSeed}
            onKeyDown={(e) => e.key === 'Enter' && (e.target as HTMLInputElement).blur()}
            aria-label="RNG seed"
          />
        </label>
      </div>
    </div>
  )
}
