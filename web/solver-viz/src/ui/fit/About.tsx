/**
 * The sheet the bar's "About" opens: how to read each panel, and where the
 * numbers come from. A page that scrolls sets those words under each panel
 * and at its foot; a page that fits a window has no foot, so they are one
 * press away instead of always in the way.
 */

import type { GameId } from '../hash'
import { FullFootnote, MiniFootnote, PANEL_NOTES } from '../Notes'
import { Sheet } from '../Sheet'

/**
 * `game`: whose notes to print (the full game's say what is illustrative);
 * `onClose`: called by the sheet's Close button and by Escape.
 * Returns the sheet, which the page's sheet rules float over the tool's
 * top-right corner. `App` renders it while its About button is pressed.
 */
export function About({ game, onClose }: { game: GameId; onClose: () => void }) {
  return (
    <div className="fit-about">
      <Sheet title="About these numbers" onClose={onClose}>
        <dl className="fit-notes">
          {PANEL_NOTES[game].map(([panel, note]) => (
            <div key={panel}>
              <dt>{panel}</dt>
              <dd>{note}</dd>
            </div>
          ))}
        </dl>
        <p className="fit-source">
          {game === 'mini' ? <MiniFootnote /> : <FullFootnote />}
        </p>
      </Sheet>
    </div>
  )
}
