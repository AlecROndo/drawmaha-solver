"""The research map at `/research`, and the study kept beside it, stay wired, closed and legible.

`web/research-studies/` holds two solar-system drawings of the research map.
`a.html` was study A and is the site's Research page now, served at
`/research`; `b.html` is study B, kept beside it, and `index.html` the page
that set the two side by side. Five things about them are not a matter of
taste, and this file holds them.

- **The surface is wired.** A page that the build does not copy, or that no
  rewrite reaches, is a page nobody can open.
- **The Research page is a page of the site and not a study.** `/research`
  opens the map; the map says nothing of being a study, offers no switch to
  study B and is not hidden from a search engine; it links the write-up it
  took the address from, now at `/mini-drawmaha`; and its top bar and
  footer say what every other page's do.
- **The data is closed.** Every test names an angle that exists and a parent
  that exists, so a page never draws half a system and stops.
- **Nothing overlaps.** The first round of concepts failed on exactly this:
  labels on labels, lines through words, a centre bigger than the planets.
  A label is held clear of every other label and of every other body out to
  its moons. An orbit's hairline is not a body: it runs behind a label's
  words, which have no backing (`test_a_label_paints_nothing_behind_its_words`).
  Study A's planets go round the centre while the page is at rest, so for
  it the rule is held at every moment of the turn, not at one pose
  (`test_nothing_overlaps_at_any_moment_of_the_turn`).
  The layout is a pure module, so the boxes it hands the page can be checked
  here, before a browser is opened. That check runs the module under Node
  and is skipped where Node is absent, so the default suite needs nothing new.
  The boxes are sized by `textWidth`, an estimate measured against Geist and
  Newsreader; a page painted in a fallback face is outside what this holds.

- **The charts are drawn from the data and nothing else.** `charts.js` is a
  pure module like the layout: a figure record in, SVG markup out. Every
  figure in the content map is drawn here under Node, parsed as XML, and
  held to one mark per series, a stated direction on an axis that has one,
  and no piece of text on another.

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
STATUS_WORDS = ("WIN", "NULL", "NEGATIVE", "SETTLED")
GENERATOR = "scripts/site/make_research_map.py"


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

    In: `script`, JavaScript that may `require('./layout.js')`,
    `require('./charts.js')` and `require('./content-map.js')`, and read
    `./orbit.js`. Out: the finished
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


# The page the Research tab opens, and the address of the write-up that had the tab before it.
MAP_PAGE = "a.html"
MAP_ROUTE = "/research"
WRITE_UP_ROUTE = "/mini-drawmaha"
SITE_TSX = ROOT / "web" / "rung0-viz" / "src" / "ui" / "site.tsx"


def _rewrites() -> dict[str, str]:
    """`{source: destination}` for every rewrite in `vercel.json`: the paths the deploy answers that are not files."""
    return {r["source"]: r["destination"] for r in json.loads((ROOT / "vercel.json").read_text())["rewrites"]}


def _main_of(page: str) -> str:
    """One page's `<main>` as markup, whitespace squashed: what the page itself says, without the chrome a script writes."""
    return re.sub(r"\s+", " ", re.search(r"<main.*?</main>", (STUDY / page).read_text(), re.DOTALL).group(0))


def test_the_research_tab_opens_the_map() -> None:
    """`/research`, the address the top bar's Research item links, is the map and not the rung-3 write-up.

    The map was built and merged as a study at `/research-studies/a.html`
    while `/research` went on opening the older write-up, so the live
    Research tab did not change (Alec, 2026-12-23: "why hasnt it updated").
    """
    assert _rewrites().get(MAP_ROUTE) == f"/research-studies/{MAP_PAGE}", f"{MAP_ROUTE} does not open the research map"
    assert (STUDY / MAP_PAGE).is_file()


def test_the_map_page_is_not_framed_as_a_study() -> None:
    """The Research page says nothing of being a study, has no switch to study B and may be indexed.

    The two pages that are still studies keep `noindex`: they are kept for
    Alec and are not pages of the site.
    """
    html = (STUDY / MAP_PAGE).read_text()
    title = re.search(r"<title>(.*?)</title>", html).group(1)
    said = f"{title} {_read_aloud(_main_of(MAP_PAGE))}"
    framed = re.search(r"\bstud(?:y|ies)\b", said, re.IGNORECASE)
    assert not framed, f"{MAP_PAGE} still calls itself a study: {said[max(0, framed.start() - 60):framed.end() + 60]!r}"
    assert "being decided" not in said, f"{MAP_PAGE} still says its layout is being decided"
    assert 'class="switch"' not in html, f"{MAP_PAGE} still offers the switch between the two studies"
    assert "/research-studies/b.html" not in html, f"{MAP_PAGE} still links study B"
    assert "noindex" not in html, f"{MAP_PAGE} is the Research page and still asks not to be indexed"
    for study in ("b.html", "index.html"):
        assert '<meta name="robots" content="noindex">' in (STUDY / study).read_text(), f"{study} is a study and lost its noindex"


def test_the_map_page_links_the_write_up() -> None:
    """The map names the write-up that `/research` used to open and links its new address, which reaches the rung-3 app.

    The write-up is the full account of the tabular and Deep CFR solves;
    with the Research tab on the map, this line and the footer are the two
    ways to it.
    """
    links = dict(re.findall(r'<a href="([^"]+)">(.*?)</a>', _main_of(MAP_PAGE)))
    assert links.get(WRITE_UP_ROUTE) == "Mini-drawmaha, solved", f"{MAP_PAGE} does not link the write-up by its title: {links}"
    assert _rewrites().get(WRITE_UP_ROUTE) == "/rung3/index.html", f"{WRITE_UP_ROUTE} does not reach the rung-3 app"


def _forwarded() -> re.Pattern[str]:
    """The fragments the map page sends on to the rung-3 app: the pattern its head script tests `location.hash` against.

    In: nothing; reads the one inline script in the map page's `<head>`.
    Out: that script's regular expression, compiled (it uses nothing the
    two languages read differently). The script must hand the fragment,
    unchanged, to the write-up's address with `location.replace`, so Back
    does not return to the forwarder.
    """
    head = (STUDY / MAP_PAGE).read_text().split("</head>")[0]
    script = re.search(r"<script>(.*?)</script>", head, re.DOTALL)
    assert script, f"{MAP_PAGE} forwards nothing before it draws"
    rule = re.fullmatch(
        rf"if \(/(.+)/\.test\(location\.hash\)\) location\.replace\('{WRITE_UP_ROUTE}' \+ location\.hash\);", script[1].strip()
    )
    assert rule, f"the forwarder is not one test of the hash and one replace to {WRITE_UP_ROUTE}: {script[1]}"
    return re.compile(rule[1])


@pytest.mark.parametrize("old", ("#ch-05", "#ch-09", "#research", "#play", "#learn", "#learn/versus/deep-pi"))
def test_a_link_to_the_old_research_address_is_sent_on(old: str) -> None:
    """`/research` was the rung-3 app until 2026-12-23; a link shared before then still reaches what it named.

    Two kinds of fragment were good there: a chapter of the write-up
    (`#ch-05`, the ids in `ResearchTab.tsx`) and a tab of the app with its
    view (`#play`, `#learn/versus/deep-pi`), which `learn.ts` still reads
    at any of its paths, the hash winning over the path. On the map
    neither names anything, so the reader would land on the whole map with
    no sign of what they followed. The page sends both on to the write-up's
    address before anything is drawn, fragment kept, and the app opens the
    chapter or the tab from there.
    """
    assert _forwarded().match(old), f"/research{old} would open the whole map"
    chapters = re.findall(r"id: '(ch-\d+)'", (ROOT / "web/rung3-viz/src/ui/ResearchTab.tsx").read_text())
    assert chapters and all(_forwarded().match(f"#{c}") for c in chapters), chapters


def test_nothing_on_the_map_is_sent_away() -> None:
    """No area's or experiment's own link is forwarded, nor the bare address: an id that began `ch-1` would vanish from the map."""
    content = _content_map()
    for record in [*content["angles"], *content["tests"]]:
        assert not _forwarded().match(f"#{record['id']}"), f"#{record['id']} is forwarded off the map"
    assert not _forwarded().match("") and not _forwarded().match("#")


def test_the_map_page_names_its_one_address() -> None:
    """The file is served at `/research` and, because the build copies the directory, at its own path; it says which is the page."""
    head = (STUDY / MAP_PAGE).read_text().split("</head>")[0]
    assert f'<link rel="canonical" href="{MAP_ROUTE}">' in head


@pytest.mark.parametrize("page", ("b.html", "index.html"))
def test_a_study_links_the_research_page_where_it_means_a(page: str) -> None:
    """Study B's switch and the chooser's card open `/research` for A: the page has one address a reader is sent to."""
    html = (STUDY / page).read_text()
    assert f'href="/research-studies/{MAP_PAGE}"' not in html, f"{page} still links the map at its file's address"
    assert f'<a href="{MAP_ROUTE}"' in html, f"{page} no longer links the map"


def test_the_chooser_says_a_is_the_research_page() -> None:
    assert "is now the Research page" in _main_of("index.html"), "index.html still presents A as a candidate"


def _tsx_href(expr: str) -> str:
    """A JSX href of `site.tsx` (`REPO`, `` `${HOME}/solver` ``) as a static page writes it: root-relative, or the repo's URL.

    Restated from `tests/test_cover_page.py`, which test modules here do not import.
    """
    repo = re.search(r"const REPO = '([^']+)'", SITE_TSX.read_text()).group(1)
    expr = expr.strip().strip("`'\"")
    if expr == "REPO":
        return repo
    return expr.replace("${REPO}", repo).replace("${HOME}", "") or "/"


def test_the_map_pages_chrome_is_the_sites() -> None:
    """`chrome.js` is a third copy of the top bar and footer; its links are `site.tsx`'s, label and destination, in order.

    The generated pages are held to `site.tsx` by `tests/test_cover_page.py`.
    This copy is written by hand and was held by nothing, so a link moved in
    the other two (the footer's write-up, when `/research` became the map)
    would have gone on pointing at the old address here. Research is the
    current item on all three pages.
    """
    source = SITE_TSX.read_text()
    want_nav = [
        (_tsx_href(href), label)
        for label, href in re.findall(r"\{\s*id:\s*'\w+',\s*label:\s*'([^']+)',\s*href:\s*(`[^`]+`|'[^']+')\s*\}", source)
    ]
    footer = re.search(r"<footer>(.*?)</footer>", source, re.DOTALL).group(1)
    want_links = [
        (_tsx_href(href), re.sub(r"\s+", " ", label).strip())
        for href, label in re.findall(r"<li>\s*<a\s+href=\{(`[^`]*`|\w+)\}\s*>(.*?)</a>\s*</li>", footer, re.DOTALL)
    ]
    assert want_nav and want_links, "site.tsx's NAV or footer links stopped matching"

    chrome = (STUDY / "chrome.js").read_text()
    nav = re.search(r'<nav class="nav"[^>]*>(.*?)</nav>', chrome, re.DOTALL).group(1)
    got_nav = re.findall(r'<a class="navbtn" href="([^"]+)"[^>]*>(.*?)</a>', nav)
    assert got_nav == want_nav, f"chrome.js nav {got_nav} != site.tsx {want_nav}"
    got_links = re.findall(r'<li><a href="([^"]+)">(.*?)</a></li>', chrome)
    assert got_links == want_links, f"chrome.js footer links {got_links} != site.tsx {want_links}"
    assert re.findall(r'href="([^"]+)" aria-current="page"', nav) == [MAP_ROUTE], "chrome.js does not mark Research as the current item"


@pytest.mark.parametrize("page", PAGES)
def test_the_pages_link_the_theme(page: str) -> None:
    html = (STUDY / page).read_text()
    for href in ('href="/theme.css"', 'href="/fonts.css"', 'src="/chip.js"'):
        assert href in html, f"{page} does not link {href}"
    assert "--paper:" not in html, f"{page} declares the theme's paper instead of linking it"
    assert "--paper:" not in (STUDY / "orbit.css").read_text(), "orbit.css redeclares the theme's paper"


