/** The answer in large type: a filled block for each action with how often these hands take it, and the way on through the hand. */

import { advance } from '../../../../solver-viz/src/ui/MiniScore'
import type { MiniModel } from '../../../../solver-viz/src/ui/useMiniRange'
import { mixPct, spotWords } from '../../spot'
import type { Spot } from './useSpot'

/** In: the model, the spot, whether it is an earlier one's, and what resting on a block singles out. Out: the blocks, or a line where no decision stands. */
export function Acts({ model, spot, stale, onPreview }: { model: MiniModel; spot: Spot | null; stale: boolean; onPreview: (hue: string | null) => void }) {
  const { decision, line, onLine, setPicking } = model
  if (decision.kind === 'over' || decision.kind === 'board2') {
    const { who, detail } = spotWords(line)
    return <div className="acts-note"><b>{decision.kind === 'over' ? who : "The solver's play depends on this card."}</b><span>{decision.kind === 'over' ? detail : 'Pick it from the deck.'}</span></div>
  }
  if (!spot) return <div className="acts-note"><span>{model.loadError ? 'No answer until the strategy loads.' : model.waiting}</span></div>
  const text = mixPct(spot.actions.map((a) => spot.whole.all[a.slot]))
  return (
    <div className="acts" data-n={spot.actions.length}>
      {spot.actions.map((a, k) => (
        <button key={k} type="button" className="act" data-a={a.hue} aria-disabled={stale} aria-label={`${a.name}${a.chips ? `, ${a.chips} chips` : ''}: ${text[k]} of hands. Follow it.`}
          onClick={() => { if (stale) return; onPreview(null); setPicking(null); onLine(advance(line, a.key)) }}
          onPointerEnter={(e) => { if (e.pointerType === 'mouse') onPreview(a.hue) }} onPointerLeave={() => onPreview(null)}>
          <span>{a.name}{a.chips ? ` · ${a.chips}` : ''}</span>
          <b>{text[k]}</b>
        </button>
      ))}
    </div>
  )
}
