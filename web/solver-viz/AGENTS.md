# `solver-viz/` — the range interface at `/explorer`

Two games behind one interface, and they are not equally real:

- **Mini-drawmaha is exact, and three strategies sit behind one switch.**
  `public/mini/`, `public/mini-deep-pi/` and `public/mini-deep-exact/` are
  the exports written by `uv run minidraw-ranges --release tabular|deep-pi|deep-exact`
  from the released strategies (the entries of `RELEASES` in
  `src/drawmaha_solver/minidrawmaha/answer/releases.py` that name a
  directory: rung 3's tabular LCFR, and rung 4's Deep CFR at iteration 500
  as Π and as the exact average; the catalogue's other entries are the deal
  pack's, not behind this switch): one file per public decision point, plus
  the key tables per shape. The three exports share their key tables and point walk byte
  for byte and differ only in the chunks, which is what lets the switch
  (`src/mini/strategies.ts`, the strategy as the hash's third segment in
  `src/ui/hash.ts`) change the export under a spot while the line, the held
  cards and the filters stay. The browser rebuilds the actor's whole range
  at a spot from the export, weighted by the actor's own action
  probabilities along the line. Each `index.json` names its strategy and
  carries its grade, copied from the committed grades file at export time;
  the Strategy select in the page's bar and the exploitability row under
  "This spot" read it from that manifest (`describeStrategy` in
  `src/mini/strategies.ts`), never typed in TypeScript, and the Python
  tests hold the copy to the file. `src/mini/canonical.ts`,
  `src/mini/ranking.ts`, `src/mini/grammar.ts` and `src/mini/points.ts` are
  ports of the Python key, hand ranking, betting grammar and public tree,
  pinned to `src/mini/fixtures.json`, which the Python side generates and
  checks (`tests/minidrawmaha/test_range_export.py`). The fixtures depend on
  the rules alone: the exporter refuses to overwrite them unless told
  (`--write-fixtures`). When the Python key or grammar changes, re-pin the
  fixtures on purpose and re-export every strategy; never patch a port to
  agree with stale data.
- **Full Drawmaha is the interface ahead of rung 4's network.** The range's
  composition (`src/engine/sample.ts`) is sampled and real; the **action mix
  is illustrative**, a smooth function of each hand's two equities in
  `src/engine/policy.ts`. That file is the one that changes when the network
  exists. Every view drawing those numbers says so in its status line.

`src/ui/game.ts` is all the shared views know about a game: the grid's two
axes, how many cards a hand holds, and how a deck is laid out. The same
grid, ledger, deck and draw board draw both games through it; a view that
needs more than that is asking for a per-game component, not a wider
interface.

**`web/main-viz` reads this app's source and exports.** The solver page at
`/solver` imports `src/mini/` and `src/ui/MiniScore.tsx` and fetches
`/explorer/mini*/`, as `/rung3`'s Learn does; those modules may import no
package (`tests/test_vercel_config.py`).

## The page is one window

On `/explorer` the whole tool is on screen and the window does not scroll:
the hand so far and the deck at left, the spot's head over the matrix in the
centre, every figure at once at right. `src/ui/fit/Shell.tsx` is that
arrangement and it only places panels; each game builds its panels as tiles
(`src/ui/fit/MiniFit.tsx` from the model in `src/ui/useMiniRange.ts`,
`src/ui/FullRange.tsx` from its own state). `App.tsx` sets `body.rx-fit`,
and the rules behind it in `src/index.css` are what lock the window, from
1180 × 680 px up; under that the same panels stack and the page scrolls.

- **Nothing in a tile has a fixed height.** The grid divides the window
  between tiles, the matrix's rows share its tile and are drawn `dense` when
  a row comes out shorter than a cell's three lines need (`Stage` reads the
  row's own height; the need is `CELL_NEEDS_PX`, which a test holds to what
  `src/index.css` declares a cell to be, so a change to a cell's padding or
  type is a change to that number), and the ribbon and the plane are
  told their tile's size and draw at it (`src/ui/fit/Measured.tsx`), so a
  label is the same size in any window. Only the ledger and the hand so far
  scroll, each inside its own tile.
- **What a document would print under a panel is in About.** The sentence
  under each panel and the paragraph at the page's foot are in the sheet the
  bar's About opens (`src/ui/Notes.tsx`, `src/ui/fit/About.tsx`). The grid's
  headers are the row and column filter, and the bar's select is the only
  strategy switch.
- **`/learn` draws the same model in its own layout.** It reads
  `useMiniRange` and styles its own parts (`web/rung3-viz/src/ui/learn/`), so
  a number changed here changes there and a panel changed here does not.
- **A layout change is checked in a browser.** No unit test can hold "it
  fits": build and serve the site, then run
  `node scripts/site/solver_fit_check.mjs`, which opens both games at four
  window sizes and eleven states (the two sheets open among them) and fails
  if the page scrolls, a panel or an open sheet is missing or leaves the
  window, a panel cuts off its own content, or the matrix switches between
  dense and not while nothing is pressed. `--sizes` checks other windows,
  for the heights in between. Every tile carries `data-panel`, the name that
  check finds it by.
