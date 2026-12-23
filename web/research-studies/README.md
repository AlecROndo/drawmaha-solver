# The research map

Two drawings of the research map as a solar system. **`a.html` is the site's
Research page**: `vercel.json` rewrites `/research`, the address the top
bar's Research item links, to it. It was study A, the one Alec chose on
2026-12-23. `b.html`, study B, is kept beside it until he says to remove it,
kept working and not polished, and `/research-studies` is the page that set
the two side by side.

| Address | File | What a planet is | Best at |
|---|---|---|---|
| `/research` | `a.html` | an **angle** (five of them); its moons are its tests. Lists beside the map name every test, as in B | what the angles are, how much sits on each, and every test at a glance |
| `/research-studies/b.html` | `b.html` | a **test** (13 of them), on the ring of the day it finished | when each test happened and what led to what |

In this file and in the code "study A" still names that drawing, the one
`OrbitStudy.mount(stage, { layout: 'A' })` draws; a reader is never shown
the word.

## The Research page and its address

- **`/research` is `a.html`**, by one rewrite in `vercel.json`
  (`scripts/site/serve_site.py` reads the same file). The page's scripts
  and its sheet are linked from the root (`/research-studies/orbit.js`), so
  they load from either address, and everything the page writes into the
  address bar is relative to where it was opened: a link is `#<id>`, and
  the way back to the whole map is the page's own path with no hash. So a
  deep link is `/research#regret` or `/research#pot-targets`, and Back and
  Escape return to `/research`.
- **The file still answers at `/research-studies/a.html`**, because the
  build copies the directory whole. Nothing on the site links it there: B's
  switch and the side-by-side page link `/research`. Serving the directory
  with a plain `http.server` (below), that file address is the one that
  works, since nothing there reads the rewrites.
- **It is a page of the site, not a study**: its title and eyebrow say
  Research, it has no switch to B and no `noindex`
  (`test_the_map_page_is_not_framed_as_a_study`). B and the side-by-side
  page keep `noindex`.
- **`/research` used to open the rung-3 app's write-up**, "Mini-drawmaha,
  solved": nine chapters on the tabular and the Deep CFR solve. That page
  is at `/mini-drawmaha` now. The map links it by its title in a line under
  its opening paragraph, and the footer links it in every copy of the
  chrome (`test_the_map_page_links_the_write_up`,
  `test_the_map_pages_chrome_is_the_sites`).
- **The top bar marks Research as current** on all three pages; `chrome.js`
  writes it.

Opened, an area (A) or an experiment (B) is the research itself: each
experiment's method by its full name, what was run, the result, its numbers,
its charts, the argument for why the result has that shape, and the papers
the method comes from.

## Where the data comes from

`content-map.js` is **generated**: `uv run python
scripts/site/make_research_map.py` writes it from one module per research
area under `scripts/site/research_map/`, and every number, sentence and chart
point in it is computed there from a committed result file (the records and
their rules are `scripts/site/research_map/schema.py`). It is never edited
by hand: to change a word or a chart, change its module and run the script.
The pages say so where a reader can see it, under the map and at the foot of
every pane, and each chart prints the files it was read from.

## The words a reader sees

