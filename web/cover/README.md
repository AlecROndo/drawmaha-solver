# The static pages

Five plain HTML files served at the root of the site, beside the three pages
of `web/main-viz` (the homepage, the solver, the research page). Four are
written by a generator in this repo; the fifth is the old front page, kept as
an archive:

| File | Route | What it is |
|---|---|---|
| `rules.html` | `/rules` | the rules of Drawmaha: one holding scored by both rules (a moving figure), a hand in six stations, why the game is unsolved |
| `benchmarks.html` | `/benchmarks` | the four graded games on one page: the games as four planes (a moving figure), the results table, then each game's chart with its numbers beside it and a link to its live demo |
| `releases.html` | `/releases` | every released strategy with its grade and the pages that ship it; its tag, file, grade source and export command are behind the row's "File +" |
| `wiki.html` | `/wiki` | the wiki: `docs/wiki/` rendered by `scripts/site/wiki.py` — tabs, groups and pages for a new reader; `docs/wiki/README.md` is its authoring guide |
| `cover.html` | `/cover` | the original front page, archived with its own inlined chrome; unlinked from the nav and not regenerated |

## Written by a generator, never by hand

`rules.html`, `benchmarks.html`, `releases.html` and `wiki.html` are the
output of `scripts/site/make_static_pages.py`, and each names it in a comment
above its `<head>`. To change a page, change the generator and run

```bash
uv run python scripts/site/make_static_pages.py
```

The generator needs only the standard library. Every number on the pages is
read from a committed file: the README's results and Kuhn tables, the grades
under `figures/rung3/` and `figures/rung4/`, the Kuhn and Leduc solves the
live demos draw, and the release catalogue in
`src/drawmaha_solver/minidrawmaha/answer/releases.py`, read with `ast`. The
release tags' publication dates have no committed home and are set, with
their source, in the generator. Rerun it
whenever any of those files changes; `tests/test_cover_page.py` renders the
pages in memory and fails if a committed page differs.

`cover.html` is the exception: it is an archive, edited by hand if at all.
It is served as-is and loads the fonts of the old front page, which the
build no longer ships, so `/cover` renders in fallback faces by design; the
font check in `tests/test_cover_page.py` reads `fonts.css` alone and does not
hold the archive to it.

## What a page loads

- `/fonts.css` — `fonts.css` in this directory: the `@font-face` rules for the
  five woff2 files `scripts/site/vercel_build.sh` copies to `/fonts/` out of
  rung 0's `@fontsource` packages (Onest 400, 500, 600 and DM Mono 400, 500).
  The suits, arrows and Greek neither has are declared by the theme, from a
  small Noto Sans Math subset kept in the repo. A page never names a font
  file itself.
- `/theme.css` — the apps' theme, `web/rung0-viz/src/theme.css`, copied by the
  build. The top bar, the footer, buttons, figures, hairline tables and the
  contents rail are styled there; each page adds one inline `<style>` of page
  layout and chart classes on top.
- on Rules and Benchmarks, one module: `/rules-figure.js` or
  `/benchmarks-figure.js` (both use `/strands.js`). The generator writes the
  words, cards and numbers as plain markup; the module lays them out and draws
  the strands. If it does not load, the plain markup shows.
- on every page, `/drift.js`: the strand in the top bar, from the byline to
  the current item (it also uses `/strands.js`), and on Releases and the wiki
  one faint plane in a clear margin (`.drift-layer`). If it does not load,
  the bar is the same bar without it.

The wiki has two controls of its own, written by `scripts/site/wiki.py`. "Find a
page", at the right end of the tabs, searches each page's title, description,
tab and headings (not its body); arrows move, Enter opens, Escape closes, and
`scripts/site/main_pages_check.mjs` drives it. On a phone the page list and "On
this page" each fold under a button. Without a script the field is hidden and
both lists are open.

A chart is drawn twice in the page, 760 px wide and 350 px for a phone, and the
sheet shows one. The numbers beside a chart are its last checkpoint; a script
prints another as a reader points at the chart or uses the arrow keys. The draw-in
(`.c-draw`) hides lines only behind a class the script adds, so a chart is
complete with no script and in print.

The top bar and the footer are the markup `site.tsx` renders in the apps,
written out as HTML with the same classes, with `aria-current="page"` on the
current nav item. Nothing is fetched from another host; the only outside
links are to the repository on GitHub.

Two addresses are both called research, and a link picks one. `/research`
is the Research section, the page the top bar's Research item opens
(`web/main-viz/research.html`). `/mini-drawmaha` is one
document, the write-up "Mini-drawmaha, solved" in the rung-3 app, which had
`/research` until 2026-12-23. A link named for the write-up, or into one of
its chapters (`#ch-05`), goes to `/mini-drawmaha`; "Read the research" on
the Rules page goes to `/research`, and a fragment on that link names a
research area or an experiment.

## What the tests hold

`tests/test_cover_page.py`: every link reaches a route `vercel.json` serves
(or the repository), every anchor into a page lands on an id it has, a link
named for the write-up or into one of its chapters goes to `/mini-drawmaha`
and a fragment on `/research` names an area or an experiment, nothing
loads from another host, `fonts.css` declares exactly what the build copies for
the site, each page loads the theme and the fonts, no live source names the
old chrome, every
inline script parses, no page says "rung", "ladder" or "climb" in its copy
(the method's words stay in the README), and the four pages are byte for byte
what the generator writes. `tests/test_ui_standard.py` reads each page's
inline style together with the linked theme and holds it to `web/DESIGN.md`.
`node --test web/cover/figures.test.mjs` holds the two moving figures: where
their strands go and when their clock runs.

## Checking them locally

The real thing is the build (`bash scripts/site/vercel_build.sh`, then
`uv run python scripts/site/serve_site.py`, at `http://localhost:4321`), but
it runs six `npm ci` builds first. To look at just these pages, mimic
`public/` in a temp dir and serve it:

```bash
tmp=$(mktemp -d); mkdir "$tmp/fonts"
cp web/cover/{rules,benchmarks,releases,wiki,cover}.html web/cover/*.js web/cover/fonts.css web/cover/favicon.svg "$tmp/"
cp web/rung0-viz/src/theme.css "$tmp/theme.css"
f=web/rung0-viz/node_modules/@fontsource   # after `npm install` in web/rung0-viz
for w in 400 500 600; do cp $f/onest/files/onest-latin-$w-normal.woff2 "$tmp/fonts/"; done
for w in 400 500; do cp $f/dm-mono/files/dm-mono-latin-$w-normal.woff2 "$tmp/fonts/"; done
cp web/main-viz/src/fonts/{NotoSansMath-symbols,Signature}.woff2 "$tmp/fonts/"
(cd "$tmp" && python3 -m http.server 8790)
```

Then open `http://127.0.0.1:8790/rules.html` and the others by file name. The
extensionless routes (`/rules`, `/benchmarks`, `/releases`) and the apps they link to are Vercel's rewrites and will not resolve under
`http.server`. What to look for: an empty console, every `/fonts/` request a
200, and no request leaving the host.