@pytest.mark.parametrize("page", ("a.html", "b.html"))
def test_a_page_says_its_numbers_are_read_from_committed_files(page: str) -> None:
    """Every number and chart is read from a committed result file by the generator: the page says so, and by what.

    The studies once quoted a proposal and said that instead. A page that
    still says its numbers are quoted, or that its charts are not drawn, is
    now saying something false about itself.
    """
    html = (STUDY / page).read_text()
    main = re.sub(r"\s+", " ", re.search(r"<main.*?</main>", html, re.DOTALL).group(0))
    assert "read from a committed result file" in main, f"{page} does not say where its numbers come from"
    assert GENERATOR in main, f"{page} does not name the script that reads them"
    for stale in ("quoted", "not drawn", "not committed", "invented"):
        assert stale not in main, f"{page} still says {stale!r}"


def test_the_pane_says_its_numbers_are_read_from_committed_files() -> None:
    """The same sentence closes the reading pane of every area in A and every experiment in B."""
    for place, markup in _written_markup().items():
        if "#" not in place:
            continue
        text = re.sub(r"\s+", " ", _read_aloud(markup))
        assert "read from a committed result file" in text and GENERATOR in text, f"{place} does not say where its numbers come from"


@pytest.mark.parametrize("page", PAGES)
def test_a_page_counts_what_the_map_holds(page: str) -> None:
    """A count a page states in its own words ("13 experiments", "5 research areas") is the map's count.

    The head of each page is written by hand, and the map under it is
    generated: an experiment added to a module would otherwise leave the
    heading a number behind. The centre's value is not typed on any page
    for the same reason; it is drawn from the data.
    """
    data = _content_map()
    html = (STUDY / page).read_text()
    for said, noun in re.findall(r"(\d+) (experiments|research areas)\b", html):
        held = len(data["tests"]) if noun == "experiments" else len(data["angles"])
        assert int(said) == held, f"{page} says {said} {noun}; the map holds {held}"
    assert re.search(r"\d+ experiments", html), f"{page} no longer states how many experiments the map holds"
    assert data["root"]["value"] not in re.search(r"<main.*?</main>", html, re.DOTALL).group(0), (
        f"{page} types the centre's value by hand; the map draws it from the data"
    )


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
        assert test["status"] in STATUS_WORDS, f"{test['id']} has the status {test['status']!r}"
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", test["date"]), f"{test['id']} has the date {test['date']!r}"
        assert test["seeds"] >= 1, f"{test['id']} rests on no seed"
        assert test["from"], f"{test['id']} grew out of nothing"
        for parent in test["from"]:
            assert parent == "root" or parent in ids, f"{test['id']} grew out of the unknown {parent}"
        for field in ("method", "what", "result", "headline"):
            assert test.get(field), f"{test['id']} has no {field}"
        assert len(test.get("stats", [])) <= 3, f"{test['id']} has more than three headline numbers"
        for stat in test.get("stats", []):
            assert stat.get("value") and stat.get("label"), f"{test['id']} has a number with no label"
        assert len(test.get("why", [])) <= 2, f"{test['id']} argues for more than two paragraphs"
        assert test["cites"], f"{test['id']} cites no paper"
        for cite in test["cites"]:
            assert cite["authors"] and cite["year"] and cite["title"] and cite["venue"], f"{test['id']} has a half-written citation"
        assert 1 <= len(test["figures"]) <= 3, f"{test['id']} has {len(test['figures'])} figures"
        for i, fig in enumerate(test["figures"]):
            where = f"{test['id']} figure {i + 1}"
            assert fig["title"] and fig["sources"], f"{where} has no title or names no source file"
            assert fig["kind"] in ("line", "bars"), f"{where} is a {fig['kind']!r}"
            assert (fig["kind"] == "bars") == (fig["x"]["scale"] == "band"), f"{where}: a bar chart has a band x axis and a line chart a numeric one"
            assert fig["y"]["scale"] in ("log", "linear") and fig["x"]["scale"] in ("log", "linear", "band"), f"{where} has an unknown scale"
            assert fig["series"] and all(s["points"] for s in fig["series"]), f"{where} has a series with no points"
            assert fig["kind"] == "bars" or len(fig["series"]) <= 4, f"{where} draws more lines than the site's four series inks"
            for s in fig["series"]:
                assert s["tone"] in (1, 2, 3, 4), f"{where}: {s['name']!r} has tone {s['tone']}"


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
    area's name, question and blurb; an experiment's title, method,
    description, result, headline, stat values and labels,
    its argument's paragraphs, each figure's title, note, axis labels,
    series names and bar categories, and each citation's authors, title and
    venue; the centre's note) and for what each of the three pages says
    inside its `<main>`. Two fields are left out on purpose. A figure's
    `sources` are file paths, printed under the chart as paths: a file may
    be named `ceiling.json` and the page still says where a number came
    from. A citation's `cited_in` is the source file that makes the same
    citation and is not shown. What `orbit.js` writes around these words is
    `_written_words`, which needs Node.
    """
    data = _content_map()
    shown = {"root.note": data["root"]["note"]}
    for angle in data["angles"]:
        for field in ("name", "question", "blurb"):
            shown[f"{angle['id']}.{field}"] = angle[field]
    for test in data["tests"]:
        for field in ("title", "method", "what", "result"):
            shown[f"{test['id']}.{field}"] = test[field]
        shown[f"{test['id']}.headline"] = test["headline"]
        for i, stat in enumerate(test.get("stats", [])):
            shown[f"{test['id']}.stats[{i}]"] = f"{stat['value']} {stat['label']}"
        for i, paragraph in enumerate(test.get("why", [])):
            shown[f"{test['id']}.why[{i}]"] = paragraph
        for i, fig in enumerate(test["figures"]):
            where = f"{test['id']}.figures[{i}]"
            shown[f"{where}.title"] = fig["title"]
            shown[f"{where}.note"] = fig.get("note", "")
            shown[f"{where}.x"] = fig["x"]["label"]
            shown[f"{where}.y"] = fig["y"]["label"]
            for j, series in enumerate(fig["series"]):
                shown[f"{where}.series[{j}]"] = series["name"]
                if fig["kind"] == "bars":
                    shown[f"{where}.series[{j}].categories"] = " ".join(str(point[0]) for point in series["points"])
        for i, cite in enumerate(test["cites"]):
            shown[f"{test['id']}.cites[{i}]"] = " ".join((cite["authors"], cite["title"], cite["venue"]))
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
        "const page = { OrbitLayout: require('./layout.js'), OrbitCharts: require('./charts.js'), CONTENT_MAP: require('./content-map.js') };"
        "require('vm').runInNewContext(require('fs').readFileSync('./orbit.js', 'utf8'), { self: page });"
        "const { write, FOCUS } = page.OrbitStudy; const L = page.OrbitLayout; const M = page.CONTENT_MAP;"
        "const A = L.layoutA(M); const B = L.layoutB(M);"
        "const out = { 'A sky': write.worldA(A), 'A at rest': write.wordsMarkup(A),"
        " 'B sky': write.worldB(B), 'B at rest': write.wordsMarkup(B) };"
        "for (const a of M.angles) out[`A #${a.id}`] = write.focusA(a.id);"
        "for (const t of M.tests) out[`B #${t.id}`] = write.focusB(t.id, FOCUS.B);"
        "console.log(JSON.stringify(out));"
    )
    out = _node(script)
    assert out.returncode == 0, f"orbit.js failed under Node:\n{out.stderr}"
    return json.loads(out.stdout)


def _written_words() -> dict[str, str]:
    """What a reader gets from each scene of `_written_markup`: `{place: text}`, through `_read_aloud`.

    One thing a reader sees is dropped first: the paths under a chart
    ("Read from figures/rung3/vr/ceiling.json"), each written as `<code
    class="src">`. A path is a file's name, printed as a path, and is the
    one place a word from `METAPHORS` is let through
    (`test_a_source_path_is_printed_and_not_read_as_prose` holds that the
    paths are there and marked).
    """
    return {place: _read_aloud(re.sub(r'<code class="src">[^<]*</code>', " ", markup)) for place, markup in _written_markup().items()}


def test_what_the_script_writes_is_literal() -> None:
    """The words `orbit.js` adds are held to the same list as the data's and the pages'.

    The data and the three pages are checked by `test_the_words_are_literal`.
    The pane's own strings ("Follows from", "References", the note under
    it, a status's plain name) live in `orbit.js`, and the charts' own (a
    tick, a direction added to an axis) in `charts.js`; a metaphor written
    in either would otherwise reach a reader unchecked.
    """
    written = _written_words()
    data = _content_map()
    scenes = 4 + len(data["angles"]) + len(data["tests"])
    assert len(written) == scenes, f"{len(written)} of the {scenes} scenes were written"
    for place, text in written.items():
        word = _says_a_metaphor(text)
        assert word is None, f"{place} says {word!r}: {text!r}"


# What a reader is told each status means, as `orbit.js`'s `STATUS_NAME` has it, restated.
STATUS_NAMES = {"WIN": "Better", "NULL": "No real change", "NEGATIVE": "Worse", "SETTLED": "Completed"}


def test_a_headline_is_printed_over_its_result() -> None:
    """Every experiment's own `headline` is what the pane prints over its result; the status is a word in its meta line.

    A dot's colour and its one-word name are keyed on the status, so an
    experiment that lowered exploitability at equal hands and tied at equal
    training time is drawn and named as a win. Over the result the pane
    must not stop there: "Better" alone hides the half that decides whether
    the method is worth running. Every experiment therefore states its
    result in one line of its own, the generator refuses one that does not,
    and the pane has no status word to fall back on: the headline is the
    bold line of the result in both studies, and the status keeps its
    place beside the date ("Better · Dec 20 · 3 seeds").
    """
    data = _content_map()
    written = _written_markup()
    for test in data["tests"]:
        for place in (f"A #{test['angle']}", f"B #{test['id']}"):
            assert f'<p class="verdict"><b>{_esc(test["headline"])}</b>{_esc(test["result"])}</p>' in written[place], (
                f"{place} does not print {test['id']}'s headline over its result"
            )
        section = _section(written[f"A #{test['angle']}"], test["id"])
        assert re.search(rf'<span class="s">{STATUS_NAMES[test["status"]]} · ', section), f"{test['id']}'s meta line lost its status"
    script = (STUDY / "orbit.js").read_text()
    assert "function headline(" not in script, "orbit.js still chooses between a headline and a status word; every experiment has a headline"


def _esc(text: str) -> str:
    """A string as `orbit.js` writes it into markup: its `esc`, restated (`&`, `<`, `>` and `"` as entities)."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def _section(markup: str, test_id: str) -> str:
    """One experiment's part of study A's pane: the markup of its section, from its opening tag to the next section's."""
    start = markup.index(f'<section class="test" id="{test_id}"')
    end = markup.find('<section class="test"', start + 1)
    return markup[start : end if end != -1 else len(markup)]


def _area_tests(data: dict, angle_id: str) -> list[dict]:
    """An area's experiments in the content map's order, which is the order the map, the lists and the pane all use."""
    return [test for test in data["tests"] if test["angle"] == angle_id]


