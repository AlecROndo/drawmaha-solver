"""The research orbit studies at `/research-studies` stay wired, closed and legible.

`web/research-studies/` is a study surface: two solar-system drawings of the
research map that Alec iterates on by eye. Three things about it are not a
matter of taste, and this file holds them.

- **The surface is wired.** A study that the build does not copy, or that no
  rewrite reaches, is a page nobody can open.
- **The data is closed.** Every test names an angle that exists and a parent
  that exists, so a page never draws half a system and stops.
- **Nothing overlaps.** The first round of concepts failed on exactly this:
  labels on labels, lines through words, a centre bigger than the planets.
  A label is held clear of every other label and of every other body out to
  its moons. An orbit's hairline is not a body: it runs behind a label's
  words, which have no backing (`test_a_label_paints_nothing_behind_its_words`).
  The layout is a pure module, so the boxes it hands the page can be checked
  here, before a browser is opened. That check runs the module under Node
  and is skipped where Node is absent, so the default suite needs nothing new.
  The boxes are sized by `textWidth`, an estimate measured against Geist and
  Newsreader; a page painted in a fallback face is outside what this holds.

The motion rules of `web/DESIGN.md` are read off `orbit.css` the same way
`tests/test_ui_standard.py` reads them off the enforced sheets; a study is
not on that list, but it will be lifted into a page that is.
"""

from __future__ import annotations

import itertools
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
STUDY = ROOT / "web" / "research-studies"
PAGES = ("index.html", "a.html", "b.html")
STATUS_WORDS = ("WIN", "LEVEL", "NULL", "NEGATIVE", "SETTLED", "RUNNING", "PLANNED", "PARKED")


def _content_map() -> dict:
    """The data snapshot as a dict: the strict JSON between the two marker comments.

    In: nothing; reads `web/research-studies/content-map.js`. Out: `{root,
    angles, tests}`, the angles and tests the pages draw. The file is a
    script so a page needs no fetch; the markers are what let Python read it
    without running JavaScript.
    """
    text = (STUDY / "content-map.js").read_text()
    match = re.search(r"/\* content-map:begin \*/(.*?)/\* content-map:end \*/", text, re.DOTALL)
    assert match, "content-map.js lost its begin/end markers"
    return json.loads(match.group(1))


def _node(script: str) -> subprocess.CompletedProcess:
    """Run one script under Node beside the study's modules, or skip the calling test.

    In: `script`, JavaScript that may `require('./layout.js')` and
    `require('./content-map.js')`, and read `./orbit.js`. Out: the finished
    process, its stdout and stderr as text and its exit code unchecked, so a
    caller can read why the module refused. Skips the calling test where
    Node is not installed.
    """
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node is not installed; this check needs it to run the study's own modules")
    return subprocess.run([node, "-e", script], cwd=STUDY, capture_output=True, text=True)


# ------------------------------------------------------------ the surface


def test_the_surface_is_routed_and_built() -> None:
    rewrites = {r["source"]: r["destination"] for r in json.loads((ROOT / "vercel.json").read_text())["rewrites"]}
    assert rewrites.get("/research-studies") == "/research-studies/index.html"
    build = (ROOT / "scripts" / "site" / "vercel_build.sh").read_text()
    assert "cp -r web/research-studies public/research-studies" in build


@pytest.mark.parametrize("page", PAGES)
def test_the_pages_link_the_theme(page: str) -> None:
    html = (STUDY / page).read_text()
    for href in ('href="/theme.css"', 'href="/fonts.css"', 'src="/chip.js"'):
        assert href in html, f"{page} does not link {href}"
    assert "--paper:" not in html, f"{page} declares the theme's paper instead of linking it"
    assert "--paper:" not in (STUDY / "orbit.css").read_text(), "orbit.css redeclares the theme's paper"


@pytest.mark.parametrize("page", ("a.html", "b.html"))
def test_a_page_says_its_numbers_are_quoted(page: str) -> None:
    """A number here is quoted from a proposal, not read from a committed grade: the page says so."""
    html = (STUDY / page).read_text()
    assert "quoted from the research summary" in html


# ---------------------------------------------------------------- the data


