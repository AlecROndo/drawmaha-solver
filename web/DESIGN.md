# The UI standard for drawmaha.app

Every page of the site is held to this document: the static pages (Rules,
Benchmarks, Releases, the wiki and the archived Cover), the five React apps
(the three benchmark apps, the write-up with Learn and Play, the range
explorer) and `web/main-viz` (the homepage, the solver, the research page).
It is the design engineering stance in Emil Kowalski's sense: taste is a set
of decisions made the same way every time, most of which nobody consciously
notices, and which compound into software that feels right. The visual system
comes first; the rest is about how things move, how they answer a press, and
how that is kept true. The paper theme this one replaced is kept, dated, in
`docs/superpowers/specs/2026-10-29-paper-lab-site-design.md`.

`tests/test_ui_standard.py` enforces the mechanical half of it on the five
React apps and the static pages; `web/main-viz`'s own sheets are held to it by
review. The judgement half is the review table at the end.

## The visual system

The theme (`web/rung0-viz/src/theme.css`) declares the colours, the voices
and the chrome; each page's own sheet sets its frame and its headline.

- **White, ink and one accent.** `--paper` `#ffffff` is the page;
  `--paper-2` / `--paper-3` are recessed cells, bar tracks and code;
  `--rule` / `--rule-2` are hairlines and control borders. `--ink` `#10141a`
  is text and the primary series, `--ink-2` / `--ink-3` secondary text and
  muted series. `--accent` `#2456d6` is blue and the only accent: a link,
  the focus ring, the place you are (the bar's current page, a tab), and the
  series a chart points at. The current contents item is ink with a dot.
- **An action has its own colour, and it is never the accent.** `--act-bet`
  `#cb4527` red is a bet or a raise, `--act-call` `#0f7f72` green is a call,
  `--act-check` is the same green, `--act-fold` `#2b3550` is slate. Check and
  call can share an ink because they are never both on offer at one spot;
  fold has its own because it stands beside call. The draw has a pair:
  `--act-draw` `#007ab0` throws a card, `--act-pat` `#5a2410` stands pat. An
  error is set in the bet red; nothing else borrows these.
- **One chart language.** Two hairline axes in an L with a small cross at
  each far end, two or three ticks, no box and no legend. The title line is
  mono: the measure and its unit in ink, then which way is better ("lower is
  better ↓") and the scale. A line's role sets its ink: the subject is
  `--series-1` ink, the control `--series-3` muted and dashed, a second subject
  `--series-2` accent, a third `--series-4` draw blue, dotted. Each ends in its
  name and last value; the pointer or the arrow keys read any other point. The
  words stand beside a chart. `bench/LineChart.tsx` (rungs 0 and 1), rung 3's
  `ui/Plot.tsx`, main-viz's `research/chart.ts` and the generator draw it.
- **Every ink reads.** Text has at least 4.5:1 on the ground it is set on.
  An action's name on a cell tinted with that action is mixed a quarter
  toward ink to keep it (`.cell .dom`).
- **Two voices, no serif.** Onest (`--sans`) sets words, headings and large
  numbers. Its tabular figures leave a gap beside every 1, so they are for
  columns that line up and for a readout that changes while it is watched;
  a lone number, a heading and prose are set normally. DM Mono (`--mono`) sets labels, chart
  ticks, code and the figures in a table. A label is `--t-label` in capitals
  at `--track-label`: the eyebrow, a figure's number, a table's head, a
  button, the top bar. Capitals are for a label of a few words, never a
  sentence. The suits, arrows and Greek neither family has come from a
  25-glyph subset of Noto Sans Math the theme declares itself. One exception,
  used once: the byline's name is in `Signature`, Poiret One cut down to the
  capitals of "ALEC ONDO". Nothing else is set in it.
- **The scale.** `h1` 56, `h2` 36, `h3` 17, a big number 44, all Onest 600
  and set tight; lede 17, body 15, captions 13, mono 12 or 13, labels 12. On a
  phone `h1` is 34 to 36 and `h2` 26 to 28. A headline's second line is
  `--faint` `#8a94a3`, for large type only. A tool opens on one line of
  introduction instead. The theme's own 36 / 24 is what the range explorer
  and the research map keep.
- **The chrome.** The top bar is a 56 px sticky line across the window: the
  wordmark `drawmaha` at left with the byline "made by Alec Ondo" beside it
  (`.signed`, not a link), the six sections at right in mono capitals, a
  blue rule under the current one, and no button. On a phone it is two rows
  and does not stick, the byline at the right end of the first; under 960 px
  "made by" goes and the name stays. From the byline to the current item runs the bar's
  strand: one hairline with fine grains drifting along it
  (`web/cover/drift.js`), the homepage figure's material on every page, so
  that the solver or the wiki is seen at once to be the same site. It is out
  of the flow and takes no press; on the homepage, which has no current
  item, it fades out on the way. The footer is small and
  quiet: a sentence, three columns of links, one mono line. There is no
  logo; the tab icon is
  the wordmark's first letter over that blue rule (`web/cover/favicon.svg`).
- **One rail.** Research, Benchmarks, the write-up and the wiki keep their
  contents in the same place: 212 px at left, 32 px from the page, the names
  in one column with an ink dot beside the current one. No counts, no
  summaries.
- **The frame.** A page runs the window's width inside 48 px of padding
  (`--gutter`) and stops at 1760 px of content. Prose stops at 640 px and a
  chart at about 760, with its words beside it. The homepage has its own frame
  and its words grow on a large screen.
- **Three page shapes.** A headline beside its figure, then sections
  (Research, Rules, Benchmarks, the write-up, `/rung0`); a tool, the path as
  chips over the work and a bordered panel at right (the solver, Learn, Play);
  a headline band over a stage, its numbers in a 250 px column (`/rung1`,
  `/rung2`). Releases and the wiki are plain reading pages.
- **One page is an application.** The range explorer at `/explorer` is a tool
  a reader works in, not a page they read down, so it alone leaves the
  frame: from 1180 × 680 px up it takes the window's full width and exactly
  its height, the page head is one bar of controls, the footer is its last
  line, and nothing is reached by scrolling the page
  (`web/solver-viz/AGENTS.md`). It keeps everything else on this list: white
  and ink, hairlines for containers, the action triplet, the two voices.
- **The hairline rule.** A section, a figure or a table is set off by a top
  or bottom hairline, never by a box with a shadow. The exception is a tool's
  side panel, a 1 px border on white. Corners are `--r-1` 2 px (cells, cards,
  swatches) and `--r-2` 3 px (buttons, fields, panels). A dot is the only
  thing that is round.
- **One card.** Every playing card on the site is the theme's `.cardface`: a
  flat white face on a hairline, the rank over its suit, both in the suit's
  ink. Spades and clubs wear ink, hearts and diamonds `--suit-red` `#8a1748`,
  a wine kept apart from the bet red so a card never reads as an action. A
  ten is `T`, one character like every other rank. A surface sets only `--w`
  (60 px at a table, 28 in the coach); Kuhn and Leduc, games of ranks
  without suits, set `.letter` and show the rank alone, larger. Face down is
  a fine hatch, not yet dealt a dashed outline. The rank is the card's own
  `<b>` and the suit its own `<i>`, direct children: every rank or suit rule
  is `card > b` / `card > i`, so an element a surface nests inside a card for
  its own purpose (the explorer's deck tile and its bar) is never drawn as a
  suit; `test_a_card_reaches_only_its_own_rank_and_pip` holds it.

## Where the CSS lives

| Surface | File | Notes |
| --- | --- | --- |
| The theme: tokens, top bar, page head, buttons, figures, hairline tables, `.views`, `.seg`, `.radios`, `.stats`, `.rail`, footer | `web/rung0-viz/src/theme.css` and its four copies in the other apps | Byte-identical in all five apps; edit rung 0's and `cp` across (`tests/test_shared_chrome.py`) |
| What the three small games share: the frame, the headline band, the stage, the slider, big numbers, action blocks, the seats of a hand, the chart | `web/rung0-viz/src/bench/bench.css` | Beside its components in `bench/`; rungs 1 and 2 import both from rung 0 |
| Each app's own figures and layout | `web/<app>/src/index.css`, and a figure's own sheet beside it (`Simplex.css`, `GameTree.css`, the write-up's `writeup.css`) | On top of the theme; reads its tokens |
| The homepage, the solver, the research page | `web/main-viz/src/`: `tokens.css`, `chrome.css`, `motion/`, one sheet per page | Its own names for the theme's values; not a copy of the theme |
| The four generated pages | `web/cover/{rules,benchmarks,releases,wiki}.html` | Link `/theme.css` (the build copies the theme there) and `/fonts.css`; each carries one inline `<style>` of its own layout and chart classes. Written by `scripts/site/make_static_pages.py`; `web/cover/README.md` describes them |
| The archived Cover | `web/cover/cover.html` | Inlines the old chrome, minified, one rule per line; edited by hand if at all |

A chrome rule therefore lands in one place, the theme, and is copied four
times; the pages pick it up through the link. The motion tokens below are
declared in the theme's `:root`, and the test holds their values. The archived
Cover declares its own, with the 160 ms press of its day.

## The motion tokens

```css
--ease-out: cubic-bezier(0.23, 1, 0.32, 1);     /* anything entering or settling */
--ease-in-out: cubic-bezier(0.77, 0, 0.175, 1); /* a thing that moves while on screen */
--t-press: 120ms;                               /* the press */
--t-page: 460ms;                                /* a page change: the new page coming up, the rule gliding */
--t-page-out: 280ms;                            /* the old page letting go */
```

The built-in keywords are too weak to read as intended. `ease` (the
keyword) is kept for exactly one job: a colour, background or border
changing under the pointer, at 150 ms. `ease-in` is never used: it delays
the first frame of movement, which is the frame the user is watching, so the
same 300 ms feels slower than 300 ms of `ease-out`. `linear` is for constant
motion only.

A figure may own a curve when the curve is what the figure says; it is then
allowlisted by name in the test, which finds none on the live site today.
Chrome never does.

## Decide in this order before animating anything

1. **How often will the user see it?** A keyboard action (rung 0's Space to
   run, → to step) or a bar that updates a thousand times a second never
   animates; the number printed beside it would disagree with the bar. A
   hover sees 150 ms of colour. Opening a sheet is occasional and gets the
   full treatment. A chart draws its lines once, in 700 ms.
2. **What is it for?** Press feedback, state indication, spatial consistency
   (the explorer's panes open from under the mix bar), or preventing a jarring swap. "It looks cool" is not a purpose
   for anything seen more than once.
3. **Which curve?** Entering or settling → `--ease-out`. Moving while on
   screen → `--ease-in-out`. Colour under the pointer → `ease`. Constant →
   `linear`.
4. **How long?** Press 120 ms. Hover colour 150 ms. The bar's underline
   220 ms. Popover and sheet 150–250 ms. The page's arrival 260 ms, once.
   Nothing in the chrome over 300 ms per declaration — and the test reads every time in the
   declaration, delays included, because a 300 ms delay is a wait the user
   feels just as a 300 ms slide is. Exits faster than entrances. The one
   exception is the page change, 460 ms (`--t-page`), with the old page gone
   in 280 (`--t-page-out`): it is not a wait, because the new page is live
   under it from its first frame, and at 260 ms with the old page dropped at
   once it read as a cut ("binary and rigid", the review of 2026-12-30).

## The rules, each with the site's own before and after

| Rule | Before (on this site) | After | Why |
| --- | --- | --- | --- |
| Everything pressable moves one pixel down, `translateY(1px)`, over 120 ms on `:active` | `.btn`, `.navbtn`, `.view`, the mode tabs, the hand's steps and the lock buttons had hover colour and nothing on press | one `:active` rule per pressable, `transform var(--t-press) var(--ease-out)` in its transition: the theme's six (`.btn`, `.navbtn`, `.view`, `.seg button`, `.radios label`, `.rail a`), the bench's action blocks (`.move`), rung 2's steps of the hand (`.tl button.stn`), Learn and Play's controls (`.tool …`), the explorer's cells, grid headers, ledger rows, keys, deck cards and hand-so-far steps (`.cell`, `.axbtn`, `.lrow`, `.key`, `.dcard`, `.sofar .tok` and the rest of `PRESSABLES`) | the page confirms it heard the press before anything else happens; one value everywhere so the whole site presses alike. Until this theme the press was `scale(0.97)`: type set in small mono capitals and hairline boxes blur and shift when scaled, and a pixel of travel does neither |
| A disabled control does not answer a press | — | `.btn:active:not(:disabled)`, `.seg button:active:not(:disabled)`, the explorer's `.dcard:active:not(:disabled)` | feedback on a dead button is a lie |
| Entrances use `--ease-out`, never `ease-in` | a chip crossed to the pot with `0.55s ease-in` | a dealt card fades in over 220 ms on `--ease-out` (`dealt`, `settle`) | a card put down is there at once and settles; ease-in made the chip hesitate then lurch |
| Chrome motion stays under 300 ms per declaration | — | the presses at 120 ms, hover colour at 150 ms, the explorer's panes sheet (`.sheet`) arriving over 200 ms | a 180 ms dropdown feels more responsive than a 400 ms one, at the same frame rate |
| Exits are faster than entrances; a cascade staggers 30–80 ms and never blocks | — | nothing on the site exits or staggers today; the first one added follows this | the user has decided; the page just answers |
| Nothing in the chrome moves on load; the page fades in once | the homepage's sections rose in on scroll (`.reveal`, 700 ms) | `main` and `footer` fade in from the paper under the top bar, opacity only, 260 ms on `--ease-out` (`arrive`), once per page and never again inside it; it was 700 ms, which a reader going from page to page waits through every time. No part of the chrome moves without being asked. A figure may move as its own subject (the moving figures, below) | a page that performs on arrival reads as a demo; a page that is simply there, a beat after the chrome, reads as a page turning. A figure that moves is showing the method at work, which is the page's content, not its arrival |
| A page change is one movement, not a cut | the old page was dropped at once and the new one faded up in 260 ms, on three pages only; between the others the browser simply loaded the next page, and from an app the bar's links left for the live site | on every page (`@view-transition` in the theme and in main-viz's `micro.css`) the bar holds still, the blue rule glides from the old item to the new (`.navrule`, pinned under the current item, named `here`) and the bar's strand flows on to it in the same 460 ms, and under them the old page lets go over 280 ms while the new one comes up through it over 460, on `--ease-in-out`. The picture of the change takes no press, so the new page is usable from its first frame; an app's page waits for its bar before it is shown (`<link rel="expect" href="#bar" blocking="render">`), so no blank page comes between two. A built app's links are root-relative, so a change stays in the site. Back and forward are the same movement. A browser that cannot animate between two documents loads the page and `arrive` fades it in; reduced motion gets one 120 ms fade and the rule does not glide | the bar is the same thing on both pages, so it must not blink; what changes is the page under it, and a dissolve with the rule travelling says "the same site, another place" where a cut says "another site" |
| Hover transforms only where a pointer can hover | an arrow on the old front page nudged 4 px on `:hover`, which a tap leaves stuck out | the bar's underline draws from the left on hover (`scaleX`), inside `@media (hover: hover) and (pointer: fine)` | touch fires hover on tap and never un-fires it |
| Reduced motion means fewer and gentler, not none | `* { animation: none !important; transition: none !important }` in the theme | the presses, the dealt cards, the chart's drawing and the sheet are quieted by name; colour transitions and the arrival's fade stay | a state change still has to be legible to someone who turned motion off |
| Reduced motion names the state's own selector, not just the base one | — | the theme quiets `.btn:active:not(:disabled)`, not `.btn:active` | `:not(:disabled)` adds specificity, so quieting the bare `:active` would leave the press in place |
| A one-shot that the code waits on still ends under reduced motion | — | nothing is removed from a page on `animationend` today; what is would get a fade-only keyframe of the same length | `animation: none` would leave the thing it was to remove on the page |
| Popovers come from their trigger; modals stay centred | — | the explorer's panes sheet (`sheet-in`) drops 4 px into place under the mix bar that opens it, over the matrix, with `--ease-out` | spatial consistency: the thing came from where you were pointing |
| Nothing appears from `scale(0)` | — | no element on the site scales from zero | things in the world have a shape before they arrive |
| Transitions for interruptible UI, keyframes only for one-shot tokens | — | the presses and the colour changes on `.views`, `.seg` and `.rail` are transitions; the dealt cards and the panes sheet are keyframes, each played once | keyframes restart from zero when interrupted |
| Only `transform` and `opacity` animate in the chrome | the old top bar's menu animated `width` | the chart's drawing and Learn and Play's bars move by `clip-path`, and no enforced sheet animates a layout property; the archived Cover's menu still does, allowlisted | a layout animation repaints the page around it every frame |

### The allowlist, as it stands

`EXPLANATORY` in the test names the selectors whose motion is explanatory
rather than chrome, each with its reason, and every entry matches a rule
that moves today (`test_every_allowlisted_selector_names_a_rule_that_moves`
fails on an entry that exempts nothing):

- `.c-draw`: a chart drawing its lines once as it comes into view, 700 ms;
- `.rungs-menu`, `.live i`, `.st::before`: the archived Cover's menu
  width, live dot and in-progress pulse, kept as they were.

The arrival needs no entry, being under 300 ms.
`test_the_page_fades_in_once_on_arrival` holds its shape: one-shot, the
ease-out token, a keyframe that moves nothing, a `backwards` fill that lets
go when the fade ends, the same fade kept under reduced motion and quieted by
no sheet. `test_every_surface_renders_one_main_and_one_footer` holds the
premise that one theme rule reaches every page.

Only `.rungs-menu` is a width exception, and only on the archived Cover. No
enforced sheet on the live site animates `width`: a bar that updates while the user
acts is drawn with `transform: scaleX()` from `transform-origin: left`, or
not animated at all.
New UI does not get the width exception.

## The moving figures: one material, and every grain count is a quantity

Five figures move as their own subject, drawn in one material: hairline
planes, thin strands and fine grains of ink on white. A sixth, the bar's
strand, carries that material onto every page.

| Figure | What the grains are | Where |
| --- | --- | --- |
| The homepage's network, trained in the visitor's browser as the page scrolls | which way each hand's answer goes, bet or check | `web/main-viz/src/motion/figure.ts` |
| Rules' hand | 100 grains to a playing card | `web/cover/rules-figure.js` |
| Benchmarks' four games | 10 grains to a grid square, a square counted on the log of the information sets | `web/cover/benchmarks-figure.js` |
| `/rung0`'s simplex | a grain per round, then one round in ten past 1,000 | `rung0-viz/src/ui/SimplexPlot.tsx` |
| `/rung1`'s tree | 300 grains are every hand dealt, shared out by how often play reaches each branch | `rung1-viz/src/ui/GameTree.tsx` |

- It is calm: a grain keeps one even speed and the viewpoint never changes.
- What moves is a count or a frequency the page also prints. The homepage's
  network is a demonstration and says so beside its numbers
  (`scripts/site/home_landing_check.mjs` holds the two together).
- The reader is in charge: the homepage's scroll chooses the step, forwards and
  backwards, and the figure plays its way there without stopping halfway; the simplex and the tree move only while a run plays; Benchmarks'
  grains run through once and rest.
- Under reduced motion each opens still and complete, and the static pages'
  figures and the bar's strand stop when it is switched on while the page is open
  (`clock` in `strands.js`). The figures that run on
  their own draw no frame out of view or in a hidden tab
  (`node --test web/cover/figures.test.mjs` holds the static pages' two).

The bar's strand (`web/cover/drift.js`) is the one figure every page has. It
runs from the byline into the line the nav's rules are drawn on and ends at
the current item, so what it says is where you are; its grains are the size
of every other figure's (0.55 to 1.1 px), one to 12 px of strand, and count
nothing, which is why no number stands beside them. Three things hang on it:

- **A page change.** The strand flows from the old item to the new with the
  blue rule (the last page hands this one how far it reached), and where each
  grain is depends only on the seconds of drift the tab has shown, so the
  same grains carry on across the change.
- **The solver's mix.** Where a page marks its actions with `data-share`
  (the solver's action blocks), the grains fall on from the rule into those
  actions along one soft curve each, taking the action's colour on the way as
  the homepage's grains take their answer's, and shared out as the mix the
  blocks print. A new spot sets them falling again. The curves are drawn only
  where they cross no control and no text: at 1440 px and up with two
  actions; with three, or at 1280, where the menu stands over the last block,
  there is no fall.
- **A reading page's margin.** Where a page's head has clear room it may set
  one `.drift-layer` there: one faint plane of the homepage's figure with
  three thin currents through it (Releases and the research map's index from
  1400 and 1200 px, the wiki under its contents). Never behind text.

It is calm, because a tool is worked in: everything drifts for six seconds
after a page arrives, a mix changes or the pointer comes to the bar, then
comes to rest and the clock stops. Under reduced motion, on at load or
switched on later, it is one still frame and nothing glides. On a phone,
where the wordmark and the links are two rows, the strand is not drawn.

The Research page's head map and the research map (`web/research-studies/`)
move at rest too, in their own drawing. A new moving figure is a design decision, not a default: one per page at most
beside the bar's strand, and only where the motion is the content.

## Adding motion to the site

- Read the token, do not write a curve: `var(--ease-out)`, `var(--t-press)`.
- A new pressable gets its `:active` rule in the same commit as its `:hover`
  rule, `transform var(--t-press) var(--ease-out)` in its transition list,
  and `transform: none` for its `:active` in the same stylesheet's
  reduced-motion block — the theme only knows its own pressables. Add its
  selector to `PRESSABLES` in the test.
- Anything that pulses (`animation`) or travels (a `transform` transition
  other than the press) gets, in the same stylesheet's reduced-motion block,
  a rule for the same selector: `animation: none`, or a fade-only keyframe
  where the code waits on `animationend`; `transition: none` or
  `transform: none` for a travel. The test refuses a pulse or a travel it
  cannot find there by name.
- A new entrance over 300 ms, a figure with its own curve, or a width
  animation is an exception: add the selector to `EXPLANATORY` in the test
  with a one-line reason, the way the existing ones are.
- A chrome change goes into rung 0's theme and is copied to the other four
  apps; the static pages read it through `/theme.css`. A page's own motion
  goes in that page's inline `<style>` in the generator, and the pages are
  regenerated.
- Review it the next day, at 4× slow motion in DevTools (Animations panel),
  and on a phone over the LAN for anything touched.

## Reviewing UI in this repo

Review output is a single markdown table with `Before | After | Why`
columns, one row per finding, never a list of Before:/After: lines:

| Before | After | Why |
| --- | --- | --- |
| `transition: all 300ms` | `transition: transform var(--t-press) var(--ease-out)` | name the property; `all` animates things you did not mean |
| `animation: slide 0.55s ease-in` | `animation: slide 0.4s var(--ease-out)` | ease-in hesitates on the frame the user is watching |
| `.foo:hover { }` and no `:active` | add `.foo:active { transform: translateY(1px) }` | a press has to be heard |
