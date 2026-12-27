# Research orbit studies Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Two clickable solar-system studies of the research map, served at `/research-studies`, that Alec can open on localhost and iterate on.

**Architecture:** A static study surface under `web/research-studies/`, wired like `web/hero-studies/` (copied whole by the build, one rewrite). One data snapshot, one pure layout module that Node can run so a test can refuse overlaps, one DOM module that draws a system, moves the camera and writes the reading pane, and two thin pages that pick a layout. The pages link the site's theme; nothing is copied.

**Tech Stack:** plain HTML, CSS and JavaScript (no build step), SVG, pytest, Node only to run the layout module inside one test (skipped when Node is absent).

**Spec:** Alec's brief of 2026-12-22 (in the PR body) on top of concept 15 of the throwaway gallery, and the content-map proposal `docs/superpowers/specs/2026-12-22-research-section-content-map-design.md`, which is uncommitted in the `surat` worktree at writing. This PR carries a snapshot of that proposal's data and says so.

## Global Constraints

- The floor (0.068) is smaller than every planet on the map. Alec: "the least important thing on that compass".
- Planets and words are larger than in concept 15: a category name is 22 px serif or more, a test name 14 px or more, the smallest planet with a verdict is larger than the sun.
- Every category says what it means: its question and its tests by name are on the diagram at rest, not behind a hover.
- Hover makes a planet react; a click moves the camera into it and the detail arrives after the move.
- No label overlaps another label or another body. No line crosses a word.
- Paper, ink and the one accent, from `/theme.css`. Curves are the theme's tokens; the one curve the study owns (the hover's overshoot) is declared once, with its reason.
- Reduced motion: the camera cuts and cross-fades, nothing revolves, nothing overshoots.
- A number on these pages is quoted from the content-map proposal, several from results not yet committed. Each page says so where the numbers are drawn. No chart is drawn from invented points.
- The default `uv run pytest` stays green without Node, npm or a network.

## Review Focus

- **A test with no parent on the map or an unknown angle**: the data check refuses it by name, before a page draws half a system (Task 1).
- **A label that would overlap after a copy edit**: the layout test recomputes every box from the text, so a longer title fails the suite, not the eye (Task 2).
- **A second click while the camera is moving**: the latest target wins and the pane never shows a stale test (Task 3, verified in the browser).
- **Keyboard and Escape**: every planet is a link reachable by Tab, Enter zooms, Escape returns, focus goes back to the planet it left (Task 3).
- **Opening a deep link** (`/research-studies/a.html#sampling`): the page arrives already focused, with no animation to wait through (Task 3).

---

### Task 1: The surface and its data

**Files:**
- Create: `web/research-studies/content-map.js`, `web/research-studies/README.md`
- Modify: `vercel.json` (one rewrite), `scripts/site/vercel_build.sh` (one copy), `web/AGENTS.md` (one bullet, one route row)
- Test: `tests/test_research_studies.py`

**Interfaces:**
- Produces: `content-map.js` defines `CONTENT_MAP = { root, angles[], tests[] }` between the marker comments `/* content-map:begin */` and `/* content-map:end */` as strict JSON, exported as `window.CONTENT_MAP` and `module.exports`. An angle is `{ id, name, question, blurb }`. A test is the proposal's record plus `title` (its display name).

- [ ] **Step 1: Write the failing tests**: `test_the_surface_is_routed_and_built` (the rewrite `/research-studies` → `/research-studies/index.html`; the build script copies `web/research-studies` to `public/research-studies`), `test_the_content_map_is_closed` (ids unique; every test's angle exists; every `from` entry is `root` or a test id; every status begins with one of the eight words; every angle has a test, a question and a blurb; every test has a title), `test_the_pages_link_the_theme` (each of `index.html`, `a.html`, `b.html` links `/theme.css`, `/fonts.css`, `/chip.js` and declares no `--paper`).
- [ ] **Step 2: Run them, expect FAIL** (`uv run pytest tests/test_research_studies.py -q`).
- [ ] **Step 3: Write the data file from the proposal's JSON, add the angles' names, questions and blurbs and each test's title; wire the route and the build; write the README and the `web/AGENTS.md` lines.**
- [ ] **Step 4: Run, expect the first two PASS** (the third passes in Task 3).
- [ ] **Step 5: Commit.**

### Task 2: The layout, as a pure module

**Files:**
- Create: `web/research-studies/layout.js`
- Test: `tests/test_research_studies.py`

**Interfaces:**
- Consumes: `CONTENT_MAP`.
- Produces: `layoutA(map) -> Scene` and `layoutB(map) -> Scene`, where `Scene = { width, height, sun: {x, y, r}, orbits[], bodies[], labels[] }`; a body is `{ id, kind: 'angle' | 'test', x, y, r, status?, moons? }`, a label is `{ id, x, y, w, h, lines[] }` in stage pixels. `textWidth(text, px, face) -> number` is the estimator both the layout and the test read. Exported as `window.OrbitLayout` and `module.exports`.

- [ ] **Step 1: Write the failing test** `test_no_label_overlaps_anything` (parametrised over A and B; skipped without Node): every label box and every body disc lies inside the stage; no two label boxes intersect; no label box intersects a body that is not its own; the sun's radius is smaller than every angle planet's (A) and every planet with a verdict (B); every angle and every test has a body and its name appears in some label.
- [ ] **Step 2: Run, expect FAIL.**
- [ ] **Step 3: Implement.** A: seven elliptical orbits in the order the angles began, one planet each, radius `14 + 5.5 × tests`, moons on a ring 11 px off the planet, a label block beside each planet (name, question, first tests by name). B: circular date rings (Oct 1 inner, Dec 31 outer, a dashed rim for what is planned), one planet per test fanned across its angle's sector, radius by status, and a block per angle in a left or right column (name, question, every test by name).
- [ ] **Step 4: Run, expect PASS.**
- [ ] **Step 5: Commit.**

### Task 3: The system, the camera and the pane

**Files:**
- Create: `web/research-studies/orbit.js`, `web/research-studies/orbit.css`, `web/research-studies/a.html`, `web/research-studies/b.html`, `web/research-studies/index.html`
- Test: `tests/test_research_studies.py`

**Interfaces:**
- Consumes: `OrbitLayout.layoutA / layoutB`, `CONTENT_MAP`.
- Produces: `OrbitStudy.mount(stageElement, { layout: 'A' | 'B' })`.

- [ ] **Step 1: Write the failing test** `test_the_motion_follows_the_standard`: `orbit.css` has no `ease-in` keyword, no `transition: all`, names no raw `cubic-bezier` but the one in `--spring`, gates the hover's transform behind `(hover: hover)`, and has a `prefers-reduced-motion` block that names the camera, the hover and the revolving moons.
- [ ] **Step 2: Run, expect FAIL.**
- [ ] **Step 3: Implement.** The world is one SVG group; the camera is its transform, 700 ms on `--ease-in-out`, landing the chosen body at a fixed focus point and size; labels fade before the move and the focus scene (satellites and pane) fades in after it. The hash names the focused body. Tab, Enter and Escape work; focus returns to the planet left.
- [ ] **Step 4: Run the suite, expect PASS; `bash scripts/site/vercel_build.sh`; serve; look at both pages at rest, hovered and zoomed in a real browser; fix what the eye finds.**
- [ ] **Step 5: Commit, push, open the PR, drive it to merge-ready.**
