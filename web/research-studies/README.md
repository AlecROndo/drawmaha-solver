# Research orbit studies

Two drawings of the research map as a solar system, to choose between and
iterate on. They are studies, not the research page: `/research` is untouched.

| Page | What a planet is | Best at |
|---|---|---|
| `/research-studies/a.html` | an **angle** (seven of them); its moons are its tests | what the angles are and how much sits on each |
| `/research-studies/b.html` | a **test** (27 of them), on the ring of the day it finished | when each test happened and what led to what |

`/research-studies` is a chooser that links both.

## What both do

- The 0.068 floor is at the centre and is smaller than every planet.
- Every angle states its question and names its tests at rest, on the diagram.
- A pointer makes a body answer: it swells and settles, the rest recedes, and
  its connections draw themselves. In A a planet's moons revolve while it is
  pointed at.
- A click is a link: the camera flies to the body over 700 ms, the words
  leave first and the reading pane arrives as the camera lands. The hash
  names what is focused (`a.html#sampling`, `a.html#pcs`, `b.html#pcs`), so
  the browser's back button returns and a deep link arrives already focused.
  Escape and the "←" link return to the whole map too, as a new history
  entry rather than a popped one (a deep link has nothing behind it to pop),
  so Back after either flies to the body just left.
- In A the focused planet's moons are its tests; a moon and its row in the
  pane open one another. In B the pane reads the test, and "grew out of" and
  "led to" under the planet are links the camera flies along.

## Files

| File | Owns |
|---|---|
| `content-map.js` | the data: seven angles, 27 tests. A snapshot of the content-map proposal of 2026-12-22, with a short name and plain-words blurb per angle and a title and one-line description per test. |
| `layout.js` | where everything sits. Pure geometry, no DOM; returns a Scene of bodies and label boxes in stage pixels for either study. |
| `orbit.js` | draws a Scene, moves the camera, writes the reading pane, follows the hash. |
| `orbit.css` | the stage and its motion, on top of `/theme.css`. |
| `chrome.js` | the site's top bar and footer, one copy for the three pages. |
| `a.html`, `b.html`, `index.html` | the two studies and the chooser. |

## Changing how it looks

- **Where a planet or its words sit**: `A.place` and `B.place` in `layout.js`
  (a bearing and a side or column per angle). Sizes of type are `TYPE` there;
  planet sizes are `14 + 5.5 × tests` (A) and `B.radius` by verdict (B).
- **Where the camera lands**: `FOCUS` in `orbit.js`.
- **Copy**: an angle's `name`, `question` and `blurb`, a test's `title` and
  `what`, in `content-map.js`.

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
- **The pane's number labels** are the proposal's field names with the
  underscores removed (`pcs at none clock`), not edited prose.

## Motion, against `web/DESIGN.md`

The study's sheet is not on the enforced list. It follows the standard, and
`tests/test_research_studies.py` holds it to that, with three named pieces of
explanatory motion that run past the chrome's 300 ms (`SLOW_ON_PURPOSE` there):

- the camera runs 700 ms on `--ease-in-out`: it is a thing moving while on
  screen, and it says where you went;
- the reading pane's fade is delayed 540 ms, so it arrives as the camera lands
  and not over a planet still in flight;
- a hovered planet's moons revolve at a constant 16 s a turn, on `linear`,
  for as long as it is pointed at.

`--spring`, the one curve the sheet owns, is the hover's overshoot (280 ms):
the brief is a planet that bobbles, and no theme token overshoots. Everything
pressable has a press: a planet gives to `scale(0.97)` before the camera goes,
and the rows and links to `scale(0.98)`.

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