def test_a_focused_area_has_every_experiment_open() -> None:
    """Opened, an area shows all of its experiments, one section after another, with nothing folded.

    The pane was an accordion: one row open at a time, the first by
    default (Alec, 2026-12-23: "one starts open and its hard to go between
    them and unintuitive"). Each experiment is now a `<section>` carrying
    its id, in the map's order, with its head (status dot, title, and the
    meta line with status, date and seeds) and everything `testDetail`
    writes. No experiment is a `<details>`, and none is marked as the one
    opened by default. The only thing that still folds is a long list of
    source files under a chart.
    """
    data = _content_map()
    written = _written_markup()
    for angle in data["angles"]:
        scene = written[f"A #{angle['id']}"]
        tests = _area_tests(data, angle["id"])
        assert re.findall(r'<section class="test" id="([^"]+)" data-test="\1"', scene) == [test["id"] for test in tests], (
            f"{angle['id']}'s pane does not hold one section per experiment, in the map's order"
        )
        assert "data-default" not in scene and "<details data-test" not in scene, f"{angle['id']}'s pane still folds an experiment"
        assert set(re.findall(r"<details\b[^>]*>", scene)) <= {'<details class="fig-src">'}, f"{angle['id']}'s pane folds something other than a list of source files"
        for test in tests:
            head = re.search(r"<header class=\"test-head\">(.*?)</header>", _section(scene, test["id"]), re.DOTALL)
            assert head, f"{test['id']}'s section has no head"
            assert f'class="dot {test["status"].lower()}"' in head.group(1) and _esc(test["title"]) in head.group(1), f"{test['id']}'s head lost its dot or its title"


def test_the_contents_list_names_every_experiment_once_in_order() -> None:
    """Beside the pane a contents list links every experiment of the area, in the pane's order, before the pane.

    Alec, 2026-12-23: "i want a table of contents thing on the side where i
    can click to go between each one ... kinda like how in the live
    version". It is the live page's rail: the theme's `.rail`, a label and
    an ordered list of plain links to each section's id, so a click is a
    link like any other on the site (the browser scrolls to the section
    and the address names it) and the list reads as the same site. Each
    link carries the experiment's status dot and its title as the layout
    broke it. The list is written before the pane, so Tab reaches it first,
    and its links are in the tab order.
    """
    data = _content_map()
    written = _written_markup()
    for angle in data["angles"]:
        scene = written[f"A #{angle['id']}"]
        nav = re.search(r'<nav class="rail[^"]*" aria-label="Experiments in this area"[^>]*>(.*?)</nav>', scene, re.DOTALL)
        assert nav, f"{angle['id']}'s focused view has no contents list"
        assert scene.index(nav.group(0)) < scene.index('<article class="pane"'), f"{angle['id']}: the contents list is written after the pane it lists"
        links = re.findall(r"<a\b([^>]*)>(.*?)</a>", nav.group(1), re.DOTALL)
        tests = _area_tests(data, angle["id"])
        assert [re.search(r'href="#([^"]+)"', attrs).group(1) for attrs, _ in links] == [test["id"] for test in tests], (
            f"{angle['id']}'s contents list does not link each experiment once, in order"
        )
        assert "<ol>" in nav.group(1) and nav.group(1).count("<li>") == len(tests)
        for (attrs, inner), test in zip(links, tests):
            assert "tabindex" not in attrs, f"{test['id']}'s contents link is out of the tab order"
            assert f'class="dot {test["status"].lower()}"' in inner, f"{test['id']}'s contents link has no status dot"
            assert re.sub(r"<[^>]+>", " ", inner).split() == _esc(test["title"]).split(), f"{test['id']}'s contents link does not read its title: {inner}"


def test_the_current_section_is_the_last_one_reached() -> None:
    """Which experiment the reader is at: the last section whose top has crossed the reading line.

    The live page's rule (`currentSection` in rung3-viz's `contents.ts`),
    with one difference this page needs: above the first section the first
    is current, because an area just opened is about to be read from its
    first experiment and its list should say so. At the page's end the
    last section is current even when it is too short for its top to climb
    to the line. The choice is a pure function of the sections' tops, so
    it is held here without a browser.
    """
    line = 300
    cases = {
        "above the first section": ([560, 2400, 3900], False, 0),
        "the first section just reached": ([299, 2100, 3600], False, 0),
        "between two sections": ([-1800, 120, 1700], False, 1),
        "a top just below the line does not count": ([-1800, 301, 1700], False, 0),
        "past the last section's top": ([-5000, -3100, -40], False, 2),
        "a short last section, with the page at its end": ([-5000, -900, 420], True, 2),
        "the same tops before the page's end": ([-5000, -900, 420], False, 1),
        "no sections": ([], True, -1),
    }
    script = (
        f"const L = require('./layout.js'); const cases = {json.dumps(cases)};"
        f"console.log(JSON.stringify(Object.fromEntries(Object.entries(cases).map(([name, [tops, atEnd]]) => [name, L.currentSection(tops, {line}, atEnd)]))));"
    )
    out = _node(script)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    for name, (_, _, wanted) in cases.items():
        assert got[name] == wanted, f"{name}: section {got[name]} is current, not {wanted}"


def test_scrolling_moves_the_marker_and_not_the_address() -> None:
    """The contents list follows the scroll; the address changes only when a link is followed.

    This is the live rail's rule. A click on a contents link, or on a dot
    of the focused circle, is a navigation to that experiment's id: one
    history entry, as any link makes. Scrolling past a section marks it
    current and writes nothing to the history, so Back does not replay
    every section the reader scrolled through. Read off `orbit.js`: the
    function the scroll listener runs touches neither `history` nor
    `location`, and nothing in the file rewrites an entry in place any
    more (the accordion did, on every row opened).
    """
    script = (STUDY / "orbit.js").read_text()
    spy = re.search(r"\n    function spy\(\) \{\n(.*?)\n    \}\n", script, re.DOTALL)
    assert spy, "orbit.js has no spy(), the function that marks the section being read"
    assert "L.currentSection(" in spy.group(1), "spy() does not choose the section with the tested function"
    assert not re.search(r"\bhistory\b|location\.hash\s*=", spy.group(1)), "spy() writes to the address as the page scrolls"
    assert "replaceState" not in script, "something rewrites a history entry in place"
    assert re.search(r"addEventListener\('scroll', \w+, \{ passive: true \}\)", script), "the scroll listener is not passive"


def _focus_scenes() -> dict:
    """Study A's focused view of every area as `layout.js` lays it out, `{area id: scene}`, under Node."""
    script = (
        "const L = require('./layout.js'); const M = require('./content-map.js');"
        "console.log(JSON.stringify(Object.fromEntries(M.angles.map((a) => [a.id, L.focusA(M, a.id)]))));"
    )
    out = _node(script)
    assert out.returncode == 0, f"layout.js failed under Node:\n{out.stderr}"
    return json.loads(out.stdout)


def test_nothing_beside_the_pane_overlaps() -> None:
    """In the focused view the way back, the circle with its ring of dots and the contents list each have clear paper.

    All of it stands in the column left of the pane and stays in the window
    while the pane scrolls, so it must fit in the map's own height: a list
    that ran off the bottom would be cut and could not be scrolled to. Held
    for all five areas with the layout's own numbers: the circle's reach is
    its ring plus a dot's radius, which grows as the area has fewer
    experiments (the camera lands every area on one radius).
    """
    data = _content_map()
    scenes = _focus_scenes()
    assert set(scenes) == {angle["id"] for angle in data["angles"]}
    for area, scene in scenes.items():
        planet, back, contents = scene["planet"], scene["back"], scene["contents"]
        reach = {"x": planet["x"], "y": planet["y"], "r": planet["r"], "ring": planet["ring"], "moons": planet["moons"]}
        assert not _box_hits_disc(back, reach), f"{area}: the way back sits on the circle or its dots"
        assert not _box_hits_disc(contents, reach), f"{area}: the contents list sits on the circle or its dots"
        assert not _boxes_intersect(back, contents, pad=8.0), f"{area}: the contents list sits on the way back"
        outer = planet["ring"] + max(m["r"] for m in planet["moons"])
        assert planet["x"] - outer >= 0 and planet["x"] + outer + 16 <= scene["pane"], f"{area}: the circle leaves the column beside the pane"
        assert planet["y"] - outer >= 0, f"{area}: the circle is cut by the top of the map"
        for box in (back, contents):
            assert box["x"] >= 0 and box["x"] + box["w"] + 16 <= scene["pane"], f"{area}: {box} runs under the pane"
            assert box["y"] >= 0 and box["y"] + box["h"] <= scene["height"], f"{area}: {box} is cut by the map's height"
        assert [item["id"] for item in contents["items"]] == [test["id"] for test in _area_tests(data, area)]
        bottom = contents["head"]["h"]
        for item in contents["items"]:
            assert " ".join(item["parts"]) == item["title"], f"{item['id']}'s title lost words in wrapping"
            assert item["dy"] == bottom and item["h"] == 18 * len(item["parts"]) + 10, f"{item['id']}'s link is not as tall as its {len(item['parts'])} lines"
            assert item["w"] <= contents["w"] + 0.5, f"{item['id']}'s title is wider than the list"
            bottom += item["h"]
        assert bottom == contents["h"], f"{area}: the list's box is not the height of what it holds"
    written = _written_markup()
    for area, scene in scenes.items():
        for item in scene["contents"]["items"]:
            assert "<br>".join(_esc(part) for part in item["parts"]) in written[f"A #{area}"], f"{item['id']}'s contents link is not painted as the layout broke it"
        box = scene["contents"]
        assert f'style="left:{box["x"]}px;top:{box["y"]}px;width:{box["w"]}px"' in written[f"A #{area}"], f"{area}: the contents list is not set where the layout put it"



def test_an_experiment_reads_in_one_order() -> None:
    """Method, what was run, the result, its numbers, its charts, the argument, the papers: in that order.

    The order is the argument's: what the method is before what it did, the
    measurement before the explanation of it, and the sources last. Read
    off study A's pane for every experiment, by where each piece first
    appears in its section.
    """
    data = _content_map()
    written = _written_markup()
    for test in data["tests"]:
        section = _section(written[f"A #{test['angle']}"], test["id"])
        pieces = [("method", _esc(test["method"])), ("what", _esc(test["what"])), ("result", _esc(test["result"]))]
        if test.get("stats"):
            pieces.append(("stats", _esc(test["stats"][0]["label"])))
        pieces.append(("figures", "<svg"))
        if test.get("why"):
            pieces.append(("why", _esc(test["why"][0])))
        pieces.append(("cites", f"<cite>{_esc(test['cites'][0]['title'])}</cite>"))
        at = [(name, section.find(needle)) for name, needle in pieces]
        for name, index in at:
            assert index != -1, f"{test['id']}'s section has no {name}"
        assert [i for _, i in at] == sorted(i for _, i in at), f"{test['id']} reads out of order: {at}"
        assert section.count("<svg") == len(test["figures"]), f"{test['id']} draws {section.count('<svg')} of its {len(test['figures'])} figures"


def test_the_pane_carries_no_research_practice() -> None:
    """No pre-registration, placebo or equal-work line: the pane is the research (Alec, 2026-12-23).

    "i dont want the research practices here ... not the rules that you set
    beforehand". The strip under each result that listed them is gone. A
    seed count is a fact about the result and stays, in its own meta line
    beside its date.
    """
    data = _content_map()
    written = _written_words()
    for place, text in written.items():
        for practice in ("pre-regist", "preregist", "placebo", "written before the run", "random seed"):
            assert practice not in text.lower(), f"{place} says {practice!r}"
    for test in data["tests"]:
        seeds = f"{test['seeds']} seed{'' if test['seeds'] == 1 else 's'}"
        for place in (f"A #{test['angle']}", f"B #{test['id']}"):
            assert re.search(rf"· {seeds}\b", written[place]), f"{place} does not state that {test['id']} rests on {seeds}"


