---
title: The apps
description: Vite + TypeScript visualizers that draw solves exported from Python, transcribe only rules arithmetic, and share one copied chrome.
---

Six apps live under `web/`. Five are Vite + React + TypeScript, one per interactive surface; `main-viz`, the three main pages, is Vite + TypeScript with no framework. All take the same four commands:

```bash
cd web/<app>
npm install
npm test        # vitest
npm run dev     # local dev server
npm run build   # tsc -b && vite build, into dist/
```

## The apps never run CFR

No app reimplements CFR or anything else that touches the solver. Each one draws a solve that Python exported (`kuhn-analysis --json`, `leduc-analysis --json`, `minidraw-deals`, `minidraw-ranges`), or it POSTs a locked strategy to a local Python exploit server and draws the trace that comes back. The reason is the same one that keeps graders apart from solvers ([Exploitability](wiki:theory/exploitability)). A second copy of the reach-weighted tree walk is exactly the routine where a swapped weight converges, silently, to a wrong answer.

What an app may transcribe is **rules arithmetic**: payoffs, the betting grammar, the hand-ranking key. Each transcription has a `*.test.ts` that pins it against the same tables the Python suite pins, so a port that disagrees with Python fails a test.

## What each app serves

| App | Route | Draws | Data |
| --- | --- | --- | --- |
| `rung0-viz` | `/rung0` | regret matching learning rock-paper-scissors live | none needed; the 63-line ledger is small enough to port safely |
| `rung1-viz` | `/rung1` | Kuhn's twelve information sets converging, plus the Exploit tab | `kuhn-analysis --json`, copied into `src/data/`; Exploit posts to `kuhn-exploit-server` |
| `rung2-viz` | `/rung2` | one Leduc hand walked as ranges, station by station, a playable table, rows to lock and re-solve | `leduc-analysis --json`; `leduc-exploit-server` |
| `rung3-viz` | `/mini-drawmaha`, `/learn`, `/play`, `/rung3` | the research publication, the Learn range interface and the trainer | copies of `figures/rung3/` and `figures/rung4/` under `src/data/`; the deal pack under `public/deals/` |
| `main-viz` | `/`, `/solver`, `/research` | the homepage, the solver for one hand at a time, and the research page | the exports at `/explorer/mini*/`; `web/research-studies/content-map.js` |
| `solver-viz` | `/explorer` | the range explorer: mini-drawmaha exactly, full Drawmaha with an illustrative policy | three exports under `public/mini*/` written by `minidraw-ranges` |

### `rung3-viz`: one app, three views

The three read as three pages: no strip of tabs joins them on screen, and the top bar and the write-up's rail carry the links. Which one shows comes from the path (`/mini-drawmaha`, `/learn`, `/play`) or, at `/rung3`, from the hash. `parseLocation` in `src/learn.ts` reads it. `/research` opened the Research tab until 2026-12-23; it is `web/main-viz`'s research page now and no longer reaches this app.

- **Research**, the write-up "Mini-drawmaha, solved" at `/mini-drawmaha`, is a publication, not a dashboard: a head with the abstract beside the lead chart, three headline numbers computed from the data, a contents rail that follows the reader, nine chapters and Methods. Each figure has its finding, numbers and source beside it. Its numbers come from exactly three modules, `src/research.ts`, `src/deep.ts` and `src/reach.ts`, each with a vitest file that pins what the prose quotes.
- **Learn** reads `/explorer`'s mini-drawmaha model, *imported* from `../solver-viz/src/ui/useMiniRange.ts`, not copied, so the two cannot disagree about a spot. It draws that model in the solver page's layout: the path as chips, the grid, and a panel at right, with the inner and outer hand-class filters and range against range kept. `/explorer` draws the same model in one window.
- **Play** deals from the pack written by `uv run minidraw-deals`: 600 deals in six chunks, each carrying the shipped strategy's mix at every node either player can reach. The bot is the release `deal_pack.PACK_RELEASE` names, which is the Deep CFR exact average from the ÷ √pot arm at iteration 200.

:::warning
`rung3-viz` builds *before* `solver-viz` on Vercel, and the two install separately. So a `solver-viz` module reachable from `rung3-viz` may import only `react` and relative paths. `tests/test_vercel_config.py` walks the import graph and fails on anything else; `main-viz`, which has no React, may reach no package at all. Such an import would pass every local check (both apps installed) and then resolve to nothing on Vercel.
:::

Learn fetches its exports from `/explorer/mini*/`, the one copy on the site, so `npm run dev` inside `rung3-viz` cannot load them. To drive Learn, build the whole site and serve it ([Deploying](wiki:ops/deploy)).

### `main-viz`: the homepage, the solver, the research page

The three share one top bar and one set of tokens and have no framework.