def test_the_content_map_is_closed() -> None:
    data = _content_map()
    angles = {a["id"] for a in data["angles"]}
    ids = [t["id"] for t in data["tests"]]
    assert len(ids) == len(set(ids)), "two tests share an id"
    assert len(angles) == len(data["angles"]), "two angles share an id"
    for angle in data["angles"]:
        for field in ("name", "question", "blurb"):
            assert angle.get(field), f"angle {angle['id']} has no {field}"
        assert any(t["angle"] == angle["id"] for t in data["tests"]), f"angle {angle['id']} has no test"
    for test in data["tests"]:
        assert test["angle"] in angles, f"{test['id']} names the unknown angle {test['angle']}"
        assert test.get("title"), f"{test['id']} has no title"
        assert test["status"].upper().startswith(STATUS_WORDS), f"{test['id']} has the status {test['status']!r}"
        assert test["from"], f"{test['id']} grew out of nothing"
        for parent in test["from"]:
            assert parent == "root" or parent in ids, f"{test['id']} grew out of the unknown {parent}"
        for field in ("what", "result"):
            assert test.get(field), f"{test['id']} has no {field}"
        assert len(test.get("stats", [])) <= 3, f"{test['id']} has more than three headline numbers"
        for stat in test.get("stats", []):
            assert stat.get("value") and stat.get("label"), f"{test['id']} has a number with no label"


# Words Alec had to decode before he could read the map (2026-12-23: "I spend
# more time trying to understand the metaphors than actually reading it").
# The map says what a thing is: a research area, an experiment, the loss, a
# comparison. None of these may come back into what a reader sees.
METAPHORS = (
    "floor", "leak", "ruler", "race", "moon", "planet", "orbit", "solar", "angle",
    "verdict", "ceiling", "lever", "yardstick", "clock", "dose", "screen",
)


def _read_aloud(markup: str) -> str:
    """What a reader gets from a piece of markup: its text, and what a screen reader says for it.

    In: HTML or SVG markup. Out: the text between the tags followed by every
    `aria-label`, space-separated. Class names and `data-` attributes keep
    the drawing's own names (`on-planet`, `data-angle`) and are not words a
    reader meets, so they are dropped with the tags.
    """
    spoken = re.findall(r'aria-label="([^"]*)"', markup)
    return " ".join([re.sub(r"<[^>]+>", " ", markup), *spoken])


def _shown_words() -> dict[str, str]:
    """The words a reader is shown that can be read off the files, keyed by where they come from.

    In: nothing. Out: `{place: text}` for the data's display fields (an
    area's name, question and blurb; an experiment's title, description,
    result, headline where it has one, number labels and chart names; the
    centre's note) and for what
    each of the three pages says inside its `<main>`. `line` and `numbers`
    are the proposal's own shorthand, kept as the source the plain words
    were written from, and are not shown. What `orbit.js` writes around
    these words is `_written_words`, which needs Node.
    """
    data = _content_map()
    shown = {"root.note": data["root"]["note"]}
    for angle in data["angles"]:
        for field in ("name", "question", "blurb"):
            shown[f"{angle['id']}.{field}"] = angle[field]
    for test in data["tests"]:
        for field in ("title", "what", "result"):
            shown[f"{test['id']}.{field}"] = test[field]
        if "headline" in test:
            shown[f"{test['id']}.headline"] = test["headline"]
        for i, stat in enumerate(test.get("stats", [])):
            shown[f"{test['id']}.stats[{i}]"] = stat["label"]
        for i, name in enumerate(test.get("figures", [])):
            shown[f"{test['id']}.figures[{i}]"] = name
    for page in PAGES:
        main = re.search(r"<main.*?</main>", (STUDY / page).read_text(), re.DOTALL).group(0)
        shown[page] = _read_aloud(main)
    return shown


def _says_a_metaphor(text: str) -> str | None:
    """The first of `METAPHORS` that `text` uses as a word, singular or plural, or None."""
    return next((word for word in METAPHORS if re.search(rf"\b{word}s?\b", text, re.IGNORECASE)), None)


def test_the_words_are_literal() -> None:
    for place, text in _shown_words().items():
        word = _says_a_metaphor(text)
        assert word is None, f"{place} says {word!r}: {text!r}"


