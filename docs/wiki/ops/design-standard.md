---
title: The design standard
description: White, ink and one blue accent; actions in their own colours; two type voices; motion read from three tokens; and a test that enforces the mechanical half on every stylesheet.
---

[`web/DESIGN.md`](repo:web/DESIGN.md) is the UI standard, and it is enforced. Every surface is held to it: the static pages, the five React apps, and `main-viz` (the homepage, the solver, the research page). The standard treats taste the way Emil Kowalski describes design engineering, as a set of decisions made the same way every time. Most of them nobody consciously notices, and together they make software feel right.

The standard has two halves. The **mechanical half** (which curve, how long, what a press does, what reduced motion keeps) is checked by [`tests/test_ui_standard.py`](repo:tests/test_ui_standard.py) on the static pages and the five React apps; `main-viz`'s own sheets are held to it by review. The **judgement half** is a review table at the end of `DESIGN.md`. Before you touch a stylesheet, a `<style>` block or a component's classes, read `DESIGN.md`. Afterwards, run:

```bash
uv run pytest tests/test_ui_standard.py tests/test_shared_chrome.py tests/test_cover_page.py
```

## The visual system in six decisions

| Decision | What the theme declares |
| --- | --- |
| **White, ink, one accent** | `--paper` `#ffffff` is the page and `--ink` `#10141a` the text. `--accent` `#2456d6` is blue and the *only* accent: a link, the focus ring, the place you are, the series a chart points at |
| **Semantic chart and action tokens** | `--series-1/2/3/4` are ink, accent, muted ink and the draw blue, a dash where two lines share an ink, and a direct label at the end of every line. An action is never the accent: `--act-bet` `#cb4527` red, `--act-call` and `--act-check` `#0f7f72` green, `--act-fold` `#2b3550` slate |
| **Two voices** | Onest (`--sans`) for words, headings and large numbers, with tabular numerals; DM Mono (`--mono`) for labels in small capitals, chart ticks, code and the figures in a table. No serif |
| **One scale** | a reading page's title 56, its section titles 36, then 24 and 17; lede 17, prose 15, captions 13, labels 12; a big number 44. The theme's own `h1` and `h2` are 36 and 24, which the range explorer keeps |
| **One frame** | the window's width inside a 48 px gutter that grows once the content passes 1760 px. A page with a contents rail gives it 212 px and a 32 px gap, so text starts at the same place on Research, Benchmarks, the write-up and this wiki. Prose is 640 px wide at most and a chart 760. The range explorer at `/explorer` is a tool worked in, not a page read down: from 1180 × 680 px up it takes exactly the window's height and does not scroll |
| **Hairlines, not boxes** | every container is a top or bottom hairline, never a shadowed box; corners are 2 px on cells and cards, 3 px on buttons and panels |

Playing cards follow one drawing too, the theme's `.cardface`: a flat white face on a hairline, the rank over its suit. Spades and clubs wear ink, hearts and diamonds a wine (`--suit-red`) kept apart from the bet red. A surface sets only the card's width, `--w`.

## Three page shapes, and no fourth

| Shape | What the first screen holds | Pages |
| --- | --- | --- |
| **Head and figure** | words at left, one figure in the rest | Research, Rules, Benchmarks, the write-up at `/mini-drawmaha`, `/rung0` |
| **Tool** | one line of introduction, the path as a row of chips, the work at left and a bordered panel at right | the solver, Learn, Play |
| **Headline and stage** | a headline with its lede and mode switch, a rule, then big numbers beside the interactive stage | `/rung1`, `/rung2` |

Releases and this wiki are reading pages with no figure: one is a list of rows, the other an article between two rails.

## One way to draw a chart

- **Axes** are an L of two hairlines with a small cross at each far end, and two or three ticks each. There is no frame, no fill and no shadow.
- **The title line** names the measure and its unit, then says which way is better when there is a better way ("lower is better ↓"), and "log" when an axis is.
- **Lines** are 1.5 px: ink for the subject, a muted dash for the control, the accent for a second subject. Each line carries its name and last value at its end, so there is no legend.
- **A chart's numbers stand beside it.** Pointing at a checkpoint or stepping to it with the arrow keys can print more; it never replaces a number the page should show.

The moving figures on the homepage, Rules, Benchmarks, `/rung0` and `/rung1` share one material: hairline planes, thin strands and fine grains of ink. A count of grains stands for something (a share, a number of rounds), and a strand with nothing behind it is not drawn.

