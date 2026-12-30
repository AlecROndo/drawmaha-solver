# `rung3-viz/` — `/mini-drawmaha`, `/learn`, `/play`: the research publication, Learn, and the trainer

- **One app, three views, picked by path or hash.** `/mini-drawmaha`,
  `/learn` and `/play` (and `/rung3`, which picks by hash) all serve this
  app; `parseLocation` in `src/learn.ts` reads the tab from a hash that
  names one, else from the path's first segment, and `addressOf` writes the
  address back in the form the page was opened at. The path each tab is
  served at is `PATH_OF` there, and `tests/test_vercel_config.py` fails if
  one of them has no rewrite to this app. There is no tab strip: each address is a
  page of its own. The top bar marks Solver on Learn, Play on Play and
  Research on the write-up (`VIEWS` in `src/App.tsx`).
- **`/research` is not this app.** It opened the Research tab until
  2026-12-23; it is `web/main-viz`'s research page now.
  The footer links the write-up here by its title. Nothing
  in this app writes or links `/research` meaning the write-up.
- **The Research tab is a publication, not a dashboard.** `ui/WriteUp.tsx`
  mounts it: the contents rail (scroll-spy; under the head where there is no
  room beside it), a head whose right half is the lead chart, three results
  computed from the data and linked to their chapters, then
  `ui/Chapters.tsx`, nine chapters and Methods. Its styles are
  `src/writeup.css`, every rule under `.writeup`. A figure (`ui/Figure.tsx`)
  is the chart with its notes beside it: number, a title that states the
  finding, the readout, a caption, and a source line that names the file.
  Charts are drawn with `ui/Plot.tsx` and nothing else: the title line says
  the measure, the unit and which way is better; lines are named with their
  value where they end; hover, touch and arrow keys pick a mark, and its
  numbers go to the readout in the notes (`Readout`). An ink means one thing
  on the whole page (`src/inks.ts`): the table is ink, the net's exact
  average the accent, its policy net dotted draw blue, the current iterate
  dashed grey. There are no pull quotes. The numbers come from
  three modules and nothing else: `src/research.ts` (rung 3), `src/deep.ts`
  (every rung-4 grade file and the policy-net sweep) and `src/reach.ts`
  (where the exploitability lives, by reach); each has a vitest file that
  pins what the prose quotes. The page speaks in chips per hundred hands (`perHundred`); the
  rung-4 files are in chips per hand. A new chapter number or figure number
  is page order, because the contents rail and the captions are read top to
  bottom.

- **Learn and Play are two tools in the solver page's frame.** The approved
  look is `web/main-viz/src/solver.css`: the path over the tool, the grid or
  the table at left, filled action blocks and one panel at right. Their
  styles are `src/index.css`, every rule under `.tool`; the write-up's are
  `src/writeup.css`. No place on either page appears, goes or changes size as
  a hand moves on: an empty place keeps its room, and long lists scroll
  inside their panel.
- **Learn draws `solver-viz`'s model; it does not recompute it.** The hand,
  the ranges and the filters are `useMiniRange` in
  `../solver-viz/src/ui/useMiniRange.ts`, the one model `/explorer` uses too,
  read through `src/ui/learn/useSpot.ts`, which also keeps the last answer on
  screen until the next is ready. `src/spot.ts` holds Learn's words and small
  sums, `src/ui/learn/` its parts. Its stylesheet and components are its own:
  a change to a number is made in `solver-viz`, a change to the look is made
  here. Class names come from `web/main-viz/src/core/labels.ts`. A `solver-viz` or
  `main-viz` module reachable from here may import `react` and relative paths
  and nothing else, because Vercel builds this app before the sibling's
  packages are installed (`vite.config.ts` dedupes `react`;
  `tests/test_vercel_config.py` walks the import graph).
- The exports are fetched from `/explorer/mini*/` (`EXPORTS_BASE`), one copy
  on the site, so `npm run dev` here cannot load them: see Learn through
  `bash scripts/site/vercel_build.sh` + `uv run python scripts/site/serve_site.py`.
  Learn's view and strategy are the hash after the tab
  (`#learn/versus/deep-pi`, or `/learn#learn/versus/deep-pi`).
- **Play's rules are `src/play.ts`, its words are `src/table.ts`.** A card
  keeps its place through the draw: the new card lies where the thrown one was.
- Everything under `src/data/` is a copy of a committed file: `grades.json`
  and `answer_sheet.json` from `figures/rung3/` (`minidraw-analysis`
  regenerates them) and every rung-4 grade file plus the two sweep files
  under `rung4/`. The copies are refreshed by hand in the same change as a
  regeneration, and `tests/test_rung3_page_data.py` holds each byte for byte
  to its original.
- `public/deals/` is the pack written by `uv run minidraw-deals`: 600 deals
  in six chunks, each with the shipped strategy's mix at every node either
  player can reach, and `public/deals/index.json` recording the seed and the
  strategy's release, digest and grade. The strategy is the release
  `deal_pack.PACK_RELEASE` names in the catalogue
  (`src/drawmaha_solver/minidrawmaha/answer/releases.py`): rung 4's Deep CFR
  exact average from the ÷ √pot arm at iteration 200, the best graded one
  when it was packed (the ÷ pot arm has since graded lower at 10M hands and
  is not released).
  The manifest's `strategy` and `grade` blocks are the ones `/explorer`'s
  `index.json` opens with, and `PlayPanel` names the bot and quotes its grade
  through `solver-viz`'s `describeStrategy`, never from a number typed here;
  the Python tests hold the manifest's grade to the committed grades file. The
  page refuses a chunk whose deal count disagrees with the manifest, or a deal
  missing a node its grammar can reach. A re-export keeps the seed; the digest
  changes only when the strategy does.
- `src/minidraw.ts` transcribes only the pot-limit betting grammar, and
  `src/minidraw.test.ts` pins it against the same round-1 lines the Python
  suite pins. Everything else on the page is read from the pack or the data
  copies; nothing looks the strategy up.
- The pack holds both holes, so the bot's cards are readable in the network
  tab. That is accepted for a trainer and is not a bug to fix.