def _written_markup() -> dict[str, str]:
    """Everything `orbit.js` writes into either study, as markup, without a browser.

    In: nothing. Out: `{place: markup}`: for each study the sky (the bodies'
    spoken names and tooltips) and the words at rest, then the focus scene
    of every research area in A and of every experiment in B, which between
    them hold every status name, the line under each result, the note under
    the pane and the links back. `orbit.js` exports the five functions that
    write that markup as `OrbitStudy.write`; they take data and return a
    string, so Node can run them with `self` standing in for the window.
    Skips the calling test where Node is not installed.
    """
    script = (
        "const page = { OrbitLayout: require('./layout.js'), CONTENT_MAP: require('./content-map.js') };"
        "require('vm').runInNewContext(require('fs').readFileSync('./orbit.js', 'utf8'), { self: page });"
        "const { write, FOCUS } = page.OrbitStudy; const L = page.OrbitLayout; const M = page.CONTENT_MAP;"
        "const A = L.layoutA(M); const B = L.layoutB(M);"
        "const out = { 'A sky': write.worldA(A), 'A at rest': write.wordsMarkup(A),"
        " 'B sky': write.worldB(B), 'B at rest': write.wordsMarkup(B) };"
        "for (const a of M.angles) out[`A #${a.id}`] = write.focusA(a.id, null, FOCUS.A);"
        "for (const t of M.tests) out[`B #${t.id}`] = write.focusB(t.id, FOCUS.B);"
        "console.log(JSON.stringify(out));"
    )
    out = _node(script)
    assert out.returncode == 0, f"orbit.js failed under Node:\n{out.stderr}"
    return json.loads(out.stdout)


def _written_words() -> dict[str, str]:
    """What a reader gets from each scene of `_written_markup`: `{place: text}`, through `_read_aloud`."""
    return {place: _read_aloud(markup) for place, markup in _written_markup().items()}


def test_what_the_script_writes_is_literal() -> None:
    """The words `orbit.js` adds are held to the same list as the data's and the pages'.

    The data and the three pages are checked by `test_the_words_are_literal`.
    The pane's own strings ("Follows from", "A measurement, not a
    comparison", the note under it, a status's plain name) live in
    `orbit.js`, and a metaphor written there would otherwise reach a reader
    unchecked.
    """
    written = _written_words()
    data = _content_map()
    scenes = 4 + len(data["angles"]) + len(data["tests"])
    assert len(written) == scenes, f"{len(written)} of the {scenes} scenes were written"
    for place, text in written.items():
        word = _says_a_metaphor(text)
        assert word is None, f"{place} says {word!r}: {text!r}"


def test_a_win_with_a_second_half_says_both() -> None:
    """A status that opens WIN and goes on to name a tie, a null or a loss is two results, and the pane says both.

    A body's colour and its one-word name are keyed on the first status
    word, so "WIN at equal hands, LEVEL at equal clock" is drawn and named
    as a win. Over the result the pane must not stop there: "Better" alone
    hides the half that decides whether the method is worth running. The
    words for both halves are the test's own `headline` in the data, where
    this can demand them, and not a match on how the status happens to
    phrase its second half, which fell back to "Better" without a word if
    the phrase was edited.
    """
    data = _content_map()
    written = _written_words()
    for test in data["tests"]:
        status = test["status"].upper()
        if not (status.startswith("WIN") and re.search(r"\b(LEVEL|NULL|NEGATIVE)\b", status)):
            continue
        assert test.get("headline"), f"{test['id']} is {test['status']!r} and has no headline that says both halves"
        for place in (f"A #{test['angle']}", f"B #{test['id']}"):
            assert test["headline"] in written[place], f"{place} does not print {test['id']}'s headline"


# -------------------------------------------------------------- the layout


def _scenes() -> dict:
    """Both layouts, computed by the page's own module under Node.

    In: nothing. Out: `{"A": Scene, "B": Scene}` as `layout.js` returns them:
    the stage size, the sun, the bodies and the label boxes in stage pixels.
    Skips the calling test where Node is not installed, and fails with the
    module's own message where it throws.
    """
    script = (
        "const L = require('./layout.js'); const M = require('./content-map.js');"
        "console.log(JSON.stringify({ A: L.layoutA(M), B: L.layoutB(M) }));"
    )
    out = _node(script)
    assert out.returncode == 0, f"layout.js failed under Node:\n{out.stderr}"
    return json.loads(out.stdout)


def _boxes_intersect(a: dict, b: dict, pad: float = 2.0) -> bool:
    """Whether two label boxes, each `{x, y, w, h}` from its top-left, come within `pad` px."""
    return not (
        a["x"] + a["w"] + pad <= b["x"]
        or b["x"] + b["w"] + pad <= a["x"]
        or a["y"] + a["h"] + pad <= b["y"]
        or b["y"] + b["h"] + pad <= a["y"]
    )