The drawing is a solar system; the words are not. A reader is shown a
**research area**, an **experiment**, a **result**, "better" and "worse", and
the field's own names for everything else (the readers are professors: the
method is "external-sampling MCCFR", not a paraphrase of it). The page never
asks them to decode a planet, a moon, a floor, an angle or a clock: Alec's
note on the first version was that he spent more time working out the
metaphors than reading. Two tests refuse those words wherever a reader would
meet them, in either study: `test_the_words_are_literal` reads the data's
display fields (a figure's title, note, axis labels and series names and a
citation's fields among them) and what the three pages say, and
`test_what_the_script_writes_is_literal` runs the functions in `orbit.js`
that write the map and the reading pane, charts included (under Node, skipped
without it), and reads every scene they produce, so a word added to the pane
or to a chart is checked like one added to the data. One thing is let
through: a file path under a chart, printed as a path in `<code class="src">`,
because a result file may be named for a word the prose may not use.

The pane carries no research practice (Alec, 2026-12-23): nothing about
pre-registration, placebo checks or what counts as equal work. A seed count
is a fact about a result and is printed in the experiment's own line
("Completed · Oct 27 · 1 seed"); `test_the_pane_carries_no_research_practice`
holds both halves.

In the code and in this file the drawing's own names stay: an *angle* is a
research area, a *test* an experiment, a *body* or *planet* a circle, a *moon*
the small dot of one experiment, the *floor* or *sun* the number at the
centre (the content map's `root`: Deep CFR's exploitability at its last
graded mark).

## What both do

- The floor is at the centre and is smaller than every planet. Its value is
  drawn from the data; no page types it.
- A reads without a click (Alec, 2026-12-23, of B's side columns: "I like how
  I don't directly have to click in order to see all the titles and the
  topics within each section"). The orbits sit between two columns that
  carry B's lists: a block per angle, in the order the content map lists
  them, with its question and a row per test in the order the angle argues
  them (name, date, result). A title too long for the column is wrapped by
  the layout and printed as wrapped, so a row is as tall as the box the
  overlap test was given. Each planet keeps
  its name under it so a block and its planet can be matched by eye, and
  pointing at a row lights its planet and its own dot on the planet's ring.
  A row or a block's name is a link: it opens that angle, a row on its
  test's section of the pane. For Tab an angle is one stop, its planet: the name
  beside the planet and the name at the head of its block are links a
  pointer can press and Tab passes over, so Tab goes from the
  planets on through the rows without stopping at a name. That is the
  tab order only: both names are still links to a screen reader, whose
  list of links has each angle three times.
- In A the two levels read apart by fill: a research area is a pale disc with
  an edge, and the experiments that belong to it are the solid dots on the
  ring around it, coloured by result. Ink on both made an area and a
  completed experiment look like one kind of thing at two sizes.
- A label has no backing: the rings run unbroken behind the words. (A paper
  backing was tried to keep lines out of the text; it cut gaps in the rings
  that read as a mistake.) That is every planet's name, every block in the
  two side columns and the floor's value, which
  `test_a_label_paints_nothing_behind_its_words` holds.
  Still on paper, and outside that test: study B's ring names, each set on
  its own ring's line, and in the focused view the back link, B's lineage
  and the reading pane.
- Every angle states its question and names its tests at rest, on the diagram.
- A turns at rest (Alec, 2026-12-23: it "feels a bit static right now
  unless i click something"): the planets go round the floor together and
  each planet's moons go round it. "Study A's resting turn" below says what
  moves, why the planets move as one, and where the periods are.
- A pointer makes a body answer: it swells and settles, the rest recedes, and
  its connections draw themselves. In A the turn holds still for as long as
  anything is pointed at, and the pointed-at planet's moons spin faster.
- A click is a link: the camera flies to the body over 700 ms and the reading
  pane arrives as it lands. The labels ride the camera: they take the same
  transform as the planets, so each stays beside its own planet through
  every frame, fading out on the way in and back in on the way home. (Two
  earlier versions kept the labels still and faded them in at their resting
  places: first early, on top of planets still in flight, then late, rigid
  and popping in after the map had arrived.) The hash
  names what is focused (`/research#sampling`, `/research#pcs`, `b.html#pcs`), so
  the browser's back button returns and a deep link arrives already focused,
  with no flight and no fade, the labels included
  (`test_a_deep_link_arrives_without_a_flight_or_a_fade`).
  Escape and the "←" link return to the whole map too, as a new history
  entry rather than a popped one (a deep link has nothing behind it to pop),
  so Back after either flies to the body just left.
- In B the pane reads the test, and "Follows from" and "Led to" under the
  planet are links the camera flies along.
- The pane is in the page's flow and is as tall as what it holds, which with
  charts is many screens: the page scrolls, and the map (the focused
  planet, its moons, the way back and, in A, the contents list) stays at
  the top of the window beside it. Nothing gives the pane a height or a
  scroll bar of its own (`test_the_reading_pane_is_never_clipped`). Leaving
  a pane from far down it brings the top of the stage back into view.

## Study A's focused view: every experiment open, and a contents list

Opened, an area shows all of its experiments, one `<section>` after another
in the map's order, each under an ink rule with its head (status dot, title,
and status, date and seeds). Nothing is folded. It was an accordion, one row
open at a time, and Alec's note after using it was that "one starts open and
its hard to go between them and unintuitive": he asked for "a table of
contents thing on the side ... like how in the live version, theres a table
of contents where the highlighted one switches as you scroll". The live
version he meant was the rung-3 write-up, then at `/research` and now at
`/mini-drawmaha`.

The contents list is that write-up's rail and behaves as it does:

- **It is the theme's `.rail`**: the same type, the same hairline, and ink
  with an ink edge for the item being read (`aria-current="true"`). Each
  link carries its experiment's status dot.
- **It stands under the focused planet**, in the column that is already
  stuck to the top of the window, so it is in view however far the pane has
  scrolled, and the planet's ring of dots sits over the names of the same
  experiments. For that the camera lands the planet higher and smaller than
  it used to (`A.focus` in `layout.js`): the list has to fit inside the
  map's height under the largest ring, a two-experiment area's.
  `layout.js`'s `focusA` lays the column out and
  `test_nothing_beside_the_pane_overlaps` holds the planet, its dots, the
  way back and the list clear of one another for every area. Under the
  planet the sky fades to paper, so no enlarged ring runs through a title.
- **It follows the scroll.** The experiment whose section has crossed a
  reading line 30% of the way down the window is current, and its dot on
  the planet's ring is ringed. Above the first section the first is
  current; at the page's end the last is. The choice is `currentSection` in
  `layout.js`, a pure function tested at its boundaries; `orbit.js` runs it
  from a passive scroll listener, at most once a frame.
- **A click is a link.** A contents link is a plain `href="#<experiment
  id>"`, as in the write-up: the browser scrolls the section to the top of
  the window (smoothly; at once under reduced motion, both from the theme)
  and the address names the experiment, as one history entry. A dot on the
  focused planet's ring does the same. **Scrolling never touches the
  address**, so Back does not replay every section scrolled past
  (`test_scrolling_moves_the_marker_and_not_the_address`); Back returns to
  the address before, where the browser left the page.
- **A deep link** to an experiment (`/research#pot-targets`) arrives on its
  area already scrolled to that section, with no flight and no scrolling. A
  link to the area (`/research#regret`) arrives at its top. A row of the map's
  side lists, or a "Follows from" link to an experiment of another area,
  flies there and lands on that section.
- **The list comes before the pane** for Tab, after the way back.
- An experiment reads in one order, the argument's: the method as its
  heading, what was run, the result under its headline, up to three stat
  tiles, every figure, the paragraphs of `why`, the references
  (`test_an_experiment_reads_in_one_order`). The headline is the
  experiment's own one-line statement of its result, which every
  experiment has; the status word is in the meta line of the section's
  head and nowhere else. A reference is authors, year, the title in italics and the venue,
  with `arXiv:<id>` linked to its abstract in a new tab, or, for a paper
  with no arXiv listing and a `url`, a link named for what it opens
  ("PDF").

## Study A's resting turn

At rest the map moves, slowly and without stopping: the five planets go
round the floor, clockwise, and each planet's ring of moons goes round its
planet. Nothing else moves: the floor, its label and the two side columns
stand still.

- **The planets go round as one arrangement**, all on one period, keeping
  their bearings to one another. Each at a speed of its own was ruled out by
  the room. A planet with its ring of moons reaches 37 to 46 px from its
  centre, so two on neighbouring orbits can only pass if the orbits are as
  far apart as the two reaches together, 74 to 83 px; the four gaps come
  to 319 px. The first orbit cannot be inside 128 px (below), and the last
  cannot be outside 227: there are 268 px from the floor to 16 px short of
  a side column, less the outermost planet's own 41.5. That is 98 px of
  room for 319. Two groups at two speeds do not fit either: the one gap
  between the groups takes 74 px and more of the 98, and the rest cannot
  hold a group's own orbits and names. Turning together, two planets are
  never nearer than they are at rest.
- **The orbits are sized for the whole turn** (`A.orbit` in `layout.js`:
  134 px and 22 px apart, where they were 100 and 38). The innermost has to
  carry its planet round the floor's label, whose far corner is 83 px from
  the floor, and the outermost has to keep its ring 16 px out of both
  columns. They stop short of both limits by enough for any one area to
  take one more experiment (a ring 4.5 px wider) and still clear the turn.
- **A name stands under its planet and stays there**, upright, at every
  frame: it is not on a side of its own any more. Beside a planet it would
  reach into a column when the planet is at that side of its orbit. For the
  same reason a name wider than `A.nameWidth` (96 px) is set on two lines:
  "Variance reduction" on one line is 179 px, and a search over orbit
  radii and orders found no arrangement of five evenly spaced planets with
  one-line names that clears a whole turn.
- **The five bearings are 72° apart** (`A.place`), started where the left
  column's three planets are left of the floor and the right column's two
  right of it. That pose is where the turn begins, what a reader who asked
  for no motion sees, and what `layoutA` returns.
- **Each ring of moons has a period of its own**, the innermost planet's
  the shortest, so no two rings keep step.
- **The periods are three tokens at the top of `orbit.css`**, and nowhere
  else: `--t-system` (360 s, the planets' turn), `--t-dots` (64 s, the
  innermost ring) and `--t-dots-step` (8 s more for each planet further
  out: 64, 72, 80, 88 and 96 s). At these the outermost planet moves about
  4 px a second and a moon about 3. The test names the tokens and not their
  values (`SLOW_ON_PURPOSE`), so tuning a period is one edit. The pointed-at
  ring's own 16 s is in the pointer's block at the foot of the sheet.
- **The pointer wins.** While anything is hot (the stage is `lit`: a
  pointer or the keyboard on a planet, a name or a row) the turn is paused
  where it is, so a target holds still and the dashed arcs, which are drawn
  inside the turning group, join the planets where they are. It is paused
  and not removed, so it goes on from the same pose. An arc bows away from
  the floor, so at no moment of the turn does one run through the floor's
  label.
- **The camera flies from where the planet is.** `route` reads how far the
  system has turned off what is painted (`turnNow`), asks `poseA` in
  `layout.js` where that puts the planet, and aims there. The stage is
  `zoomed` from that moment and the turn stays paused, so the focused
  planet and its ring, with the current experiment's dot marked, hold
  still until the reader returns to the whole map, where the turn goes on.
  A deep link arrives before the turn has begun, focused on the resting
  pose.
- **How it is built.** In the sky the planets and the arcs are one group,
  `.system`, turned about the floor by a CSS animation; a planet's moons
  are in `.dots`, turned about the planet. In the words the names are in
  `.turn`, which takes the system's own declaration, and each is in an
  `.upright` turned back by as much about its planet's centre, which is
  what keeps it level. No script moves anything: the only script is the
  one style read when the camera needs the turn.
- **What it costs.** Only `transform` is animated, and Chrome runs such an
  animation on the compositor, with two exceptions that both applied here
  and are both worked around. One: a group that holds a stroke told to
  keep its width under the camera (`vector-effect: non-scaling-stroke`),
  which the disc, the moons, the ring and the arcs all are. The strokes
  only need that while the camera's scale is not 1, so `aim` keeps `away`
  on the stage from the moment the camera leaves until its flight home
  lands, and the sheet lets the strokes go whenever the stage is not
  `away`. Two: an SVG whose `zoom` is not 1, which the sky's was on any
  window narrower than the scene; `.sky` now undoes the stage's zoom and
  takes the same scale through its viewBox. With either in place the turn
  restyled, laid out and repainted the sky sixty times a second; traced in
  headless Chrome 159 (2026-12-23) with neither, three seconds of the turn
  ask the main thread for no style, layout or paint, at 1440 px and at
  1000. A hidden tab draws no frames. The site's chip in the top bar
  redraws from script on every frame regardless; that is its own cost and
  was kept out of the trace. Other browsers were not traced.
- **Under reduced motion nothing is declared**, so nothing runs: the map
  stands in the resting pose.

What is not solved: a dashed arc ends at a planet's centre, and the name
under that planet lies in a different direction from it, seen from the
other planet, at each moment of the turn. So for part of the turn an arc
runs behind the name of a planet it ends at, as an orbit's line does. It
did in the fixed pose too (capacity's arc to regret ran behind "Network
capacity").

## The charts

`charts.js` turns one figure record into SVG and nothing else: no DOM, no
colour, no state. The pane sets each figure's `title` (which states the
finding) as the caption above the chart, and its `note` and `sources` as
small lines under it, all three to the pane's measure of 620 px. Up to four
source files are printed in the "Read from" line; more than four fold under
"Read from N result files", which opens to the list.

- **Line charts**: log or linear on either axis, up to four series, an
  optional shaded band per series. A log axis of hand counts is ticked
  100k, 1M, 10M; one that spans less than a decade is ticked finer, so it
  never has only its two ends. Each line is named at its own end. A line
  that reaches the plot's right edge is named in the margin there. A line
  that stops short (a run graded to 5M hands beside one taken to 20M) is
  named beside its last point, inside the plot, where that paper is clear
  and the name fits; otherwise it joins the margin. Names that would
  collide, or that any line would run through, are moved apart, and a name
  that is not level with its line's end is joined to it by a dotted stroke,
  never a solid one that could be read as the line going on. A name that
  wraps is broken near its middle.
- **Bar charts**: one group per category, one bar per series, the value
  over every bar to a common number of decimals, the category's name
  wrapped under its group, a key above when there is more than one series.
  Every category any series has is drawn, and a series with no value for
  one leaves its place in that group empty. On a log axis the bars stand
  on the power of ten under the smallest value, which is ticked. A chart
  with too many bars to carry their values is refused by name rather than
  drawn without them.
- **The accent is painted last.** Series are drawn in the data's order
  except tone 2, the experiment's subject, which goes on top.
- **Nothing is rotated.** The y axis's label is a line of text above the
  plot, and it says which way is better: `charts.js` adds "(lower is
  better ↓)" to a label that has a `better` direction and leaves it out.
- **Colour is the series tokens.** A series is a class, `tone-1` to
  `tone-4`, and `orbit.css` maps them to `--series-1`, `--series-2`,
  `--series-3` and `--series-1` with a dash. The module writes no colour.
- **A chart is drawn 640 px wide and set one px to one**, so its type is the
  size it was laid out at. The figures are stacked at the pane's width and
  not set two-up: at half the width the labels at the lines' ends would
  either shrink below reading size or take half the plot.

Every piece of a chart's text is a box `charts.js` hands back, sized by
`layout.js`'s `textWidth`, and the test holds every box clear of every other
for every figure in the content map.

## Files

| File | Owns |
|---|---|
| `content-map.js` | the data, **generated** by `scripts/site/make_research_map.py` and never edited: five angles, 13 tests. An angle's `name`, `question` and `blurb`; a test's `title` (the short row on the map), `method` (its full name, the pane's heading), `what`, `result`, `status` (WIN, NULL, NEGATIVE or SETTLED), `date`, `seeds`, `stats` (up to three numbers, each with a label), `figures` (one to three charts: kind, axes, series, the files they were read from), `why` (up to two paragraphs), `cites` (each with an `arxiv` identifier or a `url`), `from` (what it follows) and a `headline`, the one line that states the result, which the pane prints over it. |
| `layout.js` | where everything sits. Pure geometry, no DOM; returns a Scene of bodies and label boxes in stage pixels for either study, and for A the same arrangement at any moment of its turn (`poseA`). |
| `charts.js` | one figure as SVG. Pure like the layout: a figure record in; a Chart (every mark and label as numbers) or the SVG string out. |
| `orbit.js` | draws a Scene, moves the camera, writes the reading pane (through `charts.js` for its figures), follows the hash. |
| `orbit.css` | the stage and its motion, the reading pane and the charts' colours, on top of `/theme.css`. |
| `chrome.js` | the site's top bar and footer, one copy for the three pages, held to `site.tsx` link for link by `test_the_map_pages_chrome_is_the_sites`. |
| `a.html` | the Research page, served at `/research`. |
| `b.html`, `index.html` | study B, and the page that sets the two drawings side by side. |

## Changing how it looks

- **Where a planet or its words sit**: `A.place` and `B.place` in `layout.js`
  (per angle: a bearing, the column its block stands in and, in A, the side
  of the planet its name stands on). In A the bearing is the resting pose
  the turn starts from, and a placement has to be clear for the whole turn;
  the orbits' radii are `A.orbit` and the width a name is broken at is
  `A.nameWidth`. An angle the content map holds and
  `A.place` does not is refused by name.
- **How fast A turns**: `--t-system`, `--t-dots` and `--t-dots-step` at the
  top of `orbit.css`. Sizes of type are `TYPE` there;
  planet sizes are `12 + 4.5 × tests` (A) and `B.radius` by status (B). B's
  rings are read off the tests' dates.
- **Where the camera lands**: `A.focus` in `layout.js` for study A, with the
  places of the contents list and the way back; `FOCUS.B` in `orbit.js` for
  study B.
- **How a chart is drawn**: `SIZE` and `TYPE` in `charts.js` for its size
  and type, the `.chart` rules in `orbit.css` for its inks.
- **Copy and figures**: not here. Change the area's module under
  `scripts/site/research_map/` and regenerate. The head of each page (its
  heading, the paragraph under it and, on the Research page, the line that
  links the write-up) is the one piece of copy written by hand, in the
  three HTML files; a count it states is checked against the map
  (`test_a_page_counts_what_the_map_holds`).

`uv run pytest tests/test_research_studies.py` runs `layout.js` and
`charts.js` under Node and fails if any label touches another label or
another body (a moon included), if a line is wider than its box, if the floor
is not smaller than every planet, or if a chart is malformed, leaves a series
undrawn or sets one piece of text on another. For study A the overlap rule is
held through the whole turn and not at one pose
(`test_nothing_overlaps_at_any_moment_of_the_turn`): `poseA` is walked every
quarter of a degree, a ring of moons is taken as the whole circle it sweeps,
and a name is held 8 px clear of every other name, every planet out to its
moons, the floor, the floor's label and both columns. A longer title or a busier
figure that no longer fits fails there, by name, before a browser is opened.

That check is as good as `textWidth` in `layout.js`, an estimate of each
line's width set at or above what Chrome paints in Geist and Newsreader. It
is a width per character, by class and by name, and on 2026-12-23 every
character the generated copy uses (×, ÷, √, Π, ², α, ε, Σ, μ, the arrows and
the rest) was measured alone in headless Chrome and each class raised to
cover its widest member: no character and no string of the copy is painted
wider than estimated. A character the copy brings in for the first time
falls to a generous default (0.7 em) and is worth measuring once. It
holds for the page as served, with the fonts from `/fonts.css`. Until they
load, or if they fail to, the theme's fallback faces paint the words; those
were not measured, and a line may run past the box the test checked.

## Motion, against `web/DESIGN.md`

The map's sheet is not on the enforced list. It follows the standard, and
`tests/test_research_studies.py` holds it to that, with four named pieces of
motion that run past the chrome's 300 ms (`SLOW_ON_PURPOSE` there): three
that say where you are and where you went, and the map's own turn. The
charts do not move:

- the camera runs 700 ms on `--ease-in-out`: it is a thing moving while on
  screen, and it says where you went. The labels' transform runs on the same
  token and curve (`test_the_labels_ride_the_camera`), because they are part
  of what the camera moves;
- the reading pane's fade is delayed 540 ms, so it arrives as the camera lands
  and not over a planet still in flight;
- a hovered planet's moons revolve at a constant 16 s a turn, on `linear`,
  for as long as it is pointed at. The spin is held between visits and not
  removed, so the moons stay where the pointer left them;
- study A's resting turn ("Study A's resting turn" above): constant, so
  `linear`; `transform` only; minutes long on purpose, because it is the
  map being a system of orbits and not an answer to anything the reader
  did. It is declared only under `prefers-reduced-motion: no-preference`,
  and `test_the_map_turns_at_rest_only_where_motion_is_welcome`,
  `test_the_turn_stops_for_a_pointer_and_for_an_open_area` and
  `test_the_turn_is_left_to_the_compositor` hold how.

`--spring`, the one curve the sheet owns, is the hover's overshoot (280 ms):
the brief is a planet that bobbles, and no theme token overshoots. Everything
pressable has a press: a planet gives to `scale(0.97)` before the camera goes,
the contents list's links to `scale(0.97)` as the theme's rail does, and the
rows, an area's two names in A (beside its planet and at the head of its
block) and the other links to `scale(0.98)`. The page's scrolling to a
section is the theme's `scroll-behavior`, smooth and cut under reduced
motion; this sheet adds no motion for the contents list.

Hover transforms are gated behind `(hover: hover) and (pointer: fine)`. Under
reduced motion the camera cuts, nothing turns or revolves and nothing
overshoots.

## Looking at it locally

The whole site as Vercel wires it:

```
bash scripts/site/vercel_build.sh
uv run python scripts/site/serve_site.py     # http://localhost:4321/research
```

The server reads `vercel.json` when it starts, so it is restarted after a
change to the rewrites.

The map alone, without the five app builds: mimic `public/` in a temp
directory as `web/cover/README.md` lays out under "Checking them locally"
(`theme.css`, `fonts.css`, `chip.js`, `favicon.svg` and `fonts/` beside a
copy or a symlink of this directory) and serve it with `python3 -m
http.server`. That server knows no rewrite, so the map is at
`/research-studies/a.html` there and its link to `/mini-drawmaha` goes
nowhere.

The scene is drawn 1160 px wide and scaled down as one piece on a narrower
window, by `zoom` and not by a transform: a zoomed box is laid out at its
scaled size, so the stage grows with the pane and the map sticks to the
window where it should. It was drawn as a desktop study and has not been laid
out for a phone, which is now true of the page behind the Research tab.
