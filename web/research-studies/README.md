# Research orbit studies

Two drawings of the research map as a solar system, to choose between and
iterate on. They are studies, not the research page: `/research` is untouched.

| Page | What a planet is | Best at |
|---|---|---|
| `/research-studies/a.html` | an **angle** (seven of them); its moons are its tests. Lists beside the map name every test, as in B | what the angles are, how much sits on each, and every test at a glance |
| `/research-studies/b.html` | a **test** (27 of them), on the ring of the day it finished | when each test happened and what led to what |

`/research-studies` is a chooser that links both. **Study A is the one Alec
chose on 2026-12-23**; B is kept beside it until he says to remove it.

## The words a reader sees

The drawing is a solar system; the words are not. A reader is shown a
**research area**, an **experiment**, a **result**, "better" and "worse",
"the same number of hands" and "the same training time". The page never asks
them to decode a planet, a moon, a floor, an angle or a clock: Alec's note on
the first version was that he spent more time working out the metaphors than
reading. Two tests refuse those words wherever a reader would meet them, in
either study: `test_the_words_are_literal` reads the data's display fields and
what the three pages say, and `test_what_the_script_writes_is_literal` runs
the functions in `orbit.js` that write the map and the reading pane (under
Node, skipped without it) and reads every scene they produce, so a word added
to the pane is checked like one added to the data.

In the code and in this file the drawing's own names stay: an *angle* is a
research area, a *test* an experiment, a *body* or *planet* a circle, a *moon*
the small dot of one experiment, the *floor* or *sun* the 0.068 at the centre.
*The proposal* here and in the code is the content-map proposal of 2026-12-22
that `content-map.js` is a snapshot of. The note under each map and the
reading pane call that same document "the research summary", the one name a
reader sees for it.

## What both do