# Clear paper between a label's words and any body that is not its own. A
# label has no backing of its own (the rings run behind the words), so this
# is only the gap that keeps a word from touching a planet or a dot.
CLEAR = 8.0


def _reach(body: dict) -> float:
    """How far a body extends from its centre: its disc, or its ring of moons when it has one.

    In: a body `{r, ring?, moons?}` from the Scene. Out: pixels. In study A a
    planet's moons sit on a ring outside its disc, and a label that clears
    the disc can still land on a moon.
    """
    moons = body.get("moons") or []
    return body["ring"] + max(m["r"] for m in moons) if moons else body["r"]


def _box_hits_disc(box: dict, body: dict, pad: float = CLEAR) -> bool:
    """Whether a label box comes within `pad` px of a body, moons included."""
    nearest_x = min(max(body["x"], box["x"]), box["x"] + box["w"])
    nearest_y = min(max(body["y"], box["y"]), box["y"] + box["h"])
    return (nearest_x - body["x"]) ** 2 + (nearest_y - body["y"]) ** 2 < (_reach(body) + pad) ** 2


@pytest.mark.parametrize("which", ("A", "B"))
def test_no_label_overlaps_anything(which: str) -> None:
    scene = _scenes()[which]
    width, height = scene["width"], scene["height"]
    labels, bodies = scene["labels"], scene["bodies"]

    for label in labels:
        assert label["x"] >= 0 and label["y"] >= 0, f"label {label['id']} leaves the stage"
        assert label["x"] + label["w"] <= width and label["y"] + label["h"] <= height, f"label {label['id']} leaves the stage"
    for body in bodies:
        assert body["r"] <= body["x"] <= width - body["r"], f"body {body['id']} leaves the stage"
        assert body["r"] <= body["y"] <= height - body["r"], f"body {body['id']} leaves the stage"

    # A planet's name and the floor's label are as wide as their widest line
    # by construction; this binds on the column blocks of both studies, each
    # one column wide, where a long title would spill.
    for label in labels:
        for line in label["lines"]:
            assert line["w"] <= label["w"] + 0.5, f"{line['text']!r} is wider than {label['id']}'s box"

    for a, b in itertools.combinations(labels, 2):
        assert not _boxes_intersect(a, b), f"labels {a['id']} and {b['id']} overlap"
    # A label is exempt only from the one body it stands beside (the name
    # of a planet in A, the floor's own value); a column block, in either
    # study, stands beside nothing.
    for label in labels:
        for body in [*bodies, {**scene["sun"], "id": "sun"}]:
            if body["id"] in label["owns"]:
                continue
            assert not _box_hits_disc(label, body), f"label {label['id']} sits on body {body['id']}"
    for a, b in itertools.combinations(bodies, 2):
        gap = ((a["x"] - b["x"]) ** 2 + (a["y"] - b["y"]) ** 2) ** 0.5 - _reach(a) - _reach(b)
        assert gap >= 2, f"bodies {a['id']} and {b['id']} touch"


def test_a_sector_with_no_room_left_names_the_test_that_did_not_fit() -> None:
    """Study B's fan refuses a planet it cannot place clear of its own sector, by name.

    Eighty more tests finished on PCS's day are more than its ring holds.
    Before this the fan ran out of steps and drew the next planet on top of
    the last without a word; the overlap check above still failed, but on a
    pair of ids, not on the cause.
    """
    script = (
        "const L = require('./layout.js'); const M = require('./content-map.js');"
        "const seed = M.tests.find((t) => t.id === 'pcs');"
        "const crowd = Array.from({ length: 80 }, (_, i) => ({ ...seed, id: `crowd-${i}`, from: ['root'] }));"
        "L.layoutB({ ...M, tests: [...M.tests, ...crowd] });"
    )
    out = _node(script)
    assert out.returncode != 0, "layout B drew eighty tests on one day's ring without refusing"
    assert re.search(r"no room for crowd-\d+ in the sampling sector", out.stderr), out.stderr