def test_a_citation_is_a_reference_with_its_link() -> None:
    """Each paper is printed as a reference, and an arXiv identifier is a link that opens beside the page.

    Authors, year, the title in italics, the venue; then `arXiv:<id>`
    linked to its abstract page in a new tab with `rel="noopener"`, so the
    map stays where it was. A paper with no arXiv listing may carry a `url`
    instead, and is then linked to that the same way, named for what the
    link opens: "PDF" for a `.pdf`, otherwise the site's host name. A paper
    with neither is printed with no link. `cited_in`, the source file that
    makes the same citation, is bookkeeping for another test and is not
    printed.
    """
    data = _content_map()
    written = _written_markup()
    linked = 0
    for test in data["tests"]:
        section = _section(written[f"A #{test['angle']}"], test["id"])
        for cite in test["cites"]:
            assert f"<cite>{_esc(cite['title'])}</cite>" in section, f"{test['id']}: {cite['title']!r} is not set as a title"
            assert _esc(cite["authors"]) in section, f"{test['id']}: a reference lost its authors"
            assert str(cite["year"]) in section and _esc(cite["venue"]) in section, f"{test['id']}: a reference lost its year or venue"
            if cite.get("arxiv"):
                link = re.search(rf'<a\b[^>]*href="https://arxiv\.org/abs/{re.escape(cite["arxiv"])}"[^>]*>([^<]*)</a>', section)
                assert link, f"{test['id']}: arXiv:{cite['arxiv']} is not linked to its abstract"
                assert 'target="_blank"' in link.group(0) and 'rel="noopener"' in link.group(0), f"{test['id']}: {link.group(0)} leaves the map"
                assert link.group(1) == f"arXiv:{cite['arxiv']}", f"{test['id']}: the link reads {link.group(1)!r}"
            elif cite.get("url"):
                linked += 1
                link = re.search(rf'<a\b[^>]*href="{re.escape(_esc(cite["url"]))}"[^>]*>([^<]*)</a>', section)
                assert link, f"{test['id']}: {cite['url']} is not linked"
                assert 'target="_blank"' in link.group(0) and 'rel="noopener"' in link.group(0), f"{test['id']}: {link.group(0)} leaves the map"
                host = re.match(r"https?://([^/]+)", cite["url"]).group(1)
                wanted = "PDF" if cite["url"].lower().split("?")[0].endswith(".pdf") else host
                assert link.group(1) == wanted, f"{test['id']}: the link to {cite['url']} reads {link.group(1)!r}, not {wanted!r}"
            else:
                assert "<a " not in section[section.index(f"<cite>{_esc(cite['title'])}</cite>") :].split("</li>")[0], (
                    f"{test['id']}: a reference with neither an arXiv identifier nor a url is linked to something"
                )
            if cite.get("cited_in"):
                assert cite["cited_in"] not in section, f"{test['id']} prints a citation's cited_in"
    assert "arxiv.org/abs/\"" not in "".join(written.values()), "a reference with no arXiv identifier was linked to nothing"
    assert linked, "no reference in the map carries a url in place of an arXiv identifier, so that half of this test holds nothing"


def test_a_source_path_is_printed_and_not_read_as_prose() -> None:
    """Under each chart the files it was read from are printed, each marked as a path.

    `_written_words` drops `<code class="src">` before the literal-words
    check, because a file may be named for a word the prose may not use.
    That exemption is only safe if every path is written that way and
    nothing else is: each of a figure's `sources` appears in its section
    once per figure that lists it, inside that element, after "Read from".
    """
    data = _content_map()
    written = _written_markup()
    for test in data["tests"]:
        section = _section(written[f"A #{test['angle']}"], test["id"])
        marked = re.findall(r'<code class="src">([^<]*)</code>', section)
        listed = [path for fig in test["figures"] for path in fig["sources"]]
        assert marked == listed, f"{test['id']} prints the paths {marked}, its figures list {listed}"
        assert section.count("Read from") == len(test["figures"]), f"{test['id']}: a chart does not say what it was read from"
        # more than four paths are a block of file names taller than the chart's own note: they fold under a
        # line that counts them, and are still in the page, one press away
        folded = re.findall(r'<details class="fig-src"><summary>Read from (\d+) result files</summary>', section)
        assert sorted(int(n) for n in folded) == sorted(len(fig["sources"]) for fig in test["figures"] if len(fig["sources"]) > 4), (
            f"{test['id']}: the figures with more than four source files are not the ones folded: {folded}"
        )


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


# How finely the turn of study A is sampled, in degrees. Between two samples
# nothing moves more than 0.6 px (the farthest corner of a name is under
# 280 px from the centre, and 280 px × half of 0.25° in radians is 0.61 px),
# which is inside the smallest clearance held below, 2 px.
TURN_STEP = 0.25


def _turn_of_study_a() -> dict:
    """Study A at every moment of its turn, from the page's own module under Node.

    In: nothing. Out: `{"scene": Scene, "poses": [{turn, bodies, names}]}`:
    the resting Scene of `layoutA` and `poseA` of it every `TURN_STEP`
    degrees from 0 to 360 inclusive. A pose's body is `[id, x, y]` (its
    centre) and a name `[id, x, y]` (its box's top-left); sizes do not
    change through the turn and are read off the Scene. Skips the calling
    test where Node is not installed.
    """
    script = (
        "const L = require('./layout.js'); const M = require('./content-map.js');"
        "const scene = L.layoutA(M); const poses = [];"
        f"for (let i = 0; i * {TURN_STEP} <= 360; i++) {{ const p = L.poseA(scene, i * {TURN_STEP});"
        " poses.push({ turn: p.turn, bodies: p.bodies.map((b) => [b.id, b.x, b.y]), names: p.names.map((n) => [n.id, n.x, n.y]) }); }"
        "console.log(JSON.stringify({ scene, poses }));"
    )
    out = _node(script)
    assert out.returncode == 0, f"layout.js failed under Node:\n{out.stderr}"
    return json.loads(out.stdout)


def test_nothing_overlaps_at_any_moment_of_the_turn() -> None:
    """Study A's map turns at rest, and the no-overlap rule holds through the whole turn, not at one pose.

    The five areas go round the centre together, each name upright under its
    own disc, and each area's ring of dots goes round its disc at a period
    of its own. So the check above, one resting pose with every dot where
    the layout first put it, is not enough: here the turn is sampled every
    `TURN_STEP` degrees, and a ring of dots is taken as the whole ring it
    sweeps (`_reach`: the disc out to its dots, at every bearing). At every
    sample a name clears every other name, every disc with its ring but
    the one it stands under (which it stays `A.nameGap` from), the centre
    with its faint ring, the centre's own label and both side columns; a
    disc with its ring clears every other, the centre's label and the
    columns; and nothing leaves the stage. The words in the side columns
    and at the centre do not move.

    The placement the map had before it turned (orbits 100 to 252 px, the
    names on one line on hand-picked sides) failed here 5.5° in, where
    "Network capacity" reached the centre's label, and then for most of
    the turn: names through neighbouring discs and through one another,
    the innermost disc over the centre's label, and the outermost disc and
    its name inside a side column for about 90° of every turn. So the
    orbits were drawn in to 134 to 222 px, the bearings spaced evenly and
    every name set under its disc, on two lines where it is long
    (`A.orbit`, `A.place` and `A.nameWidth` in layout.js).
    """
    turn = _turn_of_study_a()
    scene, poses = turn["scene"], turn["poses"]
    width, height, sun = scene["width"], scene["height"], scene["sun"]
    resting = {b["id"]: b for b in scene["bodies"]}
    boxes = {label["id"]: label for label in scene["labels"] if label["kind"] == "planet"}
    columns = [label for label in scene["labels"] if label["kind"] == "column"]
    (sun_label,) = [label for label in scene["labels"] if label["kind"] == "sun"]
    # orbit.js draws the centre's faint ring 7 px outside its disc; a name stays clear of the ring, not just the disc
    centre = {**sun, "id": "sun", "r": sun["r"] + 7}
    assert len(poses) == round(360 / TURN_STEP) + 1 and poses[0]["turn"] == 0 and poses[-1]["turn"] == 360

    def close(a: float, b: float) -> bool:
        return abs(a - b) < 1e-6

    # the turn starts from the resting Scene and comes back to it
    for pose in (poses[0], poses[-1]):
        for body_id, x, y in pose["bodies"]:
            assert close(x, resting[body_id]["x"]) and close(y, resting[body_id]["y"]), f"{body_id} at {pose['turn']}° is not where the Scene has it"
        for name_id, x, y in pose["names"]:
            assert close(x, boxes[name_id]["x"]) and close(y, boxes[name_id]["y"]), f"{name_id} at {pose['turn']}° is not where the Scene has it"

    for pose in poses:
        at = f"{pose['turn']}° into the turn"
        bodies = [{**resting[body_id], "x": x, "y": y} for body_id, x, y in pose["bodies"]]
        names = [{**boxes[name_id], "x": x, "y": y} for name_id, x, y in pose["names"]]
        assert {b["id"] for b in bodies} == set(resting) and {n["id"] for n in names} == set(boxes), f"{at}: a pose is missing a disc or a name"

        for body in bodies:
            orbit = scene["orbits"][body["orbit"]]["r"]
            assert close(((body["x"] - sun["x"]) ** 2 + (body["y"] - sun["y"]) ** 2) ** 0.5, orbit), f"{at}: {body['id']} has left its orbit"
            reach = _reach(body)
            assert reach <= body["y"] <= height - reach and reach <= body["x"] <= width - reach, f"{at}: {body['id']} leaves the stage"
            assert not _box_hits_disc(sun_label, body), f"{at}: {body['id']} runs over the centre's label"
            for column in columns:
                assert not _box_hits_disc(column, body, pad=16.0), f"{at}: {body['id']} runs into {column['id']}"
        for a, b in itertools.combinations(bodies, 2):
            gap = ((a["x"] - b["x"]) ** 2 + (a["y"] - b["y"]) ** 2) ** 0.5 - _reach(a) - _reach(b)
            assert gap >= 2, f"{at}: {a['id']} and {b['id']} touch"

        for name in names:
            (own,) = [b for b in bodies if b["id"] in name["owns"]]
            rest = resting[own["id"]]
            assert close(name["x"] - own["x"], boxes[name["id"]]["x"] - rest["x"]) and close(name["y"] - own["y"], boxes[name["id"]]["y"] - rest["y"]), (
                f"{at}: {name['id']} is not where it stands beside its disc at rest"
            )
            assert name["x"] >= 0 and name["y"] >= 0 and name["x"] + name["w"] <= width and name["y"] + name["h"] <= height, f"{at}: {name['id']} leaves the stage"
            for body in [*bodies, centre]:
                assert not _box_hits_disc(name, body), f"{at}: {name['id']} sits on {body['id']}"
            for still in [*columns, sun_label]:
                assert not _boxes_intersect(name, still, pad=CLEAR), f"{at}: {name['id']} runs into {still['id']}"
        for a, b in itertools.combinations(names, 2):
            assert not _boxes_intersect(a, b, pad=CLEAR), f"{at}: {a['id']} and {b['id']} overlap"


def test_a_name_too_wide_for_the_turn_is_set_on_two_lines() -> None:
    """A planet's name wider than `A.nameWidth` is broken at a space by the layout and painted as broken.

    A name on one line ("Variance reduction", 179 px) cannot go round: at
    the side of its orbit it would reach into a column, and no orbit
    narrow enough to stop that clears the centre's label. The layout breaks
    it into `parts`, sizes the box for those lines, and the page prints the
    same parts with a break between them, so the box the turn was checked
    with is the box that is painted.
    """
    scene = _scenes()["A"]
    words = _written_markup()["A at rest"]
    names = [label for label in scene["labels"] if label["kind"] == "planet"]
    assert any(len(label["lines"][0]["parts"]) > 1 for label in names), "no name is broken, so this test guards nothing"
    for label in names:
        (line,) = label["lines"]
        assert " ".join(line["parts"]) == line["text"], f"{label['id']} lost words in wrapping"
        assert label["h"] == line["lh"] * len(line["parts"]), f"{label['id']} is not as tall as its {len(line['parts'])} lines"
        assert "<br>".join(_esc(part) for part in line["parts"]) in words, f"{label['id']} is laid out on {len(line['parts'])} lines and not painted that way"


