#!/usr/bin/env bash
# Vercel buildCommand entrypoint (vercel.json) — kept in a script because
# Vercel caps buildCommand at 256 characters.
# Lays the three main pages (web/main-viz: the homepage, the solver, the
# research page) at the root of public/, builds each rung's visualizer into
# public/<rung> and the range explorer into public/explorer, copies the woff2
# files the site self-hosts at /fonts, and lays the static pages (web/cover)
# beside the main ones.
#
# None of that output is reachable unless vercel.json also pins
# `"framework": null`. The repo root has a pyproject.toml, so Vercel otherwise
# auto-detects the "python" preset, and a backend-framework project appends a
# `/(.*) -> /python` catch-all that hands every path to a serverless function
# that no longer exists — the visualizers, the fonts and the pages build
# fine and then never get served.
set -euo pipefail

rungs=(rung0 rung1 rung2 rung3)

for app in "${rungs[@]}" solver main; do
  (cd "web/$app-viz" && npm ci && npm run build)
done

rm -rf public
mkdir -p public/fonts

# index.html, solver.html, research.html and their bundles under main/.
cp -r web/main-viz/dist/. public/
for rung in "${rungs[@]}"; do
  cp -r "web/$rung-viz/dist" "public/$rung"
done
# The range explorer. The strategies it carries (explorer/mini*/) are the one
# copy on the site: the solver page and the rung-3 app's Learn and Play fetch
# them from here.
cp -r web/solver-viz/dist public/explorer

# The hero studies: a static page and its clips, served at /hero.
cp -r web/hero-studies public/hero

# The research map's two drawings: plain files with no build step, a.html and
# b.html, with index.html at /research-studies setting them side by side. They
# link the theme and the fonts copied below.
cp -r web/research-studies public/research-studies

# The site's two voices, Onest (400, 500, 600) and DM Mono (400, 500), out of
# the @fontsource packages every app bundles; any app's copy serves the site.
# The static pages read them through /fonts.css. The symbols neither has (the
# suits, arrows, Greek) are a small subset of Noto Sans Math, kept in the repo
# and declared by the theme for every surface. The licences go beside the files.
#
# IBM Plex Mono and Instrument Serif are not voices of the site: the archived
# Cover and the hero studies at /hero load them, and rung 0 keeps the two
# packages for that reason.
fontsource=web/rung0-viz/node_modules/@fontsource
copy_font() {
  cp "$fontsource/$1/files/$1-latin-$2-normal.woff2" public/fonts/
}
for weight in 400 500 600; do copy_font onest "$weight"; done
for weight in 400 500; do copy_font dm-mono "$weight"; done
cp web/main-viz/src/fonts/{NotoSansMath-symbols,Signature}.woff2 web/main-viz/src/fonts/*-OFL.txt public/fonts/
for weight in 400 600; do copy_font ibm-plex-mono "$weight"; done
copy_font instrument-serif 400

# The static pages are plain HTML written in the repo (web/cover/README.md):
# Rules, Benchmarks, Releases, the wiki and the Cover. There is nothing to build;
# they are copied as-is to the root of public/ and rewritten to their files.
# They share the apps' theme rather than inlining a copy: the same theme.css
# the five apps carry is served at /theme.css, and the @font-face rules for the
# files above at /fonts.css.
cp web/rung0-viz/src/theme.css public/theme.css
cp web/cover/fonts.css public/fonts.css
# The tab icon every page and app links as /favicon.svg.
cp web/cover/favicon.svg public/favicon.svg
for page in rules benchmarks releases wiki cover; do
  cp "web/cover/$page.html" "public/$page.html"
done
# The scripts that draw those pages' moving figures: plain ES modules, no build step.
find web/cover -name '*.js' -exec cp {} public/ \;

# The wiki's figures: every PNG under figures/, served at /figures/ for the
# pages of docs/wiki/ that show one. The JSON beside them stays in the repo.
(cd figures && find . -name '*.png') | while read -r png; do
  mkdir -p "public/figures/$(dirname "$png")"
  cp "figures/$png" "public/figures/$png"
done