@pytest.mark.parametrize("which", ("A", "B"))
def test_the_floor_is_smaller_than_every_planet_and_everything_is_named(which: str) -> None:
    """A planet is an angle in A and a test in B; A's moons are not planets and may be smaller."""
    data = _content_map()
    scene = _scenes()[which]
    sun = scene["sun"]["r"]
    for body in scene["bodies"]:
        assert body["r"] > sun, f"the floor ({sun}) is not smaller than {body['id']} ({body['r']})"

    drawn = {b["id"] for b in scene["bodies"]}
    words = " ".join(line["text"] for label in scene["labels"] for line in label["lines"])
    for angle in data["angles"]:
        assert angle["name"] in words, f"{which} never names the angle {angle['name']}"
        assert angle["question"] in words.replace("\n", " "), f"{which} never states {angle['name']}'s question"
    expected = {a["id"] for a in data["angles"]} if which == "A" else {t["id"] for t in data["tests"]}
    assert expected <= drawn, f"{which} draws no body for {sorted(expected - drawn)}"
    for test in data["tests"]:
        assert test["title"] in words, f"{which} never names the test {test['title']}"


def test_study_a_lists_every_experiment_beside_its_map() -> None:
    """Study A reads without a click: its areas and all their experiments stand in lists beside the map.

    Alec, 2026-12-23, of study B's side columns: "I like how I don't
    directly have to click in order to see all the titles and the topics
    within each section." The chosen study had only the first experiments
    of each area and "+ n more". It now carries B's lists: a block per
    area, in the order the areas began, with a row per experiment that
    names it, dates it and shows its result. Each planet keeps its own
    name beside it, so a block and its planet can be matched by eye.
    """
    data = _content_map()
    scene = _scenes()["A"]
    columns = [label for label in scene["labels"] if label.get("kind") == "column"]
    assert [c["id"] for c in columns] == [f"column:{b['id']}" for b in scene["bodies"]], (
        "the lists, read down the left column and then the right, do not follow the planets' order, innermost first: "
        "`A.place` in layout.js has to list every left-column area before the first right-column one"
    )
    rows = [line for c in columns for line in c["lines"] if line["role"] == "row"]
    assert sorted(r["test"] for r in rows) == sorted(t["id"] for t in data["tests"]), "a list is missing an experiment, or has one twice"
    for row in rows:
        assert row["status"] and row["date"], f"{row['test']}'s row has no result or no date"
    named = {label["owns"][0] for label in scene["labels"] if label.get("kind") == "planet"}
    assert named == {b["id"] for b in scene["bodies"]}, "a planet has no name beside it"
    # a list stands clear of the map: no part of any planet, out to its dots, enters a column
    for c in columns:
        for body in scene["bodies"]:
            assert not _box_hits_disc(c, body, pad=16.0), f"{c['id']} crowds the planet {body['id']}"


def test_study_a_gives_the_keyboard_one_stop_per_area() -> None:
    """In study A three links open one area; Tab stops at one of them, the planet.

    The planet in the sky, the name beside it and the name at the head of
    its block all go to `#<area>`. With all three in the tab order a
    keyboard met every area twice or three times over on the way to the 27
    rows. The planet is the stop (its spoken name carries the name, the
    question and the count); the two names are `tabindex="-1"`, which a
    pointer can still press. A row is the only link to its experiment and
    stays in the order. This is the tab order at rest and nothing more: the
    names are still links to a screen reader, and what `fence` does once
    the stage is zoomed needs a document, which Node does not have.

    The two names are also where two of `PRESSABLES` land: `.planet-name`
    is the link beside the planet and `.label a.name` the one at the head
    of the block. Each class is read off the markup here, so a press rule
    cannot be left styling a class that is no longer written.
    """
    data = _content_map()
    written = _written_markup()
    links = re.findall(r"<a\b[^>]*>", written["A at rest"])
    for angle in data["angles"]:
        mine = [a for a in links if f'href="#{angle["id"]}"' in a]
        assert len(mine) == 2, f"{angle['id']} has {len(mine)} name links among the words, not the two it is drawn with"
        for a in mine:
            assert 'tabindex="-1"' in a, f"a name link to {angle['id']} is a second tab stop for it: {a}"
        assert sum(bool(re.search(r'class="label planet-name[ "]', a)) for a in mine) == 1, (
            f"{angle['id']} has no `.planet-name` link beside its planet, the class its press is written for: {mine}"
        )
        assert sum('class="name"' in a for a in mine) == 1, (
            f"{angle['id']}'s block has no `a.name` link at its head, the class its press is written for: {mine}"
        )
        (planet,) = re.findall(rf'<a\b[^>]*href="#{angle["id"]}"[^>]*>', written["A sky"])
        assert "tabindex" not in planet, f"{angle['id']}'s planet is out of the tab order at rest: {planet}"
    rows = [a for a in links if 'class="row"' in a]
    assert len(rows) == len(data["tests"]), f"{len(rows)} rows for {len(data['tests'])} experiments"
    for a in rows:
        assert "tabindex" not in a, f"a row is out of the tab order: {a}"


