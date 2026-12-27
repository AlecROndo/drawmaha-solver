/**
 * What the range explorer says about its own numbers: per game, the
 * paragraph on where they come from, and one sentence per panel on how to
 * read it.
 *
 * Mini-drawmaha's paragraph is one text with two homes: the scrolling page
 * (`MiniRange.tsx`, on `/rung3`'s Learn tab) prints it at its foot and the
 * one-window page prints it in the sheet its "About" opens
 * (`fit/About.tsx`), so the two cannot drift. The per-panel sentences are
 * the sheet's alone. On the scrolling page each panel prints its own
 * sentence under itself (`Grid`, `Ribbon`, `Deck`, the hand so far's hint);
 * a page that fits a window has no room under a panel and hides those, so
 * `PANEL_NOTES` restates them in one list. A change to a panel's sentence is
 * a change here too.
 */

import { count } from './bars'
import type { GameId } from './hash'

/** Holdings sampled per seat in the full game. Enough that a 0.2% cell holds ~100 hands; cheap enough to resample on a board change. */
export const FULL_SAMPLE = 50_000


/** The provenance paragraph: which strategies, how the ranges are rebuilt, the one rounding. Text only; the caller sets it in a `<p>`. */
export function MiniFootnote() {
  return (
    <>
      Three strategies of one game sit behind the switch: the tabular LCFR average (2M lockstep iterations, 20M hands per seat) and Deep CFR
      at iteration 500 (5M hands per seat), as Π, its policy net — the average a game too big for tables can keep — and as the exact average
      of its iterates. Each is exported once per public decision point (141 of them) as the mix of every private key, 6.2 million rows, and the
      browser rebuilds the ranges exactly: it enumerates every hole (and discard) the actor could hold given the board, relabels suits jointly
      the way the solver’s key does, and weights each state by the product of the actor’s own action probabilities along the line. The states a
      spot holds are the same under all three; only their weights and mixes change. Nothing here is sampled or illustrative; the one rounding
      is the export’s, a byte per probability in 1/250ths, so an action taken under 0.2% of the time reads as never. The exploitability quoted
      is the exact best response’s, from the committed grades file the manifest names.
    </>
  )
}

/** The full game's provenance paragraph: what is sampled, what is illustrative. Text only; the caller sets it in a `<p>`. */
export function FullFootnote() {
  return (
    <>
      Every number on this page is computed in the browser from {count(FULL_SAMPLE)} sampled holdings per seat on the flop you typed: each is
      scored as the five cards alone and as the best two with the board, and its two equities are its percentile in the sample. The action
      mix is not a solver’s. It is an illustrative rule, so the interface could be built and used before the network exists; when it does, the
      policy module is the one file that changes.
    </>
  )
}

const GRID_NOTE = (inHand: string) =>
  `Rows: what the ${inHand} in hand make. Columns: what two of them make with the board. A cell’s tint is the action most of its region takes, deeper for a larger region; the bar along its foot is the region’s whole mix. Press a row or column header to keep only that region; press a cell to pin it.`
const RIBBON_NOTE = 'By class, each band is one inner class at its share of the range in view, split by its mix, the strongest on top. The other keys sort every holding by one equity, weakest at the bottom.'
const LEDGER_NOTE = 'The range as rows that open: an inner class, the outer columns within it, the hands in that cell. An action in the spot’s key sorts the classes by it.'
const DECK_NOTE = 'Press a card to hold it; the range narrows to the holdings that contain every held card. The bar under a card is how over-represented it is among the holdings that bet the pot.'

/** One sentence per panel, per game, in the order the page lays the panels out. */
export const PANEL_NOTES: Record<GameId, readonly (readonly [string, string])[]> = {
  mini: [
    ['Hand so far', 'Press an action to play it; its number is the share of that seat’s range that takes it. Press a step to rewind, a board card to change it.'],
    ['Grid', GRID_NOTE('three')],
    ['Strength ribbon', RIBBON_NOTE],
    ['The two equities', 'Outer equity across, inner equity up; depth is how many holdings, colour is what most of them do. It needs both board cards: with one out, only the inner half can be scored.'],
    ['Ledger', LEDGER_NOTE],
    ['Deck', DECK_NOTE],
  ],
  full: [
    ['Hand so far', 'Type a flop; press seat 0’s step to switch it between a pot bet and a check; press either of your steps to see that decision. Seat 0 throws by its own mix. The turn, the river and the showdown wait on the network.'],
    ['Grid', GRID_NOTE('five')],
    ['Strength ribbon', RIBBON_NOTE],
    ['The two equities', 'Outer equity across, inner equity up; depth is how many holdings, colour is what most of them do.'],
    ['Ledger', LEDGER_NOTE],
    ['Deck', `${DECK_NOTE} With cards held the holdings are enumerated exactly, not sampled.`],
  ],
}