def test_a_sector_with_no_room_left_names_the_test_that_did_not_fit() -> None:
    """Study B's fan refuses a planet it cannot place clear of its own sector, by name.

    Eighty more tests finished on PCS's day are more than its ring holds
    (PCS is the public chance sampling experiment, id `pcs`, in the
    `sampling` area of the generated map).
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
    area, in the order the content map lists them, with a row per
    experiment that names it, dates it and shows its result. Each planet keeps its own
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


def test_a_long_title_wraps_inside_its_column() -> None:
    """A row's title that is wider than its column is broken there by the layout, and painted as broken.

    The titles are technical now and the longest run past the column. The
    layout wraps one into `parts`, sizes the row for that many lines, and
    the page prints those same parts with a break between them: the browser
    is never left to wrap a row by itself, so the box checked above is the
    box that is painted. Held on every row the map has, and on a title
    stretched well past any real one, so the check does not rest on the
    generated titles happening to be long.
    """
    scenes = _scenes()
    written = _written_markup()
    for which in ("A", "B"):
        for label in scenes[which]["labels"]:
            for line in label["lines"]:
                if line["role"] != "row":
                    continue
                assert " ".join(line["parts"]) == line["text"], f"{line['test']}'s row lost words in wrapping"
                assert line["h"] == 18 * len(line["parts"]) + 6, f"{line['test']}'s row is not as tall as its {len(line['parts'])} lines"
                assert "<br>".join(_esc(part) for part in line["parts"]) in written[f"{which} at rest"], (
                    f"{which}: {line['test']}'s row is laid out on {len(line['parts'])} lines and not painted that way"
                )

    script = (
        "const page = { OrbitLayout: require('./layout.js'), OrbitCharts: require('./charts.js'), CONTENT_MAP: require('./content-map.js') };"
        "require('vm').runInNewContext(require('fs').readFileSync('./orbit.js', 'utf8'), { self: page });"
        "const L = page.OrbitLayout; const M = page.CONTENT_MAP;"
        "const long = 'Exploitability-targeted sampling of information sets under a fixed traversal budget';"
        "const tests = M.tests.map((t, i) => (i === 0 ? { ...t, title: long } : t));"
        "const scene = L.layoutA({ ...M, tests });"
        "const row = scene.labels.flatMap((l) => l.lines.map((line) => ({ line, box: l.w }))).find((r) => r.line.text === long);"
        "console.log(JSON.stringify({ parts: row.line.parts, w: row.line.w, h: row.line.h, box: row.box, markup: page.OrbitStudy.write.wordsMarkup(scene) }));"
    )
    out = _node(script)
    assert out.returncode == 0, out.stderr
    row = json.loads(out.stdout)
    assert len(row["parts"]) >= 3 and row["w"] <= row["box"] + 0.5, f"a long title leaves its column: {row['parts']}, {row['w']} px in {row['box']}"
    assert f'height:{row["h"]}px' in row["markup"] and "<br>".join(row["parts"]) in row["markup"], "a title on three lines is not painted on three"


def test_study_a_gives_the_keyboard_one_stop_per_area() -> None:
    """In study A three links open one area; Tab stops at one of them, the planet.

    The planet in the sky, the name beside it and the name at the head of
    its block all go to `#<area>`. With all three in the tab order a
    keyboard met every area twice or three times over on the way to the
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
    """At rest a hot dot on a planet's ring is `setHot`'s; the focused view's hover handler leaves it alone.

    The stage's `mouseover` handler pairs a dot of the focused planet with
    its link in the contents list, and begins by clearing every hot dot. It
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
        f"the focused view's hover handler runs at rest and clears the dot a row lit; it opens with {first!r}"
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
    # study A's resting motion, by token and not by value: the periods are Alec's to tune in orbit.css alone
    "--t-system:": "the five areas go once round the centre together, slowly enough to be noticed and not watched",
    "--t-dots:": "an area's ring of dots goes once round its disc at rest, slower than the pointed-at 16 s",
    "--t-dots-step:": "how much longer each area further out takes, so that no two rings keep step",
}
PRESSABLES = (
    ".switch a", ".back", ".label .row", ".label a.name", ".planet-name",
    ".lineage a", ".siblings a", ".beside .rail a", ".fig-src summary", ".choose a", ".body",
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


# What turns while study A's map is at rest: the planets' group in the sky,
# the names' group over it, each name's own wrapper (turned back, so the
# words stay upright), and each planet's ring of dots.
TURNING = (".system", ".turn", ".upright", ".dots")


def _media(css: str, condition: str) -> str:
    """The inside of the one top-level `@media <condition>` block of a stylesheet, comments stripped.

    In: a stylesheet and the condition as written, parentheses included.
    Out: the text between the block's braces. Fails by name when the sheet
    has no such block or more than one: a second block could hold a rule
    the first one's test never reads.
    """
    bare = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
    found = re.findall(r"@media " + re.escape(condition) + r"\s*\{(.*?)\n\}", bare, re.DOTALL)
    assert len(found) == 1, f"{len(found)} blocks for @media {condition}, not one"
    return found[0]


def _seconds(css: str, token: str) -> float:
    """A duration token's value in seconds, read off its declaration (`--t-dots: 64s;` is 64.0)."""
    bare = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
    (line,) = re.findall(re.escape(token) + r":\s*([^;]+);", bare)
    (ms,) = _milliseconds(line)
    return ms / 1000


def test_the_map_turns_at_rest_only_where_motion_is_welcome() -> None:
    """Study A turns slowly at rest: declared under `no-preference` alone, `transform` only, `linear`, named as slow.

    Alec, 2026-12-23: the map "feels a bit static right now unless i click
    something". The planets now go round the centre together and each ring
    of dots round its planet. What is held here is how that is declared:

    - every resting animation is inside `@media (prefers-reduced-motion:
      no-preference)`, so under reduced motion nothing is running to be
      quieted, and the reduced block names the four selectors all the same,
      the way `web/DESIGN.md` asks of anything that pulses;
    - outside that block and the pointer's gate, no rule declares an
      animation at all;
    - the two keyframes move `transform` and nothing else, and the one that
      keeps a name upright is the exact reverse of the one that carries it;
    - a constant revolution is `linear` and `infinite`;
    - the periods are three tokens, declared once and named in
      `SLOW_ON_PURPOSE` by token, not by value, so tuning a period is one
      edit in `orbit.css`;
    - a ring of dots at rest is slower than the 16 s a pointed-at planet's
      ring runs at.
    """
    css = (STUDY / "orbit.css").read_text()
    bare = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
    rest = _media(css, "(prefers-reduced-motion: no-preference)")
    reduced = _media(css, "(prefers-reduced-motion: reduce)")
    gate = _media(css, "(hover: hover) and (pointer: fine)")

    declared = {selector: body for selectors, body in _rules(rest) for selector in selectors}
    carried = r"animation:\s*revolve\s+var\(--t-system\)\s+linear\s+infinite;"
    assert re.search(carried, declared.get(".system", "")), "the planets do not go round on --t-system, linear, for ever"
    assert re.search(carried, declared.get(".turn", "")), "the names do not go round on the planets' own declaration"
    assert re.search(r"animation:\s*revolve-back\s+var\(--t-system\)\s+linear\s+infinite;", declared.get(".upright", "")), (
        "a name is not turned back on the planets' period, so it would tip over as it goes round"
    )
    assert re.search(r"animation:\s*revolve\s+calc\([^;]*var\(--t-dots\)[^;]*\)\s+linear\s+infinite;", declared.get(".dots", "")), (
        "a ring of dots does not go round its planet on --t-dots, linear, for ever"
    )

    outside = bare
    for block in (rest, reduced, gate):
        outside = outside.replace(block, "")
    stray = re.search(r"(?<![\w-])animation[\w-]*\s*:[^;]*;", outside)
    assert not stray, f"an animation is declared outside the three motion blocks: {stray.group(0) if stray else ''}"
    quieted = {selector: body for selectors, body in _rules(reduced) for selector in selectors}
    for selector in TURNING:
        assert re.search(r"animation:\s*none", quieted.get(selector, "")), f"the reduced-motion block does not name {selector}"

    frames = dict(re.findall(r"@keyframes ([\w-]+)\s*\{((?:[^{}]*\{[^{}]*\})*)\s*\}", bare))
    assert set(frames) == {"revolve", "revolve-back"}, f"the sheet's keyframes are {sorted(frames)}"
    for name, body in frames.items():
        moved = set(re.findall(r"([\w-]+)\s*:", "".join(re.findall(r"\{([^{}]*)\}", body))))
        assert moved == {"transform"}, f"@keyframes {name} animates {sorted(moved)}, not transform alone"
    assert re.search(r"to\s*\{\s*transform:\s*rotate\(360deg\);\s*\}", frames["revolve"]), "revolve is not one full turn"
    assert re.search(r"to\s*\{\s*transform:\s*rotate\(-360deg\);\s*\}", frames["revolve-back"]), "revolve-back is not revolve reversed"

    for token in ("--t-system", "--t-dots", "--t-dots-step"):
        assert len(re.findall(re.escape(token) + r":", bare)) == 1, f"{token} is not declared exactly once"
        assert f"{token}:" in SLOW_ON_PURPOSE, f"{token} is not named in SLOW_ON_PURPOSE"
    assert _seconds(css, "--t-dots") > 16, "a ring of dots at rest is not slower than a pointed-at one"
    assert re.search(r"revolve 16s linear infinite", gate), "the pointed-at ring no longer runs at 16 s, the rate the line above compares with"


def test_the_turn_stops_for_a_pointer_and_for_an_open_area() -> None:
    """While anything is hot, or an area is open, the map holds where it is, and goes on from there afterwards.

    A target has to hold still under the pointer, the dashed connections a
    hot planet draws have to join the planets where they are, and in the
    focused view the ring of dots with its marked one has to stand still.
    `lit` is on the stage while anything is hot (a pointer or the keyboard
    on a planet, a name or a row) and `zoomed` while an area is open, so
    one rule pauses every turning thing under either: paused, not removed,
    which is what lets it resume from the same place. The camera then has
    to aim at where the planet stopped: `route` asks `poseA` for the pose
    at the turn the sky is painted at, and reads it before it clears what
    is hot, so the turn cannot run on between the reading and the pause.
    """
    css = (STUDY / "orbit.css").read_text()
    rest = _media(css, "(prefers-reduced-motion: no-preference)")
    paused = [selectors for selectors, body in _rules(rest) if re.fullmatch(r"\s*animation-play-state:\s*paused;\s*", body)]
    assert len(paused) == 1, "no single rule pauses the turn"
    for state in (".stage.lit", ".stage.zoomed"):
        for selector in TURNING:
            assert f"{state} {selector}" in paused[0], f"{selector} goes on turning under {state}"
    gate = _media(css, "(hover: hover) and (pointer: fine)")
    hot = {selector: body for selectors, body in _rules(gate) for selector in selectors}
    assert re.search(r"animation:\s*revolve 16s linear infinite paused;", hot.get(".moons", "")), (
        "a pointed-at ring's own spin is not held between visits, so it would jump back when the pointer leaves"
    )
    assert re.fullmatch(r"\s*animation-play-state:\s*running;\s*", hot.get(".body.hot .moons", "x")), "pointing at a planet no longer spins its ring"

    script = (STUDY / "orbit.js").read_text()
    route = re.search(r"\n    function route\(cut = false\) \{(.*?)\n    \}\n", script, re.DOTALL)
    assert route, "route() is gone, or is no longer written as one function"
    aimed = route.group(1)
    assert "whereNow(want.body)" in aimed, "the camera aims at a planet's resting place, not at where the turn has carried it"
    focused = aimed.split("const body = whereNow(want.body);", 1)
    assert len(focused) == 2 and "setHot(null)" in focused[1] and "classList.add('zoomed')" in focused[1], (
        "route reads where the planet is after it has cleared what is hot: the turn runs on for a moment in between"
    )
    where = re.search(r"function whereNow\(id\) \{(.*?)\n    \}", script, re.DOTALL)
    assert where and "L.poseA(scene, turnNow())" in where.group(1), "whereNow does not ask the layout for the pose at the painted turn"
    turn = re.search(r"function turnNow\(\) \{(.*?)\n    \}", script, re.DOTALL)
    assert turn and "getComputedStyle(system).transform" in turn.group(1), "the turn is not read off what is painted"