def test_a_row_keeps_its_dot_lit_while_the_pointer_stays_on_it() -> None:
    """At rest a hot dot on a planet's ring is `setHot`'s; the pane's hover handler leaves it alone.

    The stage's `mouseover` handler pairs a dot of the focused planet with
    its row in the reading pane, and begins by clearing every hot dot. It
    ran at rest too, where no planet is focused: a row in a side column lit
    its dot on entry (`setHot`), and the next `mouseover` inside the same
    row, the pointer crossing from the title to the date, put it out while
    the row stayed lit (seen in headless Chrome, 2026-12-23). The handler
    now returns at once unless the stage is zoomed.
    """
    script = (STUDY / "orbit.js").read_text()
    handler = re.search(r"stage\.addEventListener\('mouseover', \(e\) => \{\n(.*?)\n    \}\);", script, re.DOTALL)
    assert handler, "the stage's mouseover handler is gone, or is no longer written as one arrow function"
    first = handler.group(1).strip().splitlines()[0].strip()
    assert first == "if (!stage.classList.contains('zoomed')) return;", (
        f"the pane's hover handler runs at rest and clears the dot a row lit; it opens with {first!r}"
    )
    assert "all('.moon.hot')" in handler.group(1), "the handler no longer clears hot dots, so this test guards nothing"


# -------------------------------------------------------------- the motion


# Motion that runs past the chrome's 300 ms on purpose, each with its reason,
# found as a substring of the declaration's line. An entry that matches no
# line fails the test, the way a ghost in `EXPLANATORY` does. The scan reads
# numbers, so it sees the camera's 700 ms where `--t-camera` is declared and
# not where the token is used: the labels' transform runs `var(--t-camera)`
# too, and is held by `test_the_labels_ride_the_camera` instead.
SLOW_ON_PURPOSE = {
    "--t-camera: 700ms": "the camera's flight to a body: a thing moving while on screen that says where you went",
    "260ms var(--ease-out) 540ms": "the pane's fade is delayed so it arrives as the 700 ms camera lands",
    "visibility 0s 540ms": "the same delay, on the pane's visibility",
    "revolve 16s linear infinite": "a hovered planet's moons revolve at a constant rate for as long as it is pointed at",
}
PRESSABLES = (
    ".switch a", ".back", ".label .row", ".label a.name", ".planet-name",
    ".lineage a", ".siblings a", ".tests-list summary", ".choose a", ".body",
)


def _milliseconds(line: str) -> list[float]:
    """Every duration in one CSS line, in ms: `0.15s` is 150, `280ms` is 280."""
    return [float(n) * (1000 if unit == "s" else 1) for n, unit in re.findall(r"(?<![\w.-])(\d*\.?\d+)(ms|s)\b", line)]


def test_the_motion_follows_the_standard() -> None:
    css = (STUDY / "orbit.css").read_text()
    bare = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
    assert not re.search(r"transition:\s*all\b", bare), "transition: all"
    assert not re.search(r"\bease-in\b(?!-out)", bare), "ease-in delays the frame the user is watching"
    curves = re.findall(r"cubic-bezier\([^)]*\)", bare)
    assert len(curves) == 1 and re.search(r"--spring:\s*cubic-bezier", bare), (
        "the study owns one curve, the hover's overshoot, declared once as --spring"
    )

    gate = re.search(r"@media \(hover: hover\) and \(pointer: fine\)\s*\{(.*?)\n\}", bare, re.DOTALL)
    assert gate and "transform" in gate.group(1), "the hover's transform is not gated behind (hover: hover)"
    reduced = re.search(r"@media \(prefers-reduced-motion: reduce\)\s*\{(.*?)\n\}", bare, re.DOTALL)
    assert reduced, "no reduced-motion block"
    # outside those two blocks, nothing that is merely pointed at may move
    outside = bare.replace(gate.group(0), "").replace(reduced.group(0), "")
    for selector, body in re.findall(r"([^{}]+)\{([^{}]*)\}", outside):
        if ".hot" in selector or ":hover" in selector:
            assert "transform" not in body and "animation" not in body, f"{selector.strip()} moves on hover outside the gate"

    for selector in (".world", ".disc", ".moons", "[data-layout='B'] .body.hot .disc", ":active"):
        assert selector in reduced.group(1), f"reduced motion does not name {selector}"
    assert not re.search(r"\*\s*\{[^}]*none\s*!important", reduced.group(1)), "the nuclear reduced-motion rule"