:::note
The tokens of the two looks before this one (`--yellow`, `--pink`, `--serif` and the rest of `RETIRED_TOKENS`) are retired, and `test_retired_tokens_are_gone` keeps them out of every sheet but the archived Cover's.
:::

## Motion reads three tokens

```css
--ease-out: cubic-bezier(0.23, 1, 0.32, 1);     /* anything entering or settling */
--ease-in-out: cubic-bezier(0.77, 0, 0.175, 1); /* a thing that moves while on screen */
--t-press: 120ms;                               /* the press */
```

The built-in keywords are too weak to read as intended. `ease` is kept for exactly one job: a colour, background or border changing under the pointer, at 150 ms. `ease-in` is never used. It delays the first frame of movement, which is the frame the user is watching, so 300 ms of `ease-in` feels slower than 300 ms of `ease-out`.

Before animating anything, decide in this order:

1. **How often will the user see it?** A keyboard action, or a bar that updates a thousand times a second, never animates; the number printed beside it would disagree with the bar. A hover gets 150 ms of colour. A sheet opening is occasional and gets the full treatment.
2. **What is it for?** Press feedback, state, spatial consistency, or preventing a jarring swap. "It looks cool" is not a purpose for anything seen more than once.
3. **Which curve?** Entering or settling uses `--ease-out`. Moving while on screen uses `--ease-in-out`. Colour under the pointer uses `ease`. Constant motion uses `linear`.
4. **How long?** A press is 120 ms, hover colour 150 ms, a popover or sheet 150–250 ms. Nothing in the chrome runs over 300 ms per declaration, delays included. Exits are faster than entrances.

## What the test enforces

| Rule | Example on the site |
| --- | --- |
| everything pressable moves one pixel down over 120 ms on `:active` | `.btn`, `.navbtn`, `.view`, `.seg button`, `.radios label`, `.rail a`, and the solver's cells, grid headers, keys and deck cards (`PRESSABLES` in the test) |
| a disabled control does not answer a press | `.btn:active:not(:disabled)` |
| no `transition: all`, no `ease-in`, no hard-coded curve in the chrome | a dealt card fades in over `220ms var(--ease-out)` |
| only `transform` and `opacity` animate in the chrome | a bar that moves uses `transform: scaleX()`, never `width` |
| nothing in the chrome moves on load | the page fades in once, 260 ms, opacity only; a figure may move, because it is content and not chrome: the homepage's network trains as the page scrolls (`scripts/site/home_landing_check.mjs` checks it in a browser), and the figures on Rules and Benchmarks run their grains |
| a hover that moves something is gated on a real pointer | inside `@media (hover: hover) and (pointer: fine)`, because touch fires hover on tap and never un-fires it |
| reduced motion means fewer and gentler, not none, named by selector | the theme quiets `.btn:active:not(:disabled)`, not bare `.btn:active`, because `:not()` adds specificity |

A motion that explains rather than decorates can be exempted. `EXPLANATORY` in the test lists each such selector with its reason: today `.c-draw` (a chart drawing its lines once, 700 ms) and the archived Cover's three. `test_every_allowlisted_selector_names_a_rule_that_moves` fails on an entry that exempts nothing, so a stale exemption cannot hide the next real one.

## Reviewing UI

A UI review in this repo is a single markdown table with `Before | After | Why` columns, one row per finding:

| Before | After | Why |
| --- | --- | --- |
| `transition: all 300ms` | `transition: transform var(--t-press) var(--ease-out)` | name the property; `all` animates things you did not mean |
| `.foo:hover { }` and no `:active` | add `.foo:active { transform: translateY(1px) }` | a press has to be heard |

Review a change the next day, at 4× slow motion in the DevTools Animations panel, and on a phone over the LAN.

:::details Where the CSS lives
- **The theme** (tokens, top bar, page head, buttons, figures, hairline tables, `.views`, `.seg`, `.radios`, `.stats`, `.rail`, footer): `web/rung0-viz/src/theme.css` and its four byte-identical copies. Edit rung 0's and `cp` it across.
- **What the three small games share**: `web/rung0-viz/src/bench/bench.css`, imported by rungs 1 and 2.
- **Each app's own figures and layout**: `web/<app>/src/index.css` and the sheets beside its figures, on top of the theme.
- **The homepage, the solver and the research page**: `web/main-viz/src/`, the theme's values under that app's own names.
- **The generated pages**: one inline `<style>` each, written by `scripts/site/make_static_pages.py`. Change the generator, never the HTML.
- **The archived Cover**: its old chrome inlined, minified, one rule per line.
:::
