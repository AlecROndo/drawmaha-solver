import { Slider } from '../../../rung0-viz/src/bench/parts'

/** Playback of a finished run: play or pause it, or drag to any checkpoint. */
export function Scrubber({
  iterations,
  index,
  playing,
  onToggle,
  onScrub,
}: {
  iterations: readonly number[]
  index: number
  playing: boolean
  onToggle: () => void
  onScrub: (index: number) => void
}) {
  const last = iterations.length - 1
  return (
    <div className="scrub" role="group" aria-label="Playback">
      <button type="button" className="btn primary" onClick={onToggle}>
        {playing ? 'Pause' : index >= last ? 'Replay' : 'Play'}
      </button>
      <Slider label="Checkpoint" value={index} min={0} max={last} onChange={onScrub} />
      <span className="mono">
        iteration <b>{iterations[index].toLocaleString('en-US')}</b> of {iterations[last].toLocaleString('en-US')} · log
      </span>
    </div>
  )
}