def test_nothing_runs_past_300_ms_without_a_reason() -> None:
    bare = re.sub(r"/\*.*?\*/", "", (STUDY / "orbit.css").read_text(), flags=re.DOTALL)
    used = set()
    for line in bare.splitlines():
        if not any(ms > 300 for ms in _milliseconds(line)):
            continue
        reason = next((key for key in SLOW_ON_PURPOSE if key in line), None)
        assert reason, f"{line.strip()!r} runs past 300 ms and is not in SLOW_ON_PURPOSE"
        used.add(reason)
    assert used == set(SLOW_ON_PURPOSE), f"SLOW_ON_PURPOSE names motion that is gone: {sorted(set(SLOW_ON_PURPOSE) - used)}"


def _rule(css: str, selector: str) -> str:
    """The declarations of the rule whose selector is exactly `selector`, comments stripped.

    In: a stylesheet and a selector as written at the start of a line. Out:
    the text between its braces. Fails by name when the rule is gone, so a
    renamed class cannot turn a check into a pass.
    """
    bare = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
    match = re.search(r"(?:^|\n)" + re.escape(selector) + r"\s*\{([^}]*)\}", bare)
    assert match, f"no rule for {selector}"
    return match.group(1)


def test_the_labels_ride_the_camera() -> None:
    """A label belongs to its planet, so it travels with it.

    Two earlier versions kept the labels still: they faded in at their
    resting places, first early (on top of planets still in flight), then
    late (rigid, and popping in after the map had already arrived; Alec,
    2026-12-23: "the boxes are rigid in place and don't move and adapt as
    it zooms out"). The words layer now takes the world's own transform on
    the camera's own timing, so every label keeps its place beside its
    planet at every frame, in and out, and can never be on top of one: a
    uniform scale and shift keeps apart what was apart at rest.
    """
    css = (STUDY / "orbit.css").read_text()
    camera = r"transform\s+var\(--t-camera\)\s+var\(--ease-in-out\)"
    assert re.search(camera, _rule(css, ".world")), "the world's transform is not on the camera's timing"
    words = _rule(css, ".words")
    assert re.search(camera, words), "the labels' transform is not on the camera's timing"
    assert re.search(r"transform-origin:\s*0 0", words), "the labels scale about a different point than the world"
    assert re.search(camera, _rule(css, ".stage.zoomed .words")), "going in, the labels stop riding the camera"
    script = (STUDY / "orbit.js").read_text()
    aim = re.search(r"function aim\(transform\) \{(.*?)\n    \}", script, re.DOTALL)
    assert aim and "world.style.transform = transform" in aim.group(1) and "words.style.transform = transform" in aim.group(1), (
        "one function must give the world and the labels the same transform"
    )
    assert len(re.findall(r"\.style\.transform\s*=", script)) == 2, "a transform is set outside aim(), so the two can drift apart"