def test_the_turn_is_left_to_the_compositor() -> None:
    """At rest nothing in the turning group asks for a stroke of fixed width, which is what kept the turn on the main thread.

    The disc, the dots, the ring around a disc and the arcs are stroked
    with `vector-effect: non-scaling-stroke`, so that the camera's fourfold
    zoom does not thicken them. Chrome will not run a transform animation
    on the compositor for a group that holds such a stroke: traced in
    headless Chrome 159 on 2026-12-23, the turn restyled, laid out and
    repainted the sky sixty times a second, and with the strokes let go it
    did none of the three. They are only needed while the camera's scale is
    not 1. So `aim` keeps `away` on the stage from the moment the camera is
    sent to a body until its flight home has ended, and one rule, after
    every rule that asks for the fixed stroke, takes the request back
    inside the turning group whenever the stage is not `away`.

    The second thing that kept it there was the stage's own scaling. On a
    window narrower than the scene the stage is scaled by `zoom`, and
    Chrome runs no transform animation on the compositor inside an SVG
    whose zoom is not 1 (traced the same day at 1000 px: 60 restyles and
    120 paints a second, against none at 1440). So the sky undoes the
    stage's zoom on itself and is scaled by its viewBox instead: it fills
    the map's box, which is already the scaled size.
    """
    rules = _rules((STUDY / "orbit.css").read_text())
    asking = [i for i, (_, body) in enumerate(rules) if "non-scaling-stroke" in body]
    home = [i for i, (selectors, _) in enumerate(rules) if selectors == [".stage:not(.away) .system *"]]
    assert asking, "nothing asks for a fixed stroke any more, so this test guards nothing"
    assert len(home) == 1, "no single rule lets the turning group's strokes go while the camera is home"
    assert re.fullmatch(r"\s*vector-effect:\s*none;\s*", rules[home[0]][1]), "the rule does more, or less, than let the strokes go"
    assert home[0] > max(asking), "a rule after it asks for the fixed stroke again and wins on order"

    script = (STUDY / "orbit.js").read_text()
    aim = re.search(r"function aim\(transform\) \{(.*?)\n    \}", script, re.DOTALL)
    assert aim, "aim() is gone"
    sent, _, back = aim.group(1).partition("return;")
    assert "if (transform)" in sent and "stage.classList.add('away')" in sent, "sending the camera to a body does not mark the stage away"
    assert "stage.classList.remove('away')" in back and "flight.finished.then(home" in back, (
        "the stage stops being away before the flight home has landed, or never does"
    )
    assert script.count("classList.add('away')") == 1 and script.count("classList.remove('away')") == 1, "`away` is set somewhere other than aim()"

    css = (STUDY / "orbit.css").read_text()
    assert re.search(r"zoom:\s*var\(--k, 1\);", _rule(css, ".stage-inner")), "the stage is no longer scaled by zoom: --k, so the sky has nothing to undo"
    sky = _rule(css, ".sky")
    assert re.search(r"zoom:\s*calc\(1 / var\(--k, 1\)\);", sky), "the sky keeps the stage's zoom, and its turn goes back to the main thread on a narrow window"
    assert re.search(r"width:\s*100%;", sky) and re.search(r"height:\s*100%;", sky), "the sky does not fill the map's box, so its viewBox does not scale it to the stage"
    assert 'viewBox="0 0 ${scene.width} ${scene.height}"' in script, "the sky has no viewBox of the scene's size to be scaled by"


def test_the_sky_and_the_names_are_built_to_turn_together() -> None:
    """Study A's planets are in one group that turns about the centre, and each name in a wrapper that goes with its planet.

    The sky: every planet and every connection between two planets is
    inside `<g class="system">`, whose origin is the centre; the orbits and
    the centre are outside it (a circle about the centre looks the same
    turned). A planet's dots are in `.dots`, which goes round the planet at
    rest, around `.moons`, which spins under a pointer; both turn about the
    planet's centre. The words: one `.turn` at the centre holds an
    `.upright` per planet, set at the planet's offset from the centre, and
    the name inside it at its offset from the planet, so the three add up
    to the place the layout gave the name. The side columns and the
    centre's label are outside `.turn` and do not move. Study B has none of
    this.
    """
    scene = _scenes()["A"]
    written = _written_markup()
    sky, words = written["A sky"], written["A at rest"]
    sun = scene["sun"]

    system = re.search(r'<g class="system" style="transform-origin:([\d.]+)px ([\d.]+)px">(.*)</g>\s*$', sky, re.DOTALL)
    assert system, "the sky has no group that turns about the centre, or something is drawn after it"
    assert (float(system.group(1)), float(system.group(2))) == (sun["x"], sun["y"]), "the planets turn about a point that is not the centre"
    before = sky[: system.start()]
    assert before.count('class="orbit"') == len(scene["orbits"]) and 'class="sun"' in before, "an orbit or the centre is inside the turning group"
    assert 'class="body"' not in before and 'class="edge' not in before, "a planet or a connection is outside the turning group"
    for body in scene["bodies"]:
        origin = f'transform-origin:{body["x"]:.1f}px {body["y"]:.1f}px'
        assert re.search(rf'<g class="dots" style="{origin};--orbit:{body["orbit"]}"><g class="moons" style="{origin}">', sky), (
            f"{body['id']}'s dots are not in a ring that turns about its centre, around the group a pointer spins"
        )

    turn = re.search(r'<div class="turn" style="left:([\d.]+)px;top:([\d.]+)px">(.*?</a></div>)</div>', words, re.DOTALL)
    assert turn, "the words have no group that turns about the centre"
    assert (float(turn.group(1)), float(turn.group(2))) == (sun["x"], sun["y"]), "the names turn about a point that is not the centre"
    assert 'class="label column"' not in turn.group(3) and "sun-label" not in turn.group(3), "a column or the centre's label is inside the turning group"
    uprights = re.findall(r'<div class="upright" style="left:(-?[\d.]+)px;top:(-?[\d.]+)px"><a class="label planet-name[^"]*" href="#([\w-]+)"[^>]*style="left:(-?[\d.]+)px;top:(-?[\d.]+)px;', turn.group(3))
    assert [u[2] for u in uprights] == [b["id"] for b in scene["bodies"]], "not one upright name per planet, in the planets' order"
    labels = {label["owns"][0]: label for label in scene["labels"] if label["kind"] == "planet"}
    for (left, top, area, dx, dy), body in zip(uprights, scene["bodies"]):
        assert abs(sun["x"] + float(left) - body["x"]) < 0.01 and abs(sun["y"] + float(top) - body["y"]) < 0.01, f"{area}'s name does not turn back about its planet's centre"
        assert abs(body["x"] + float(dx) - labels[area]["x"]) < 0.01 and abs(body["y"] + float(dy) - labels[area]["y"]) < 0.01, f"{area}'s name is not painted where the layout put it"

    assert 'class="system"' not in written["B sky"] and 'class="turn"' not in written["B at rest"], "study B has been given the turn"


def test_a_connection_between_areas_never_crosses_the_centres_label() -> None:
    """The dashed arc from one planet to another bows away from the centre, clear of the centre's label at any turn.

    The arcs turn with the planets and the centre's label does not, so over
    a turn an arc passes every bearing of the centre: it is clear of the
    label through all of it exactly when its nearest point to the centre is
    farther out than the label's farthest corner. Each arc is read off the
    sky's markup (a quadratic, `M a Q c b`) and walked in 200 steps.
    """
    scene = _scenes()["A"]
    sky = _written_markup()["A sky"]
    sun = scene["sun"]
    (label,) = [item for item in scene["labels"] if item["kind"] == "sun"]
    far = max(((x - sun["x"]) ** 2 + (y - sun["y"]) ** 2) ** 0.5 for x in (label["x"], label["x"] + label["w"]) for y in (label["y"], label["y"] + label["h"]))
    arcs = re.findall(r'<path class="edge fed" data-ends="([\w-]+) ([\w-]+)" d="M([\d.]+),([\d.]+) Q([\d.]+),([\d.]+) ([\d.]+),([\d.]+)"/>', sky)
    assert arcs, "the sky draws no connection between two areas, so this test guards nothing"
    for start, end, *numbers in arcs:
        ax, ay, cx, cy, bx, by = map(float, numbers)
        nearest = min(
            (((1 - t) ** 2 * ax + 2 * t * (1 - t) * cx + t * t * bx - sun["x"]) ** 2 + ((1 - t) ** 2 * ay + 2 * t * (1 - t) * cy + t * t * by - sun["y"]) ** 2) ** 0.5
            for t in (i / 200 for i in range(201))
        )
        assert nearest >= far + CLEAR, f"the arc from {start} to {end} comes within {nearest:.0f} px of the centre, inside its label's {far:.0f} px"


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


# -------------------------------------------------------------- the charts


def _charts() -> dict:
    """Every figure in the content map, laid out and drawn by the page's own module under Node.

    In: nothing. Out: `{"<experiment id> figure <n>": {figure, layout,
    svg}}`: the figure record as the data holds it, what `charts.js`'s
    `layout` returns for it (the plot box, the ticks and every piece of
    text as a box in the chart's own pixels) and the SVG markup `draw`
    writes. Skips the calling test where Node is not installed.
    """
    script = (
        "const C = require('./charts.js'); const M = require('./content-map.js'); const out = {};"
        "for (const t of M.tests) t.figures.forEach((figure, i) => {"
        " out[`${t.id} figure ${i + 1}`] = { figure, layout: C.layout(figure), svg: C.draw(figure) }; });"
        "console.log(JSON.stringify(out));"
    )
    out = _node(script)
    assert out.returncode == 0, f"charts.js failed under Node:\n{out.stderr}"
    return json.loads(out.stdout)


def _draw(figure: dict) -> dict:
    """One figure record laid out and drawn by `charts.js` under Node: `{layout, svg}`, or `{error}` where it refuses."""
    script = (
        f"const C = require('./charts.js'); const figure = {json.dumps(figure)};"
        "try { console.log(JSON.stringify({ layout: C.layout(figure), svg: C.draw(figure) })); }"
        "catch (e) { console.log(JSON.stringify({ error: e.message })); }"
    )
    out = _node(script)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


SVG = "{http://www.w3.org/2000/svg}"


