# `main-viz/` — the homepage, the solver and the research page

Three HTML pages, plain TypeScript, no framework and no runtime dependency:
`index.html` at `/`, `solver.html` at `/solver`, `research.html` at
`/research`. The build puts them at the root of the site, their bundles
under `main/`. `npm install`, `npm test` (vitest), `npm run dev`,
`npm run build`.

- `src/core/` — what the pages know and do not draw: the hand on screen
  (`hand.ts`, `session.ts`), a spot's numbers (`analyse.ts`, `lookup.ts`),
  the strategies (`strategy.ts`), the address (`url.ts`) and the research
  content (`research.ts`).
- `src/motion/` — the homepage's figure (`figure.ts`), the scroll story it
  and the captions follow (`story.ts`), when it may draw (`frames.ts`), the
  network it trains (`net.ts`, `train.worker.ts`, `run.ts`, `examples.ts`),
  and the small motion every page shares (`micro.ts`, `micro.css`).
- `src/solver/`, `src/research/` — the parts of those two pages.
- `src/chrome.css` — the top bar and footer in this app's tokens. The markup
  is written in each HTML file.

## Rules

- **Nothing is copied that the repo already holds.** The rules of the mini
  game and the reader of its exports are imported from
  `../solver-viz/src/mini/` and `../solver-viz/src/ui/MiniScore.tsx`; those
  modules may import no package, because each app is built with its own
  `node_modules` alone (`tests/test_vercel_config.py` walks the imports).
  The research content is `../research-studies/content-map.js`, read at
  build time.
- **One copy of the strategies on the site.** The pages fetch them from
  `/explorer/mini*/`, where the range explorer serves them. `npm run dev`
  answers that address from `../solver-viz/public/` (`build/plugins.ts`), so
  every page works without building the site.
- **No number is typed without a pin.** Grades come from the manifests and
  the research content; the few figures written in the HTML are held to
  their source by `src/core/checklist.test.ts` and
  `tests/test_main_pages.py`.
- **The homepage's network is a demonstration and says so.** It is supervised
  training on the finished table's opening answers, small enough to run in
  the visitor's browser; it is not CFR and not the repository's Deep CFR. The
  sentences that say this (the eyebrow, the meter, the last caption) stay.
- **The solver page is one window at 1440 × 900**: nothing scrolls the page
  and there is no footer. Full Drawmaha and range against range are the range
  explorer's, one link away.
- **Old addresses keep working** (`src/old-links.ts`). `/solver#mini/…` and
  `/solver#full/…` were the explorer's and go to `/explorer`;
  `/research#ch-05`, `#play` and `#learn/…` were the write-up app's and go to
  `/mini-drawmaha`; `/research#<area or experiment>` was the research map's
  and opens the same thing here.
- **The top bar and footer are the apps'** (`web/rung0-viz/src/ui/site.tsx`), word
  for word; `tests/test_main_pages.py` compares them. The solver has the bar
  only.
- **Reduced motion ends in the same state without the movement**: the figure
  stands still and the scroll still sets its moment, also when the setting is
  switched while the page is open (`src/motion/frames.ts`).
- **The homepage never describes a figure that is not there.** With script
  off, the strategy files unreachable, no Worker or a Worker that crashes,
  the figure removes itself and the page collapses to its opening words and
  the grades (`.no-figure` in `home.css`). A sentence true only while the
  demonstration runs is marked `when-on`, its stand-in `when-off`.
- **Every caption stays in the page for the keyboard and screen readers.**
  The ones off stage are faded, never `visibility: hidden`; focus landing in
  one scrolls to its step.

## The homepage's figure

Four real cards, two hidden layers of 36 units and BET / CHECK. What is
measured and what is drawing:

- The network has 2,522 parameters and trains 12,000 steps of 64 hands on
  the 5,460 openings, in a worker, in a second or two; about 240 moments are
  recorded and the scroll replays them. The seed is fixed, so every visitor
  sees the same run.
- A grain's route follows a card's two strongest lines into units that are
  on, and the share of grains at BET is the network's bet frequency. Keeping
  two lines, and favouring them by the fourth power of the weight, is
  drawing. Blue grains are the hand's own error sent back; their number is
  the size of the miss.
- A grain that is 30% down its last leg keeps its answer. If the network's
  answer moves away from it, it fades instead of landing, so nothing lands
  that the printed number denies.
- One even speed, no jumps, one fixed projection. To change the feel, change
  the named constants at the top of `figure.ts`.

The scroll tells six steps (`story.ts`): the trained network, step 0, the
gradient, learning, trained, and the real strategies' grades. Each has a rest
in its middle where only the flow moves, and one caption. The scroll chooses
the step and the story plays there in about a second (`stepFor`, `FOLLOW`), so
it never stops between two. Between rests the
old caption leaves as the next follows it in, a whole caption apart: there is
always one to read and two never touch. What a step shows
of the network is emphasis and is drawing, never a change to a route, a count
or the printed answer:

- no weight line is drawn while the network is untrained (a scatter has no
  route), and no correction before the gradient step;
- at the gradient step the falling grains are dimmed so the blue ones, and
  the blue hairlines they travel, are what is seen;
- once trained, a strand carrying under a tenth of the grains is quietened,
  so the few that carry the answer stand alone;
- at the grades the whole drawing fades back, since they are not its grades.

The figure at the head of `/research` (`src/research/head.ts`) borrows this
one's grains: the same sizes, one even speed in px, a soft spread to either
side of a link and the same slow sway. Its sheets are under half the size of
the home's planes, so their lines are finer.

## Checks in a browser

With the built site served (`scripts/site/serve_site.py`), from the repo
root:

- `node scripts/site/main_pages_check.mjs` opens the three pages: a clean
  console, no failed request, the solver's one window, two spots' numbers,
  old and new deep links, a phone's width.
- `node scripts/site/home_landing_check.mjs` counts what lands in the figure
  against the number it prints.
- `node scripts/site/home_story_check.mjs` scrolls the homepage's six steps
  (always a caption to read, a rest in each), tabs to "Open the research",
  switches reduced motion on and off, and loads the page with the strategy
  files blocked, with no Worker, with a Worker that crashes and with no
  script.

## Fonts

`src/fonts/`: Onest (variable) and DM Mono 400 and 500, Latin subsets from
Fontsource; two one-glyph files for the č of a cited name; and 25 symbols
cut from Noto Sans Math (suits, arrows, Greek), which the whole site shares
through `scripts/site/vercel_build.sh`. `Signature.woff2` is the top bar's
byline: Poiret One cut down to the capitals of "ALEC ONDO" and
renamed, so nobody takes the cut file for the whole face. All are under the SIL Open Font
License 1.1, each licence beside its files. Neither text face has suits or
`→`; a new symbol has to be in the subset or it falls back to a system face.