- **The homepage** trains a small network in the visitor's browser on the tabular strategy's 5,460 opening answers and replays that run as the page scrolls. It is supervised training on finished answers, a demonstration and labelled as one: it is not CFR and not the repository's Deep CFR.
- **The solver** reads one hand of mini-drawmaha at a time from the exports `/explorer` serves. It imports the game's rules and the export reader from `solver-viz` rather than copying them.
- **The research page** draws `content-map.js`, which `scripts/site/make_research_map.py` writes.
- Old links are sent on by `src/old-links.ts`: `/solver#mini/…` and `/solver#full/…` to `/explorer`, `/research#ch-05` and `/research#learn/…` to `/mini-drawmaha`. `/research#<id>` opens that area or experiment.

### `solver-viz`: two games, not equally real

- **Mini-drawmaha is exact.** Three strategies sit behind one switch: the rung 3 tabular LCFR, and rung 4's Deep CFR at iteration 500 as Π (the policy net) and as the exact average. The three exports share their key tables and point walk byte for byte and differ only in the chunks, so switching changes the strategy under a spot while the line and the filters stay. The browser rebuilds the actor's range from the export, weighted by the actor's own action probabilities along the line.
- **Full Drawmaha is the interface built ahead of the network.** The range's composition (`src/engine/sample.ts`) is sampled and real. The **action mix is illustrative**, a smooth function of each hand's two equities in `src/engine/policy.ts`, and every view drawing it says so in its status line. When the network exists, that is the file that changes.

- **The page is one window.** From 1180 × 680 px up the whole tool is on screen and the page does not scroll: the hand so far and the deck at left, the grid in the centre with its row and column headers as the filter, and this spot's figures, the strength ribbon, the equity plane and the ledger all at once at right. `src/ui/fit/Shell.tsx` is that arrangement; `App.tsx` sets `body.rx-fit`, and the rules behind it in `src/index.css` lock the window. Nothing in a panel has a fixed height: the grid's rows share what the window leaves and drop each cell's action word when a row is shorter than a cell's three lines need, and the two drawings are told their panel's size. Under 1180 × 680 the same panels stack and the page scrolls. Learn draws the same model in its own layout, on a page that scrolls.
- **"It fits" is checked in a browser.** No unit test can hold a fact about layout, so after a change to the page's layout build and serve the site and run `node scripts/site/solver_fit_check.mjs`. It opens both games in headless Chrome at four window sizes and eleven states (the two sheets open among them) and fails if the page scrolls, a panel or an open sheet is missing or leaves the window, a panel cuts off its own content, or the grid switches between dense and not while nothing is pressed. `--sizes 1440x700,1440x760` checks other windows. It needs Node 22 or later and a Chrome, and no package.

The ports of the Python key, hand ranking, betting grammar and public tree (`src/mini/canonical.ts`, `ranking.ts`, `grammar.ts`, `points.ts`) are pinned to `src/mini/fixtures.json`. The Python exporter writes that file only when told (`--write-fixtures`). When the Python key or grammar changes, re-pin the fixtures on purpose and re-export every strategy. Never patch a port to agree with stale data.

## Four files are one file

Four files are copied, byte for byte, into every app: `src/theme.css`, `src/main.tsx`, `src/ui/site.tsx` (the top bar, page head, figures and footer) and `src/ui/site.test.tsx`. They are copied rather than extracted into a shared package on purpose. The apps deploy independently, and a workspace would buy about 300 lines at the cost of a build step.

The price is drift, and [`tests/test_shared_chrome.py`](repo:tests/test_shared_chrome.py) is what pays it. Edit rung 0's copy, `cp` it to the other four, and `cmp` them. Per-app styling goes in that app's own sheets, on top of the theme.

The three small games also share `web/rung0-viz/src/bench/`: the page's frame, the controls, the seats of a hand and the chart. Rungs 1 and 2 *import* it rather than copy it, so a change there changes all three pages.

## Adding a surface

A new app or page touches, in the same change:

1. `vercel.json`: a rewrite for its route.
2. `scripts/site/vercel_build.sh`: the `rungs` list for an app, or the page loop for a static page.
3. The `APPS` tuples in `tests/test_shared_chrome.py` and `tests/test_ui_standard.py`, or `PAGES` there and in `tests/test_cover_page.py` for a page.
4. If the nav names it: `NAV` and the `Surface` type in `site.tsx` (copied to all five apps), and `NAV` in the generator, then regenerate the pages.

`test_every_rung_the_build_script_emits_has_a_rewrite` exists because a surface added to the build but not to the rewrites builds fine and is then never served.

:::cards
- [The design standard](wiki:ops/design-standard) The tokens and motion rules every app's stylesheet is held to.
- [Releases](wiki:ops/releases) Where the strategies the apps ship come from.
:::