def test_every_figure_is_drawn_as_well_formed_svg_with_one_mark_per_series() -> None:
    """Each figure parses as XML and holds one group per series: one line in it, or one bar per category.

    The markup goes into the pane through `innerHTML`, where a stray `<` in
    a series name would be repaired by the browser into something else, in
    silence. Parsed strictly here, it cannot be malformed. A series is one
    `<g class="series tone-N" data-series="i">`, so the tone the data gives
    is the class the sheet colours, and nothing is drawn that the data does
    not hold. The groups are not in the data's order: the accent series,
    tone 2, is the experiment's subject and is painted last, so where it
    runs along another line it is the one on top.
    """
    import xml.etree.ElementTree as ET

    charts = _charts()
    assert len(charts) == sum(len(t["figures"]) for t in _content_map()["tests"])
    for where, chart in charts.items():
        figure = chart["figure"]
        root = ET.fromstring(chart["svg"])
        assert root.tag == f"{SVG}svg" and root.get("role") == "img", f"{where} is not an SVG image"
        assert root.get("aria-label"), f"{where} has no spoken name"
        groups = [g for g in root.iter(f"{SVG}g") if "series" in (g.get("class") or "").split()]
        assert len(groups) == len(figure["series"]), f"{where} draws {len(groups)} series of {len(figure['series'])}"
        assert sorted(int(g.get("data-series")) for g in groups) == list(range(len(groups))), f"{where}: a series is drawn twice or not at all"
        tones = [figure["series"][int(g.get("data-series"))]["tone"] for g in groups]
        assert 2 not in tones or tones[-1] == 2, f"{where}: the accent series is painted under another ({tones})"
        assert [t for t in tones if t != 2] == [s["tone"] for s in figure["series"] if s["tone"] != 2], f"{where}: the other series left the data's order"
        for group in groups:
            series = figure["series"][int(group.get("data-series"))]
            assert f"tone-{series['tone']}" in group.get("class").split(), f"{where}: {series['name']!r} is not drawn in tone {series['tone']}"
            lines = [e for e in group.iter(f"{SVG}path") if "line" in (e.get("class") or "").split()]
            bars = [e for e in group.iter(f"{SVG}rect") if "bar" in (e.get("class") or "").split()]
            if figure["kind"] == "line":
                assert len(lines) == 1 and not bars, f"{where}: {series['name']!r} is {len(lines)} lines"
                assert len(re.findall(r"[ML]", lines[0].get("d"))) == len(series["points"]), f"{where}: {series['name']!r} lost a point"
                bands = [e for e in group.iter(f"{SVG}path") if "band" in (e.get("class") or "").split()]
                assert len(bands) == (1 if series.get("band") else 0), f"{where}: {series['name']!r} has {len(bands)} shaded ranges"
            else:
                assert len(bars) == len(series["points"]) and not lines, f"{where}: {series['name']!r} is {len(bars)} bars for {len(series['points'])} values"
        for number in re.findall(r'(?<![\w-])(?:x|y|x1|x2|y1|y2|width|height|cx|cy|r)="([^"]*)"', chart["svg"]):
            assert re.fullmatch(r"-?\d+(\.\d+)?", number), f"{where} has the coordinate {number!r}"


def test_an_axis_with_a_better_direction_prints_it() -> None:
    """Where lower or higher is better, the chart says which, upright, in the axis's own label.

    The generator refuses an axis whose label leaves the direction out, and
    the drawing does not lean on that: `charts.js` adds the words to a
    label that lacks them, so a figure handed to it from anywhere reads the
    right way up. The y label is a line of text above the plot; nothing in
    a chart is rotated.
    """
    said = {"lower": "lower is better", "higher": "higher is better"}
    charts = _charts()
    directed = 0
    for where, chart in charts.items():
        text = re.sub(r"<[^>]+>", " ", chart["svg"])
        for axis in ("x", "y"):
            better = chart["figure"][axis].get("better")
            if better:
                directed += 1
                assert said[better] in text, f"{where}: the {axis} axis does not say that {better} is better"
        assert "rotate" not in chart["svg"] and "writing-mode" not in chart["svg"], f"{where} turns text on its side"
    assert directed, "no figure in the map has a better direction, so this test holds nothing"

    bare = {
        "title": "t", "kind": "line", "sources": ["a.json"], "note": "",
        "x": {"label": "hands per seat", "scale": "log", "better": None},
        "y": {"label": "exploitability, chips per hand", "scale": "log", "better": "lower"},
        "series": [{"name": "a", "tone": 1, "points": [[100_000, 1.0], [1_000_000, 0.5]], "band": []}],
    }
    drawn = _draw(bare)
    assert "exploitability, chips per hand (lower is better ↓)" in drawn["svg"], "a label with no direction was printed without one"


def _chart_boxes_touch(a: dict, b: dict, pad: float = 1.0) -> bool:
    """Whether two pieces of a chart's text, each `{x, y, w, h}` from its top-left, come within `pad` px."""
    return not (a["x"] + a["w"] + pad <= b["x"] or b["x"] + b["w"] + pad <= a["x"] or a["y"] + a["h"] + pad <= b["y"] or b["y"] + b["h"] + pad <= a["y"])


def test_no_text_in_a_chart_sits_on_other_text() -> None:
    """Every label, tick and value of every chart is clear of every other and inside the drawing.

    `charts.js` hands back each piece of text as a box in the chart's own
    pixels, sized by the same estimate the map's labels are (`textWidth`,
    at or above what Chrome paints in Geist). A line's name stands at its
    end, in the margin or beside its last point; where two lines end
    together their names are moved apart and each is joined to its line,
    so a name is never on another. Each line has exactly one, and each bar
    exactly one value.
    """
    for where, chart in _charts().items():
        figure, layout = chart["figure"], chart["layout"]
        texts = layout["texts"]
        for text in texts:
            assert text["x"] >= 0 and text["y"] >= 0 and text["x"] + text["w"] <= layout["width"] and text["y"] + text["h"] <= layout["height"], (
                f"{where}: {text['kind']} {text['text']!r} leaves the drawing"
            )
        for a, b in itertools.combinations(texts, 2):
            assert not _chart_boxes_touch(a, b), f"{where}: {a['kind']} {a['text']!r} sits on {b['kind']} {b['text']!r}"
        kinds = [text["kind"] for text in texts]
        if figure["kind"] == "line":
            named = sorted(text["text"] for text in texts if text["kind"] == "series")
            assert named == sorted(s["name"] for s in figure["series"]), f"{where}: the lines are named {named}"
        else:
            assert kinds.count("value") == sum(len(s["points"]) for s in figure["series"]), f"{where}: a bar has no value printed over it"
            categories = list(dict.fromkeys(str(point[0]) for s in figure["series"] for point in s["points"]))
            assert kinds.count("category") == len(categories), f"{where}: {kinds.count('category')} category names for {len(categories)} categories"
            if len(figure["series"]) > 1:
                assert kinds.count("legend") == len(figure["series"]), f"{where}: grouped bars with no key to their series"


def test_lines_that_end_together_keep_their_names_apart() -> None:
    """Four lines ending within a pixel of one another still get four names, none on another, each tied to its line."""
    hands = [100_000, 1_000_000, 10_000_000]
    figure = {
        "title": "t", "kind": "line", "sources": ["a.json"], "note": "",
        "x": {"label": "hands per seat", "scale": "log", "better": None},
        "y": {"label": "exploitability, chips per hand (lower is better ↓)", "scale": "log", "better": "lower"},
        "series": [
            {"name": f"variant {i}", "tone": i, "points": [[h, round(1.0 / (k + 1) + 0.0005 * i, 5)] for k, h in enumerate(hands)], "band": []}
            for i in (1, 2, 3, 4)
        ],
    }
    drawn = _draw(figure)
    names = [text for text in drawn["layout"]["texts"] if text["kind"] == "series"]
    assert len(names) == 4
    for a, b in itertools.combinations(names, 2):
        assert not _chart_boxes_touch(a, b), f"{a['text']!r} sits on {b['text']!r}"
    assert drawn["svg"].count('class="leader"') >= 2, "names moved off their lines' ends are not joined back to them"


def _line_crosses_box(p: dict, q: dict, box: dict, pad: float = 1.0) -> bool:
    """Whether the straight stroke from `p` to `q` (each `{x, y}`) passes within `pad` px of a box `{x, y, w, h}`.

    Liang and Barsky's clipping test: the stroke is cut down to the part
    inside each of the box's four edges in turn, and crosses the box if
    anything is left.
    """
    dx, dy = q["x"] - p["x"], q["y"] - p["y"]
    enter, leave = 0.0, 1.0
    for step, room in (
        (-dx, p["x"] - (box["x"] - pad)), (dx, box["x"] + box["w"] + pad - p["x"]),
        (-dy, p["y"] - (box["y"] - pad)), (dy, box["y"] + box["h"] + pad - p["y"]),
    ):
        if step == 0:
            if room < 0:
                return False
        elif step < 0:
            enter = max(enter, room / step)
        else:
            leave = min(leave, room / step)
    return enter <= leave


def _names_crossed(layout: dict) -> list[str]:
    """The series names of a laid-out line chart that some series' line runs through, each as "name by line"."""
    crossed = []
    for name in (text for text in layout["texts"] if text["kind"] == "series"):
        for series in layout["series"]:
            for p, q in zip(series["points"], series["points"][1:]):
                if _line_crosses_box(p, q, name):
                    crossed.append(f"{name['text']!r} by {series['name']!r}")
    return crossed


def test_a_lines_name_is_never_set_across_a_line() -> None:
    """A line's name stands on clear paper: no line of the chart, its own included, runs through it.

    Names in the right margin are clear by construction. A line that stops
    short of the others is named where it stops, inside the plot, which is
    where another line may be running: the name is then moved up or down
    until it is clear, or sent to the margin.
    """
    lines = {where: chart for where, chart in _charts().items() if chart["figure"]["kind"] == "line"}
    assert lines
    for where, chart in lines.items():
        crossed = _names_crossed(chart["layout"])
        assert not crossed, f"{where}: a name is set across a line: {crossed}"


def _line_figure(series: list[dict]) -> dict:
    """A line figure over log hands and linear exploitability holding `series`, each `{name, tone, points}`."""
    return {
        "title": "t", "kind": "line", "sources": ["a.json"], "note": "",
        "x": {"label": "hands per seat", "scale": "log", "better": None},
        "y": {"label": "exploitability, chips per hand (lower is better ↓)", "scale": "linear", "better": "lower"},
        "series": [{"band": [], **s} for s in series],
    }


def _name_and_end(drawn: dict, name: str) -> tuple[dict, dict, dict]:
    """A series' name box, the point its line ends at and the plot box, from a drawn figure's layout."""
    layout = drawn["layout"]
    box = next(text for text in layout["texts"] if text["kind"] == "series" and text["text"] == name)
    end = next(s for s in layout["series"] if s["name"] == name)["points"][-1]
    return box, end, layout["plot"]


def test_a_line_that_stops_short_is_named_where_it_stops() -> None:
    """A run stopped at 5M hands beside one taken to 20M is named at 5M, beside its last point, with nothing joining them.

    Every name used to stand in the right margin, so a line that ended
    early was joined to its name by a dotted stroke across the rest of the
    plot, and three such lines made a fan of them. The name now stands just
    right of where its line ends whenever that paper is clear and the name
    fits inside the plot.
    """
    drawn = _draw(_line_figure([
        {"name": "raw chips", "tone": 1, "points": [[1_000_000, 0.133], [2_000_000, 0.115], [5_000_000, 0.108]]},
        {"name": "÷ pot", "tone": 2, "points": [[1_000_000, 0.114], [2_000_000, 0.084], [5_000_000, 0.071], [10_000_000, 0.068], [20_000_000, 0.0685]]},
    ]))
    box, end, plot = _name_and_end(drawn, "raw chips")
    assert 4 <= box["x"] - end["x"] <= 16, f"the name starts {box['x'] - end['x']:.1f} px from its line's end"
    assert abs(box["y"] + box["h"] / 2 - end["y"]) <= 2, "the name is not level with its line's end"
    assert box["x"] + box["w"] <= plot["x"] + plot["w"], "the name runs out of the plot"
    assert 'class="leader"' not in drawn["svg"], "a name beside its own line's end is joined to it by a stroke it does not need"
    other, other_end, _ = _name_and_end(drawn, "÷ pot")
    assert other["x"] >= plot["x"] + plot["w"], "the line that reaches the plot's right edge is not named in the margin"


def test_a_name_another_line_runs_through_is_moved_clear_and_joined_to_its_line() -> None:
    """Where another line leaves from the very point a short line stops at, the short line's name steps off it.

    The 8,000-step run stops at 1M hands at the grade the 16,000-step run
    passes through on its way to 5M. A name set level with that point would
    have the longer line through it. It is moved until no line crosses it,
    stays inside the plot beside its own end, and a dotted stroke joins the
    two.
    """
    drawn = _draw(_line_figure([
        {"name": "8,000 steps", "tone": 3, "points": [[200_000, 0.30], [500_000, 0.17], [1_000_000, 0.135]]},
        {"name": "16,000 steps", "tone": 4, "points": [[100_000, 0.63], [500_000, 0.18], [1_000_000, 0.135], [2_000_000, 0.118], [5_000_000, 0.108]]},
    ]))
    assert not _names_crossed(drawn["layout"]), _names_crossed(drawn["layout"])
    box, end, plot = _name_and_end(drawn, "8,000 steps")
    assert 4 <= box["x"] - end["x"] <= 16 and box["x"] + box["w"] <= plot["x"] + plot["w"], "the name left its line's end for the margin"
    assert abs(box["y"] + box["h"] / 2 - end["y"]) > 2, "the name did not move, so the test's two lines no longer meet where it stands"
    assert drawn["svg"].count('class="leader"') == 1, "a name moved off its line's end is not joined back to it"