- The 0.068 floor is at the centre and is smaller than every planet.
- A reads without a click (Alec, 2026-12-23, of B's side columns: "I like how
  I don't directly have to click in order to see all the titles and the
  topics within each section"). The orbits sit between two columns that
  carry B's lists: a block per angle, in the order the angles began, with
  its question and a row per test (name, date, result). Each planet keeps
  its name beside it so a block and its planet can be matched by eye, and
  pointing at a row lights its planet and its own dot on the planet's ring.
  A row or a block's name is a link: it opens that angle, a row with its
  test already open. For Tab an angle is one stop, its planet: the name
  beside the planet and the name at the head of its block are links a
  pointer can press and Tab passes over, so Tab goes from the seven
  planets on through the 27 rows without stopping at a name. That is the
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
- A pointer makes a body answer: it swells and settles, the rest recedes, and
  its connections draw themselves. In A a planet's moons revolve while it is
  pointed at.
- A click is a link: the camera flies to the body over 700 ms and the reading
  pane arrives as it lands. The labels ride the camera: they take the same
  transform as the planets, so each stays beside its own planet through
  every frame, fading out on the way in and back in on the way home. (Two
  earlier versions kept the labels still and faded them in at their resting
  places: first early, on top of planets still in flight, then late, rigid
  and popping in after the map had arrived.) The hash
  names what is focused (`a.html#sampling`, `a.html#pcs`, `b.html#pcs`), so
  the browser's back button returns and a deep link arrives already focused,
  with no flight and no fade, the labels included
  (`test_a_deep_link_arrives_without_a_flight_or_a_fade`).
  Escape and the "←" link return to the whole map too, as a new history
  entry rather than a popped one (a deep link has nothing behind it to pop),
  so Back after either flies to the body just left.
- In A the focused planet's moons are its tests; a moon and its row in the
  pane open one another. In B the pane reads the test, and "Follows from" and
  "Led to" under the planet are links the camera flies along.

## Files

| File | Owns |
|---|---|
| `content-map.js` | the data: seven angles, 27 tests. A snapshot of the content-map proposal of 2026-12-22, plus the plain words a reader is shown: an angle's `name`, `question` and `blurb`; a test's `title`, `what` (what was tried), `result` (what happened), `stats` (up to three numbers, each with a label) and `figures` (the charts that will go there); and a `headline` on the two tests that are better at the same number of hands and no better at the same training time, which the pane prints over the result in place of the one status word. |
| `layout.js` | where everything sits. Pure geometry, no DOM; returns a Scene of bodies and label boxes in stage pixels for either study. |
| `orbit.js` | draws a Scene, moves the camera, writes the reading pane, follows the hash. |
| `orbit.css` | the stage and its motion, on top of `/theme.css`. |
| `chrome.js` | the site's top bar and footer, one copy for the three pages. |
| `a.html`, `b.html`, `index.html` | the two studies and the chooser. |

## Changing how it looks

- **Where a planet or its words sit**: `A.place` and `B.place` in `layout.js`
  (per angle: a bearing, the column its block stands in and, in A, the side
  of the planet its name stands on). Sizes of type are `TYPE` there;
  planet sizes are `12 + 4.5 × tests` (A) and `B.radius` by verdict (B).
- **Where the camera lands**: `FOCUS` in `orbit.js`.
- **Copy**: an angle's `name`, `question` and `blurb`; a test's `title`,
  `what`, `result`, `stats`, `figures` and (where it has one) `headline`, all
  in `content-map.js`. A test's
  `line` and `numbers` are the proposal's shorthand, kept as the source the
  plain words were written from, and are not shown.

`uv run pytest tests/test_research_studies.py` runs `layout.js` under Node and
fails if any label touches another label or another body (a moon included), if
a line is wider than its box, or if the floor is not smaller than every planet. A longer title
that no longer fits fails there, by name, before a browser is opened.

That check is as good as `textWidth` in `layout.js`, an estimate of each
line's width set at or above what Chrome paints in Geist and Newsreader. It
holds for the page as served, with the fonts from `/fonts.css`. Until they
load, or if they fail to, the theme's fallback faces paint the words; those
were not measured, and a line may run past the box the test checked.

## What is a placeholder

- **The numbers are quoted** from the proposal, several from results that are
  not committed yet (`committed` on each test says which). Each page says so
  where a number is printed. The real page reads every number from its grade
  file.
- **No chart is drawn.** The pane shows each test's two figures as named,
  empty slots; the study invents no points.
- **The plain words are a rewrite.** Each test's `result` and `stats` were
  written by hand from the proposal's `line` and `numbers`. They have not
  been checked against the grade files, which is the real page's job.

## Motion, against `web/DESIGN.md`

The study's sheet is not on the enforced list. It follows the standard, and
`tests/test_research_studies.py` holds it to that, with three named pieces of
explanatory motion that run past the chrome's 300 ms (`SLOW_ON_PURPOSE` there):

- the camera runs 700 ms on `--ease-in-out`: it is a thing moving while on
  screen, and it says where you went. The labels' transform runs on the same
  token and curve (`test_the_labels_ride_the_camera`), because they are part
  of what the camera moves;
- the reading pane's fade is delayed 540 ms, so it arrives as the camera lands
  and not over a planet still in flight;
- a hovered planet's moons revolve at a constant 16 s a turn, on `linear`,
  for as long as it is pointed at.

`--spring`, the one curve the sheet owns, is the hover's overshoot (280 ms):
the brief is a planet that bobbles, and no theme token overshoots. Everything
pressable has a press: a planet gives to `scale(0.97)` before the camera goes,
and the rows, an area's two names in A (beside its planet and at the head
of its block) and the links to `scale(0.98)`.

Hover transforms are gated behind `(hover: hover) and (pointer: fine)`. Under
reduced motion the camera cuts, nothing revolves and nothing overshoots.

## Looking at it locally

The whole site as Vercel wires it:

```
bash scripts/site/vercel_build.sh
uv run python scripts/site/serve_site.py     # http://localhost:4321/research-studies
```

The scene is drawn 1160 px wide and scaled down as one piece on a narrower
window; it is a desktop study and has not been laid out for a phone.