def _rules(css: str) -> list[tuple[list[str], str]]:
    """Every rule of a stylesheet as (its selectors, its declarations), comments stripped.

    In: a stylesheet. Out: one pair per innermost `{…}` block, in the
    sheet's order, the selector list split at its commas. A rule inside an
    `@media` block is returned like any other; the condition is dropped.
    """
    bare = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
    return [([s.strip() for s in selectors.split(",")], body) for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", bare)]


def test_a_deep_link_arrives_without_a_flight_or_a_fade() -> None:
    """A deep link's first paint is the focused view already: nothing flies and nothing fades.

    `route(true)` puts `cut` on the stage for two frames, and one rule turns
    the transitions off under it. That rule has to out-rank every zoomed
    rule that declares a transition for the same layer, and `.stage.cut
    .words` did not out-rank `.stage.zoomed .words`: three classes each, the
    zoomed rule later in the sheet. So the map cut to its planet while the
    labels stood at their resting places on top of it, fading for 200 ms and
    flying for 700 (seen frame by frame in headless Chrome, 2026-12-23).
    Every selector that declares a transition for the zoomed stage, whatever
    it goes on to name, is therefore answered in the cut rule by the same
    selector with `.cut` added to the stage: one class more, so it wins
    wherever either sits in the sheet. That covers the reduced-motion
    block's copies of the same selectors too, so a deep link under reduced
    motion skips their 200 ms fade as well. One selector is let off:
    `.stage.zoomed.travelling`, a flight between two bodies, which `route`
    never sets on a cut (`flying && !cut`).
    """
    rules = _rules((STUDY / "orbit.css").read_text())
    cut = [selectors for selectors, body in rules if ".stage.cut .world" in selectors]
    assert len(cut) == 1, "no single rule cuts the world's transition on a deep link"
    assert re.fullmatch(r"\s*transition:\s*none;\s*", next(body for selectors, body in rules if selectors == cut[0])), (
        "the cut rule does more, or less, than turn transitions off"
    )
    answered = set()
    for selectors, body in rules:
        if not re.search(r"(?<![\w-])transition\s*:", body):
            continue
        for selector in selectors:
            stage, _, rest = selector.partition(" ")
            if not stage.startswith(".stage") or ".zoomed" not in stage or ".cut" in stage or ".travelling" in stage:
                continue
            assert f".stage.cut{stage.removeprefix('.stage')} {rest}" in cut[0], (
                f"{selector} declares a transition the cut rule does not out-rank: it runs on a deep link's first paint"
            )
            answered.add(selector)
    assert {".stage.zoomed .words", ".stage.zoomed .focus"} <= answered, (
        f"the labels and the pane no longer declare a zoomed transition: {sorted(answered)}"
    )


def test_a_label_paints_nothing_behind_its_words() -> None:
    """The rings run unbroken behind a label: it has no backing to cut them (Alec, 2026-12-23).

    Read off every rule whose subject is the label's own box (`.label` or
    `.sun-label`, with any class or state on it, under any ancestor), so a
    backing that comes back as `.words .label` is refused like one on
    `.label`, and the check cannot pass by finding nothing: `.label` has to
    be among them. A label's lines and rows are not its box (the dot beside
    a row, in either study, is a filled `i`). Not held here, because they are not
    labels beside a planet: study B's ring names (`.ring-label`), each set
    on its own ring's line with paper behind it, and the back link, the
    lineage and the reading pane of the focused view.
    """
    boxes = {}
    for selectors, body in _rules((STUDY / "orbit.css").read_text()):
        for selector in selectors:
            subject = re.sub(r":not\([^)]*\)", "", re.split(r"[\s>+~]+", selector)[-1])
            if re.search(r"\.(?:label|sun-label)(?![\w-])", subject):
                boxes.setdefault(selector, []).append(body)
    assert ".label" in boxes, f"no rule for .label among {sorted(boxes)}"
    for selector, bodies in boxes.items():
        for body in bodies:
            painted = re.search(r"(?<![\w-])(background|outline|box-shadow)[\w-]*\s*:", body)
            assert not painted, f"{selector} paints behind its words ({painted.group(1)})"


def test_an_area_is_pale_and_an_experiment_is_solid() -> None:
    """Study A's two levels read apart by fill: the parent pale with an edge, the children solid.

    Both were ink, so a research area and a completed experiment looked
    like the same kind of thing at two sizes (Alec, 2026-12-23: "the
    hierarchies in the planets still feel unclear").
    """
    css = (STUDY / "orbit.css").read_text()
    area = _rule(css, ".stage[data-layout='A'] .disc")
    assert re.search(r"fill:\s*var\(--paper-[23]\)", area), "study A's area disc is not a pale fill"
    assert "stroke:" in area, "study A's area disc has no edge"
    assert re.search(r"fill:\s*var\(--ink\)", _rule(css, ".moon")), "an experiment's dot is not solid ink by default"


@pytest.mark.parametrize("selector", PRESSABLES)
def test_everything_pressable_has_a_press(selector: str) -> None:
    """`web/DESIGN.md`: a pressable shrinks to 0.95–0.98 on `:active`. A planet presses its disc."""
    bare = re.sub(r"/\*.*?\*/", "", (STUDY / "orbit.css").read_text(), flags=re.DOTALL)
    active = f"{selector}:active" + (" .disc" if selector == ".body" else "")
    rule = re.search(re.escape(active) + r"[^{]*\{[^}]*transform:\s*scale\((0\.\d+)\)", bare)
    assert rule, f"{selector} has no press"
    assert 0.95 <= float(rule.group(1)) <= 0.98, f"{selector} presses to {rule.group(1)}"