def test_a_name_too_long_for_the_room_beside_its_line_goes_to_the_margin() -> None:
    """A name that would run past the plot's right edge from where its line stops is set in the margin and joined to the line."""
    drawn = _draw(_line_figure([
        {"name": "Deep CFR exact average, raw regret targets", "tone": 3, "points": [[1_000_000, 0.133], [10_000_000, 0.108]]},
        {"name": "÷ pot", "tone": 2, "points": [[1_000_000, 0.114], [10_000_000, 0.068], [20_000_000, 0.0685]]},
    ]))
    box, end, plot = _name_and_end(drawn, "Deep CFR exact average, raw regret targets")
    assert box["x"] >= plot["x"] + plot["w"], "a name with no room beside its line was set inside the plot"
    assert drawn["svg"].count('class="leader"') == 1
    assert not _names_crossed(drawn["layout"])


def test_a_short_log_axis_still_has_three_ticks() -> None:
    """A log axis that spans less than a decade is ticked finer than 1, 2, 5, so a reader has more than its two ends."""
    figure = _line_figure([{"name": "a", "tone": 2, "points": [[1_000_000, 0.117], [5_000_000, 0.071], [20_000_000, 0.068]]},
                           {"name": "b", "tone": 4, "points": [[1_000_000, 0.198], [5_000_000, 0.175], [20_000_000, 0.191]]}])
    figure["y"]["scale"] = "log"
    ticks = [text["text"] for text in _draw(figure)["layout"]["texts"] if text["kind"] == "y-tick"]
    assert len(ticks) >= 3 and "0.1" in ticks and "0.2" in ticks, f"a log axis from 0.068 to 0.2 is ticked {ticks}"


def _bar_figure(series: list[dict], scale: str = "linear") -> dict:
    """A bar figure holding `series`, each `{name, tone, points}` with points `[category, value]`."""
    return {
        "title": "t", "kind": "bars", "sources": ["a.json"], "note": "",
        "x": {"label": "category", "scale": "band", "better": None},
        "y": {"label": "ratio", "scale": scale, "better": None},
        "series": [{"band": [], **s} for s in series],
    }


def test_bars_on_a_log_axis_stand_on_a_power_of_ten() -> None:
    """Bars over a log axis start from the power of ten under the smallest value, which is ticked.

    A bar is a length, and on a log axis a length needs a named foot. A
    variance ratio of 2 against one of 2,700 used to stand on an unnamed
    value just under 2, so the bar for 2 was a sliver and its height meant
    nothing. Standing on 1, each bar's height is its factor.
    """
    drawn = _draw(_bar_figure([{"name": "ratio", "tone": 2, "points": [["round 1", 3.31], ["draw", 2.0], ["round 2", 2730.0]]}], scale="log"))
    layout = drawn["layout"]
    ticks = {text["text"]: text["y"] + text["h"] / 2 for text in layout["texts"] if text["kind"] == "y-tick"}
    assert list(ticks) == ["1", "10", "100", "1k"], f"the log axis is ticked {list(ticks)}"
    assert abs(layout["zero"] - ticks["1"]) < 0.01, "the bars do not stand on the axis's lowest tick"
    heights = [bar["h"] for bar in layout["series"][0]["bars"]]
    decade = ticks["1"] - ticks["10"]
    assert abs(heights[1] - decade * 0.30103) < 0.5 and heights[2] > 3 * decade, f"the bars' heights are not their factors: {heights}"
    assert all(abs(bar["y"] + bar["h"] - layout["zero"]) < 0.01 for bar in layout["series"][0]["bars"])


def test_a_series_that_skips_a_category_leaves_its_place_empty() -> None:
    """A bar chart draws every category any series has; a series with no value there leaves a gap, not a shifted bar.

    No 3-layer network was trained at width 256, so that series has two
    bars and the 4-layer series three. The third group is still drawn,
    with the 4-layer bar in the 4-layer place: a bar's place in its group
    is its series, the same in every group, so a group is read the same
    way whether or not it is full.
    """
    drawn = _draw(_bar_figure([
        {"name": "3 hidden layers", "tone": 3, "points": [["64 units", 0.382], ["128 units", 0.243]]},
        {"name": "4 hidden layers", "tone": 1, "points": [["64 units", 0.375], ["128 units", 0.221], ["256 units", 0.152]]},
    ]))
    layout = drawn["layout"]
    kinds = [text["kind"] for text in layout["texts"]]
    assert [text["text"] for text in layout["texts"] if text["kind"] == "category"] == ["64 units", "128 units", "256 units"]
    assert kinds.count("value") == 5 and drawn["svg"].count('class="bar"') == 5 + 2, "a missing value was drawn, or a present one was not"
    three, four = (s["bars"] for s in layout["series"])
    centres = [text["x"] + text["w"] / 2 for text in layout["texts"] if text["kind"] == "category"]
    offsets = [round(bar["x"] + bar["w"] / 2 - centre, 2) for bar, centre in zip(four, centres)]
    assert len(set(offsets)) == 1 and offsets[0] > 0, f"the 4-layer bar is not in the same place in every group: {offsets}"
    assert round(three[0]["x"] + three[0]["w"] / 2 - centres[0], 2) == -offsets[0], "the two series do not stand either side of the group's centre"


def test_a_charts_note_and_sources_share_the_panes_measure() -> None:
    """The lines under a chart end where the body text ends, not at the pane's edge.

    A chart is drawn 640 px wide; the text around it is set to a measure of
    620. The note and the "Read from" line took the chart's width and ran
    20 px past every paragraph above and below them.
    """
    css = (STUDY / "orbit.css").read_text()
    measure = re.search(r"max-width:\s*(\d+px)", _rule(css, ".pane .what")).group(1)
    under = [body for selectors, body in _rules(css) if ".figs .fig-cap" in selectors and ".figs .fig-src" in selectors]
    assert under and f"max-width: {measure}" in under[0], f"a chart's note and sources are not set to the pane's measure of {measure}"


def test_a_hands_axis_reads_in_thousands_and_millions() -> None:
    """A log axis of hand counts is ticked at the decades and printed 100k, 1M, 10M."""
    figure = {
        "title": "t", "kind": "line", "sources": ["a.json"], "note": "",
        "x": {"label": "hands per seat", "scale": "log", "better": None},
        "y": {"label": "exploitability, chips per hand (lower is better ↓)", "scale": "log", "better": "lower"},
        "series": [{"name": "a", "tone": 2, "points": [[100_000, 2.0], [1_000_000, 0.4], [20_000_000, 0.068]], "band": []}],
    }
    layout = _draw(figure)["layout"]
    ticks = [text["text"] for text in layout["texts"] if text["kind"] == "x-tick"]
    assert ticks == ["100k", "1M", "10M"], f"the hands axis is ticked {ticks}"
    y = [text["text"] for text in layout["texts"] if text["kind"] == "y-tick"]
    assert "0.1" in y and "1" in y, f"the log exploitability axis is ticked {y}"


def test_bars_too_many_to_carry_their_values_are_refused_by_name() -> None:
    """A bar chart with no room for a value over each bar is refused, not drawn with the values dropped."""
    figure = {
        "title": "sixty bars", "kind": "bars", "sources": ["a.json"], "note": "",
        "x": {"label": "category", "scale": "band", "better": None},
        "y": {"label": "share", "scale": "linear", "better": None},
        "series": [{"name": f"s{j}", "tone": j + 1, "points": [[f"c{i}", 0.1234 + i] for i in range(20)], "band": []} for j in range(3)],
    }
    drawn = _draw(figure)
    assert "error" in drawn and "sixty bars" in drawn["error"], f"sixty bars were drawn without a word: {list(drawn)}"


def test_a_chart_is_coloured_by_the_series_tokens_alone() -> None:
    """Tones 1 to 3 are `--series-1/2/3` and the fourth is ink with a dash; no colour is written anywhere else.

    `web/AGENTS.md`: a chart's lines and bars read the series tokens. The
    module writes a tone as a class and no colour at all, and the sheet
    maps each class to its token, so a chart cannot drift from the theme.
    """
    module = (STUDY / "charts.js").read_text()
    code = re.sub(r"/\*.*?\*/", "", module, flags=re.DOTALL)
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(", code), "charts.js writes a colour of its own"
    assert not re.search(r"\b(?:fill|stroke)=\"(?!none\b)", code), "charts.js paints a mark inline instead of through a tone's class"
    css = re.sub(r"/\*.*?\*/", "", (STUDY / "orbit.css").read_text(), flags=re.DOTALL)
    chart_rules = [(selectors, body) for selectors, body in _rules(css) if any(".chart" in s for s in selectors)]
    assert chart_rules, "orbit.css has no rules for a chart"
    for selectors, body in chart_rules:
        assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(", body), f"{selectors} writes a colour instead of a token"
    for tone, token in ((1, "--series-1"), (2, "--series-2"), (3, "--series-3"), (4, "--series-1")):
        bodies = " ".join(body for selectors, body in chart_rules if any(f".tone-{tone}" in s for s in selectors))
        assert f"var({token})" in bodies, f"tone {tone} does not read {token}"
    fourth = " ".join(body for selectors, body in chart_rules if any(".tone-4" in s for s in selectors))
    assert "stroke-dasharray" in fourth, "the fourth series has no dash to tell it from the first"


def test_the_reading_pane_is_never_clipped() -> None:
    """The pane holds charts now and is far taller than the map: the page scrolls, and nothing cuts the pane off.

    It used to be a box the height of the map with a scroll bar of its own.
    Focused, it is now in the page's flow, and so is everything that holds
    it: the stage grows with it and the map stays beside it as the page
    scrolls. So no rule whose subject is the pane may give it a height, a
    bottom edge or an overflow; the stage and its inner box may not fix a
    height or hide what runs past the map's own; and the inner box is
    scaled to a narrow window by `zoom`, which lays it out at the scaled
    size. Under `transform: scale()` the box had to be taken out of the
    flow and measured, and the map stuck to the window at the scaled
    offset, drifting up the page as it scrolled (seen in headless Chrome
    at 1000 px, 2026-12-23).
    """
    css = (STUDY / "orbit.css").read_text()
    for selectors, body in _rules(css):
        for selector in selectors:
            if not re.search(r"\.pane(?![\w-])$", selector):
                continue
            for cut in ("overflow", "max-height", "bottom", "height"):
                assert not re.search(rf"(?<![\w-]){cut}(?:-[xy])?\s*:", body), f"{selector} sets {cut}: the pane is cut off or scrolls by itself"
    assert re.search(r"position:\s*relative", _rule(css, ".pane")), "the pane is taken out of the flow of the layer that holds it"
    assert re.search(r"position:\s*relative", _rule(css, ".stage.zoomed .focus")), "focused, the layer that holds the pane is not in the page's flow"
    for selector in (".stage", ".stage-inner"):
        box = _rule(css, selector)
        assert not re.search(r"(?<![\w-])(overflow(?:-[xy])?|height|max-height)\s*:", box), f"{selector} fixes a height or hides what runs past it"
        assert not re.search(r"position:\s*(absolute|fixed)", box), f"{selector} is out of the flow, so the page cannot grow with the pane"
    inner = _rule(css, ".stage-inner")
    assert re.search(r"zoom:\s*var\(--k", inner) and "transform" not in inner, "the stage is not scaled by zoom: under a transform the map does not stick where the window is"
