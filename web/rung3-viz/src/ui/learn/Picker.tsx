/** The whole deck in the grid's place, to deal the second board card or change either one. */

import type { MiniCard } from '../../../../solver-viz/src/mini/cards'
import { miniGlyph } from '../../../../solver-viz/src/mini/cards'
import { freeCards } from '../../../../solver-viz/src/ui/MiniScore'
import type { MiniModel } from '../../../../solver-viz/src/ui/useMiniRange'
import { DECK } from '../../spot'
import { Face } from './parts'

/** In: the model and which board card. Out: the deck. A new first card starts the hand again; a new second card opens the last round. */
export function Picker({ model, which }: { model: MiniModel; which: 1 | 2 }) {
  const { line, onLine, setPicking } = model
  const now = which === 1 ? line.board1 : line.board2
  const free = freeCards(line, now)
  /** In: a card. Out: nothing; deals it and brings the grid back. */
  const deal = (c: MiniCard) => {
    onLine(which === 1 ? { board1: c, r1: '', draws: [], board2: null, r2: '' } : { ...line, board2: c, r2: '' })
    setPicking(null)
  }
  const others = free.filter((c) => c !== now)
  return (
    <div className="picker" role="group" aria-label={now === null ? 'Deal the second board card' : `Change the ${which === 1 ? 'first' : 'second'} board card`}>
      <div className="picker-head">
        <p><b>{now === null ? 'Deal the second board card.' : `Change the ${which === 1 ? 'first' : 'second'} board card.`}</b> {which === 1 ? 'The hand starts again from the first bet.' : now === null ? 'It opens the last round.' : 'The last round starts again.'}</p>
        <button type="button" className="btn" onClick={() => deal(others[Math.floor(Math.random() * others.length)])}>Random card</button>
        {now !== null && <button type="button" className="btn" onClick={() => setPicking(null)}>Cancel</button>}
      </div>
      <div className="picker-deck">
        {DECK.map((c) => (
          <button key={c} type="button" className="pick" disabled={!free.includes(c)} aria-pressed={c === now} aria-label={`${miniGlyph(c)}${free.includes(c) ? '' : ', on the board'}`} onClick={() => deal(c)}>
            <Face card={c} />
          </button>
        ))}
      </div>
    </div>
  )
}
