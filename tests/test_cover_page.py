"""The static pages only promise what the deploy actually serves.

Five plain HTML files under `web/cover/` sit at the root of the site: the
homepage, Rules, Benchmarks and Releases, written by
`scripts/site/make_static_pages.py` from committed data, and the Cover, the
old front page kept as an archive (see the README there). Nothing here
re-checks their wording beyond the one rule the product copy keeps. What it
checks is the set of things a static page gets wrong silently, and that no
reviewer catches by reading:

- an `href` to a route that does not exist — the temptation each round is to
  link a page "for later", which ships a page whose every third click is a 404;
- a font the pages declare but the build never puts under `/fonts/`, which
  falls back to a system face and nobody notices until a screenshot, or a
  face the apps bundle that the pages never declare;
- an inline script that no longer parses;
- `chip.js`, the static pages' hand-kept twin of the apps' `mark.ts`, drawing
  a different chip, or a page mounting it in other colours;
- a request leaving the host — the pages self-host everything, no CDN;
- a page that drifted from what its generator writes, i.e. a hand edit to a
  file that is regenerated;
- the method's words ("rung", "ladder", "climb") in the product's copy (the
  wiki, which explains the method, is exempt);
- the homepage's hero, the one figure on these pages that is drawn by a
  script: `kuhn-replay.js` replaying a trace that is not the Kuhn solve the
  benchmark ships, reading a value off it wrongly, never reaching its last
  mark, drawing a canvas taller than the page reserves for it or a line off
  its own axis, still moving for a visitor who asked for less motion or
  cannot see it, or leaving a blank box where it could not be drawn at all.

The set of real destinations is read out of `vercel.json`, so adding a route
there is what unlocks linking to it.
"""

import html
import importlib.util
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
COVER = ROOT / "web" / "cover"
PAGES = ("index.html", "rules.html", "benchmarks.html", "releases.html", "wiki.html", "cover.html")
# The five written by the generator; the Cover is the archive and keeps its old chrome.
GENERATED = ("index.html", "rules.html", "benchmarks.html", "releases.html", "wiki.html")
# The product's pages. The wiki is the method's reference, the README's twin for
# a new reader, so it is the one generated page that names the rungs.
PRODUCT = ("index.html", "rules.html", "benchmarks.html", "releases.html")
GENERATOR = ROOT / "scripts" / "site" / "make_static_pages.py"

# The site's own origin; absolute links to it are the same as root-relative ones.
ORIGIN = "https://drawmaha.app"
# The one other place a page may send a reader: the repository, its files and its releases.
REPO = "https://github.com/AlecROndo/drawmaha-solver"

# Routes served by an app that reads its own fragment (a tab, a chapter).
APP_ROUTES = {"/rung0", "/rung1", "/rung2", "/rung3", "/mini-drawmaha", "/learn", "/play", "/solver"}
# The research map, the page the Research tab opens: its fragment names a research area or an experiment.
MAP_ROUTE = "/research"
# The rung-3 app's write-up, "Mini-drawmaha, solved": its fragment names a chapter. It was at `/research` until the map took the tab.
WRITE_UP_ROUTE = "/mini-drawmaha"
WRITE_UP_TITLE = "Mini-drawmaha, solved"


@pytest.fixture(scope="module")
def pages() -> dict[str, str]:
    return {name: (COVER / name).read_text() for name in PAGES}


@pytest.fixture(scope="module")
def routes() -> set[str]:
    """Every path the deploy answers, from vercel.json plus the filesystem.

    `public/` is served filesystem-first, so each page is reachable by file
    name and `/` is `index.html` with no rewrite; everything else needs a
    rewrite source.
    """
    config = json.loads((ROOT / "vercel.json").read_text())
    return {rewrite["source"] for rewrite in config["rewrites"]} | {"/"} | {
        f"/{name}" for name in PAGES
    }


def _ids(page: str) -> set[str]:
    return set(re.findall(r'\bid="([^"]+)"', page))


def _anchor_hrefs(page: str) -> set[str]:
    hrefs = set(re.findall(r'<a\b[^>]*\bhref="([^"]+)"', page))
    assert hrefs, "the page has no links at all — the regex stopped matching"
    return hrefs


@pytest.mark.parametrize("name", PAGES)
def test_every_link_goes_somewhere_that_exists(
    name: str, pages: dict[str, str], routes: set[str]
) -> None:
    page = pages[name]
    for href in _anchor_hrefs(page):
        if href.startswith(REPO):
            continue  # the repository on GitHub: the code, the figure data, the release assets
        target, _, fragment = href.partition("#")

        if target == "":
            # A same-page anchor: the id has to be on this page.
            assert fragment in _ids(page), f"{name}: {href} points at no id on the page"
            continue

        if target in PAGES:
            # A relative link between the pages: the other file has to be
            # checked in beside this one, and the anchor has to exist in it.
            other = pages[target]
            assert not fragment or fragment in _ids(other), (
                f"{name}: {href} anchors into {target} at an id it does not have"
            )
            continue

        if target.startswith(ORIGIN):
            target = target[len(ORIGIN) :] or "/"
        assert target.startswith("/"), f"{name}: {href} is neither a route nor a page"
        assert target in routes, f"{name}: {href} is not a route in vercel.json"
        if fragment and target.lstrip("/") + ".html" in PAGES:
            other = pages[target.lstrip("/") + ".html"]
            assert fragment in _ids(other), f"{name}: {href} anchors into {target} at an id it does not have"
        elif fragment and target == MAP_ROUTE:
            # The map opens the research area or the experiment its fragment
            # names and ignores any other, so a chapter anchor left on a
            # link to it would open the whole map and say nothing.
            assert fragment in _map_ids(), f"{name}: {href} names no research area or experiment of the map"
        elif fragment:
            # Cross-page fragments into an app are the app's business; the
            # route existing is all this page can promise.
            assert target in APP_ROUTES, f"{name}: {href} anchors into a page with no app"


def _map_ids() -> set[str]:
    """The ids the research map answers to in a fragment: every research area's and every experiment's.

    In: nothing; reads the JSON between the two markers of
    `web/research-studies/content-map.js`. Out: the ids as a set. Restated
    from `tests/test_research_studies.py`, which test modules do not import.
    """
    text = (ROOT / "web" / "research-studies" / "content-map.js").read_text()
    data = json.loads(re.search(r"/\* content-map:begin \*/(.*?)/\* content-map:end \*/", text, re.DOTALL).group(1))
    return {entry["id"] for entry in (*data["angles"], *data["tests"])}


@pytest.mark.parametrize("name", GENERATED)
def test_a_link_to_the_write_up_opens_the_write_up(name: str, pages: dict[str, str]) -> None:
    """A link named for the write-up, or into one of its chapters, goes to `/mini-drawmaha` and not to `/research`.

    `/research` opened the write-up until the research map took the
    Research tab. A link that means that one document (its title, a
    chapter of it) and still says `/research` now opens the map, with
    every route valid and every page building.
    """
    for href, label in re.findall(r'<a\b[^>]*\bhref="([^"]+)"[^>]*>(.*?)</a>', pages[name]):
        target, _, fragment = href.partition("#")
        if target.startswith(ORIGIN):
            target = target[len(ORIGIN) :] or "/"
        if _squash(label) == WRITE_UP_TITLE:
            assert target == WRITE_UP_ROUTE, f"{name}: the link named {WRITE_UP_TITLE!r} opens {href}"
        if re.fullmatch(r"ch-\d+", fragment) and not target.startswith(REPO):
            assert target == WRITE_UP_ROUTE, f"{name}: {href} is a chapter of the write-up at another page's address"


@pytest.mark.parametrize("name", PAGES)
def test_nothing_is_fetched_from_anywhere_but_this_host(
    name: str, pages: dict[str, str]
) -> None:
    """No CDN: every src, every stylesheet and every link is same-page, same-site, or a named outside door.

    What a page *loads* (`src`, `<link href>`) is same-host or the site's
    origin, always. What a reader can *follow* (`<a href>`) may also go to
    the repository on GitHub, and nowhere else.
    """
    page = pages[name]
    loaded = set(re.findall(r'\bsrc="([^"]+)"', page)) | set(
        re.findall(r'<link\b[^>]*\bhref="([^"]+)"', page)
    )
    followed = _anchor_hrefs(page)
    for url in loaded | followed:
        if url.startswith(ORIGIN) or (url in followed and url.startswith(REPO)):
            continue
        assert not re.match(r"^(?:[a-z]+:)?//", url), (
            f"{name}: {url} leaves the host — the pages self-host everything"
        )
    assert "url(http" not in page and "@import" not in page, f"{name} pulls CSS from somewhere"


def _copied_fonts() -> set[str]:
    """Every woff2 `vercel_build.sh` copies into public/fonts/, read from its copy_font lines."""
    script = (ROOT / "scripts" / "site" / "vercel_build.sh").read_text()
    copied = set()
    for helper, style in (("copy_font", "normal"), ("copy_font_italic", "italic")):
        for weights, family in re.findall(
            rf"for weight in ([\d ]+); do {helper} ([a-z-]+) \"\$weight\"", script
        ):
            copied |= {f"{family}-latin-{w}-{style}.woff2" for w in weights.split()}
        for family, weight in re.findall(rf"^{helper} ([a-z-]+) (\d+)$", script, re.MULTILINE):
            copied.add(f"{family}-latin-{weight}-{style}.woff2")
    assert copied, "no copy_font line parsed — the regex stopped matching"
    return copied


def test_the_fonts_it_loads_are_the_ones_the_build_serves() -> None:
    """`fonts.css` declares the eight files the build copies, and only those.

    Newsreader 400 / 500 / 400 italic, Geist Sans 400 / 500 / 600 and IBM
    Plex Mono 400 (code) and 600 (the chip's glyph grid). The build copies
    one more, Instrument Serif 400, for the hero studies at /hero, which load
    it themselves; no static page names it.
    A file declared and not copied is a 404 the browser hides behind a
    fallback face.
    """
    declared = re.findall(r"url\(/fonts/([a-z0-9-]+\.woff2)\)", (COVER / "fonts.css").read_text())
    assert len(declared) == 8 == len(set(declared)), f"fonts.css declares {declared}"
    copied = _copied_fonts()
    assert set(declared) <= copied, f"fonts.css declares {set(declared) - copied}, which the build never copies"
    assert copied - set(declared) == {"instrument-serif-latin-400-normal.woff2"}, (
        f"the build copies {copied - set(declared)} that fonts.css does not declare"
    )


def test_the_static_pages_load_the_faces_the_apps_bundle() -> None:
    """`fonts.css` declares exactly the faces the apps import from @fontsource.

    The apps bundle their fonts through `main.tsx` (one copy, held equal across
    the five by `test_shared_chrome.py`); the static pages read the same faces
    through `fonts.css`. The two lists are written by hand, so a weight added
    to `main.tsx` alone would render in the apps and fall back to a system
    face on the homepage, Rules, Benchmarks and Releases.
    """
    imports = re.findall(
        r"^import '@fontsource/([a-z-]+)/(\d+)(-italic)?\.css'$",
        (ROOT / "web" / "rung0-viz" / "src" / "main.tsx").read_text(),
        re.MULTILINE,
    )
    assert imports, "no @fontsource import parsed from main.tsx — the regex stopped matching"
    bundled = {
        f"{family}-latin-{weight}-{'italic' if italic else 'normal'}.woff2"
        for family, weight, italic in imports
    }
    declared = set(re.findall(r"url\(/fonts/([a-z0-9-]+\.woff2)\)", (COVER / "fonts.css").read_text()))
    assert bundled == declared, (
        f"main.tsx bundles {sorted(bundled - declared)} that fonts.css lacks; "
        f"fonts.css declares {sorted(declared - bundled)} that the apps do not bundle"
    )


@pytest.mark.parametrize("name", GENERATED)
def test_each_page_links_the_theme_the_fonts_and_the_chip(name: str, pages: dict[str, str]) -> None:
    """Fonts come through /fonts.css alone, the chrome through /theme.css, the mark through /chip.js."""
    page = pages[name]
    for asset in ('href="/fonts.css"', 'href="/theme.css"', 'src="/chip.js"'):
        assert asset in page, f"{name} does not load {asset}"
    assert "/fonts/" not in page, f"{name} names a font file directly; fonts.css is the one place"
    assert page.count("mountChip(") == 2, f"{name} should mount the chip twice, in the bar and the footer"


APPS = ("rung0", "rung1", "rung2", "rung3", "solver")


def test_the_favicon_every_page_links_is_one_the_build_serves(pages: dict[str, str]) -> None:
    """Every page and every app links `/favicon.svg`, and the build copies the chip's to exactly that path.

    A linked icon the build never copies is a 404 in every page's console.
    """
    icon = re.compile(r'<link rel="icon" href="([^"]+)"')
    linked = {name: icon.findall(pages[name]) for name in GENERATED}
    for app in APPS:
        linked[f"{app}-viz"] = icon.findall((ROOT / "web" / f"{app}-viz" / "index.html").read_text())
    assert all(hrefs == ["/favicon.svg"] for hrefs in linked.values()), f"icon links: {linked}"
    script = (ROOT / "scripts" / "site" / "vercel_build.sh").read_text()
    assert re.search(r"^cp web/cover/favicon\.svg public/favicon\.svg$", script, re.MULTILINE), (
        "vercel_build.sh does not copy web/cover/favicon.svg to public/favicon.svg"
    )
    svg = (COVER / "favicon.svg").read_text()
    assert svg.lstrip().startswith("<svg") and "#c8102e" in svg and "#141414" in svg, "favicon.svg is not the red chip with black indents"


def test_chip_js_draws_the_same_chip_as_mark_ts(pages: dict[str, str]) -> None:
    """`chip.js` is `mark.ts` rewritten by hand in plain JS, so nothing keeps the two chips alike but this.

    The constants that decide how the chip looks (its font, the stroke that
    emboldens a glyph, the face's ramp, the extra glyphs, the default colours)
    must read the same in both, and every place that mounts the chip, the
    apps' top bar and footer in `site.tsx` and the static pages, must pass
    those same two colours.
    """
    ts = (ROOT / "web" / "rung0-viz" / "src" / "ui" / "mark.ts").read_text()
    js = (COVER / "chip.js").read_text()
    found = {}
    for name, pattern in (
        ("FONT", r'const FONT = ("[^"]+")'),
        ("EMBOLDEN", r"const EMBOLDEN = ([0-9.]+)"),
        ("FACE", r"const FACE = '([^']+)'"),
        ("the extra glyphs", r"CHARSET \+= '([^']+)'"),
        ("the default mark", r"opts\.mark (?:\?\?|\|\|) '(#[0-9a-f]{6})'"),
        ("the default ink", r"opts\.ink (?:\?\?|\|\|) '(#[0-9a-f]{6})'"),
    ):
        in_ts, in_js = re.findall(pattern, ts), re.findall(pattern, js)
        assert len(in_ts) == 1 and in_ts == in_js, f"{name}: mark.ts has {in_ts}, chip.js has {in_js}"
        found[name] = in_ts[0]
    default = (found["the default mark"], found["the default ink"])
    mounting = re.compile(r"mark: '(#[0-9a-f]{6})', ink: '(#[0-9a-f]{6})'")
    site = (ROOT / "web" / "rung0-viz" / "src" / "ui" / "site.tsx").read_text()
    mounted = {"site.tsx": mounting.findall(site)} | {name: mounting.findall(pages[name]) for name in GENERATED}
    assert all(mounts == [default] for mounts in mounted.values()), f"mark.ts defaults to {default}; mounted with {mounted}"


@pytest.mark.parametrize("name", PAGES)
def test_every_inline_script_parses(name: str, pages: dict[str, str]) -> None:
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not on PATH, so the inline scripts cannot be syntax-checked")

    scripts = re.findall(r"<script>(.*?)</script>", pages[name], re.DOTALL)
    assert scripts, f"{name} has no inline <script> blocks — the regex stopped matching"

    with tempfile.TemporaryDirectory() as tmp:
        for index, source in enumerate(scripts):
            path = Path(tmp) / f"{name}-{index}.js"
            path.write_text(source)
            result = subprocess.run(
                [node, "--check", str(path)], capture_output=True, text=True, check=False
            )
            assert result.returncode == 0, (
                f"{name}: inline script #{index} does not parse:\n{result.stderr}"
            )


def _copy(page: str) -> str:
    """What a reader reads: the title, the description, and the text between tags."""
    head = " ".join(re.findall(r"<title>(.*?)</title>", page, re.DOTALL))
    head += " " + " ".join(re.findall(r'<meta name="description" content="([^"]*)"', page))
    body = re.sub(r"<(script|style)\b.*?</\1>", " ", page, flags=re.DOTALL)
    body = re.sub(r"<!--.*?-->", " ", body, flags=re.DOTALL)
    body = re.sub(r"<[^>]+>", " ", body)
    return html.unescape(f"{head} {body}")


@pytest.mark.parametrize("name", PRODUCT)
def test_no_page_says_rung_or_ladder_in_its_copy(name: str, pages: dict[str, str]) -> None:
    """The ladder is the method, told in the README; the product's pages speak the product's words."""
    copy = _copy(pages[name])
    assert len(copy.split()) > 100, f"{name}: the copy extractor found almost nothing"
    found = re.findall(r"\b(rungs?|ladders?|climb\w*)\b", copy, re.IGNORECASE)
    assert not found, f"{name} says {sorted(set(found))} in its copy"


def test_every_policy_net_is_more_exploitable_than_its_runs_exact_average() -> None:
    """The Releases page says the exact average is less exploitable than the Π of the same run.

    That sentence is typed in the generator, not computed, so a release that
    broke it would leave the page wrong with every number on it still right.
    "The same run" is the same grade file at the same iteration.
    """
    from drawmaha_solver.minidrawmaha.answer.releases import RELEASES

    key = re.compile(r"^deep/(\d+)/(exact|pi)$")
    graded: dict[tuple[str, str], dict[str, float]] = {}
    for release in RELEASES.values():
        match = key.match(release.grade_key)
        if match is None:
            continue
        grades = json.loads((ROOT / release.grade_file).read_text())
        run = graded.setdefault((release.grade_file, match[1]), {})
        run[match[2]] = grades[release.grade_key]["exploitability"]
    pairs = {run: objects for run, objects in graded.items() if objects.keys() == {"exact", "pi"}}
    assert pairs, "no release pairs a Π with its run's exact average; the Releases note has nothing to say"
    for run, objects in pairs.items():
        assert objects["exact"] < objects["pi"], f"{run}: exact {objects['exact']} is not below Π {objects['pi']}"


def _generator():
    spec = importlib.util.spec_from_file_location("make_static_pages", GENERATOR)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_pages_are_what_the_generator_writes(pages: dict[str, str]) -> None:
    """The four pages are regenerated, never hand-edited: a hand edit shows up here as a diff."""
    rendered = _generator().render()
    assert sorted(rendered) == sorted(GENERATED)
    for name in GENERATED:
        assert "scripts/site/make_static_pages.py" in pages[name].split("<head>")[0], (
            f"{name} does not name its generator in its head comment"
        )
        assert rendered[name] == pages[name], (
            f"{name} is not what make_static_pages.py writes; edit the generator and run "
            "`uv run python scripts/site/make_static_pages.py`"
        )


SITE_TSX = ROOT / "web" / "rung0-viz" / "src" / "ui" / "site.tsx"


def _squash(text: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def _tsx_href(expr: str) -> str:
    """A JSX href (`REPO`, `` `${HOME}/solver` ``) as the generator writes it: root-relative or the repo URL."""
    expr = expr.strip().strip("`'\"")
    if expr == "REPO":
        return REPO
    expr = expr.replace("${REPO}", REPO).replace("${HOME}", "")
    return expr or "/"


def _chrome_of_site_tsx() -> dict[str, object]:
    """The nav, the footer's project paragraph, its column headings and its links, read out of site.tsx."""
    source = SITE_TSX.read_text()
    nav = [
        (_tsx_href(href), label)
        for label, href in re.findall(
            r"\{\s*id:\s*'\w+',\s*label:\s*'([^']+)',\s*href:\s*(`[^`]+`|'[^']+')\s*\}", source
        )
    ]
    footer = re.search(r"<footer>(.*?)</footer>", source, re.DOTALL)
    assert nav and footer, "site.tsx's NAV or <footer> stopped matching"
    body = footer.group(1)
    paragraph = re.search(r"<p>(.*?)</p>", body, re.DOTALL)
    links = [
        (_tsx_href(href), _squash(label))
        for href, label in re.findall(r"<li>\s*<a\s+href=\{(`[^`]*`|\w+)\}\s*>(.*?)</a>\s*</li>", body, re.DOTALL)
    ]
    headings = [_squash(h) for h in re.findall(r"<h4>(.*?)</h4>", body, re.DOTALL)]
    assert paragraph and links and headings, "site.tsx's footer paragraph, links or headings stopped matching"
    return {"nav": nav, "paragraph": _squash(paragraph.group(1)), "links": links, "headings": headings}


@pytest.mark.parametrize("name", GENERATED)
def test_the_pages_chrome_says_what_site_tsx_says(name: str, pages: dict[str, str]) -> None:
    """The top bar and the footer are site.tsx's markup written out twice; the two copies say the same words.

    The generator writes the chrome by hand from site.tsx, so a wording change
    made in one and not the other drifts silently: the nav labels and hrefs,
    the footer's project paragraph, its column headings and its links (label
    and destination, in order) are held equal here.
    """
    want = _chrome_of_site_tsx()
    page = pages[name]
    nav = re.search(r'<nav class="nav"[^>]*>(.*?)</nav>', page, re.DOTALL)
    footer = re.search(r"<footer>(.*?)</footer>", page, re.DOTALL)
    assert nav and footer, f"{name}: no top-bar nav or footer found"
    got_nav = [(href, _squash(label)) for href, label in re.findall(r'<a\b[^>]*\bhref="([^"]+)"[^>]*>(.*?)</a>', nav.group(1))]
    assert got_nav == want["nav"], f"{name}: nav {got_nav} != site.tsx {want['nav']}"
    body = footer.group(1)
    paragraph = re.search(r"<p>(.*?)</p>", body, re.DOTALL)
    assert paragraph and _squash(paragraph.group(1)) == want["paragraph"], (
        f"{name}: the footer paragraph differs from site.tsx's:\n{paragraph and _squash(paragraph.group(1))}\n{want['paragraph']}"
    )
    got_links = [(href, _squash(label)) for href, label in re.findall(r'<li><a href="([^"]+)">(.*?)</a></li>', body, re.DOTALL)]
    assert got_links == want["links"], f"{name}: footer links {got_links} != site.tsx {want['links']}"
    got_headings = [_squash(h) for h in re.findall(r"<h4>(.*?)</h4>", body, re.DOTALL)]
    assert got_headings == want["headings"], f"{name}: footer headings {got_headings} != {want['headings']}"


# ------------------------------------------------------- the hero's replay
#
# The homepage's hero is a canvas drawn by `web/cover/kuhn-replay.js`: rung
# 1's committed vanilla-CFR solve of Kuhn poker, replayed. The generator
# embeds the trace in the page as JSON and writes the caption's numbers; the
# script only draws. Its arithmetic is run here under Node on the page's own
# trace, and every expected value is recomputed in Python from `solve.json`.

REPLAY = COVER / "kuhn-replay.js"
KUHN_SOLVE = ROOT / "web" / "rung1-viz" / "src" / "data" / "solve.json"
INFOSETS = ("J", "Q", "K", "Jp", "Qp", "Kp", "Jb", "Qb", "Kb", "Jpb", "Qpb", "Kpb")


def _trace(page: str) -> dict:
    """The Kuhn trace the homepage embeds for its hero.

    In: the homepage's HTML. Out: the object inside its
    `<script type="application/json" id="kuhn-trace">` block: `iterations`,
    the two exploitability lists, `bet` per infoset and `closedForm`. Every
    replay test reads the trace through this, so they test what is served.
    """
    blocks = re.findall(r'<script type="application/json" id="kuhn-trace">(.*?)</script>', page, re.DOTALL)
    assert len(blocks) == 1, f"the homepage embeds {len(blocks)} Kuhn traces; the hero needs exactly one"
    return json.loads(blocks[0])


def _node(script: str, what: str):
    """Run a script under Node and read back the one value it prints.

    In: a script that ends by printing one JSON value, and a few words
    naming what it runs, for the failure message. Out: that value. Skips the
    calling test where Node is not installed; fails with Node's stderr
    otherwise. Every test that runs the hero's JavaScript goes through this.
    """
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not on PATH, so the replay script cannot be run")
    result = subprocess.run([node, "-e", script], capture_output=True, text=True, check=False)
    assert result.returncode == 0, f"{what} failed under Node:\n{result.stderr}"
    return json.loads(result.stdout)


# A page for `mountKuhnReplay` to mount on under Node: only the parts of a browser the script touches, each one
# recording what was asked of it. What a test may do to it is what a visitor can: wait a frame (`frame`), ask
# for less motion (`reduce`), leave the tab (`hide`), scroll the hero away (`scroll`). What it may read is what
# the script did about it: how many animation frames are requested and not yet run (`waiting`), the iteration
# the counter was last drawn at (`counter`), the canvas's own style, and how many listeners and observers the
# script still has attached (`attached`).
_PAGE = r"""
const page = (() => {
  const texts = [], frames = new Map(), heard = { motion: new Set(), tab: new Set() }, observers = [];
  let reduced = false, hidden = false, id = 0, now = 1000;
  const ctx = new Proxy({}, {
    get: (t, k) => k === 'measureText' ? ((s) => ({ width: page.glyph * String(s).length }))
      : k === 'clearRect' ? (() => { texts.length = 0; })
      : k === 'fillText' ? ((s) => { texts.push(String(s)); })
      : (k in t ? t[k] : () => {}),
    set: (t, k, v) => { t[k] = v; return true; },
  });
  class Observer { constructor(tell) { this.tell = tell; this.on = false; observers.push(this); } observe() { this.on = true; } disconnect() { this.on = false; } }
  Object.assign(globalThis, {
    window: { devicePixelRatio: 1 },
    document: { documentElement: {}, get hidden() { return hidden; }, addEventListener: (type, f) => heard.tab.add(f), removeEventListener: (type, f) => heard.tab.delete(f) },
    getComputedStyle: () => ({ getPropertyValue: () => '#000' }),
    matchMedia: () => ({ get matches() { return reduced; }, addEventListener: (type, f) => heard.motion.add(f), removeEventListener: (type, f) => heard.motion.delete(f) }),
    requestAnimationFrame: (f) => { frames.set(++id, f); return id; },
    cancelAnimationFrame: (n) => { frames.delete(n); },
    ResizeObserver: class extends Observer {},
    IntersectionObserver: class extends Observer {},
  });
  return {
    width: 568, glyph: 6,
    canvas: { style: {}, getContext: () => ctx, getBoundingClientRect: () => ({ width: page.width }) },
    waiting: () => frames.size,
    frame: (seconds) => { now += seconds * 1000; const [[n, f]] = frames; frames.delete(n); f(now); },
    counter: () => texts.slice(texts.indexOf('iterations') + 1, texts.indexOf('ITERATION')).join(''),
    reduce: (on) => { reduced = on; [...heard.motion].forEach((f) => f({ matches: on })); },
    hide: (on) => { hidden = on; [...heard.tab].forEach((f) => f()); },
    scroll: (onScreen) => observers.filter((o) => o.on && o instanceof IntersectionObserver).forEach((o) => o.tell([{ isIntersecting: onScreen }])),
    attached: () => heard.motion.size + heard.tab.size + observers.filter((o) => o.on).length,
  };
})();
"""


def _replay(page: str, expression: str, *, on_a_page: bool = False):
    """Evaluate one JavaScript expression against the replay script and the page's trace, under Node.

    In: the homepage's HTML and an expression over `R` (what
    `kuhn-replay.js` exports), `trace` (the embedded trace) and `run`
    (`R.prepare(trace)`); with `on_a_page`, also over `page`, the stand-in
    browser of `_PAGE`, so the expression can mount the replay and act as a
    visitor. Out: the expression's value, through JSON.
    """
    with tempfile.TemporaryDirectory() as tmp:
        trace = Path(tmp) / "trace.json"
        trace.write_text(json.dumps(_trace(page)))
        script = (
            f"const R = require({json.dumps(str(REPLAY))});"
            f"const trace = JSON.parse(require('fs').readFileSync({json.dumps(str(trace))}, 'utf8'));"
            "const run = R.prepare(trace);"
            f"{_PAGE if on_a_page else ''}"
            f"console.log(JSON.stringify({expression}));"
        )
        return _node(script, f"the replay script, on `{expression}`,")


def test_the_hero_replays_the_solve_the_kuhn_benchmark_ships(pages: dict[str, str]) -> None:
    """The embedded trace is `solve.json`, rounded and nothing else: same marks, same twelve infosets."""
    trace, solve = _trace(pages["index.html"]), json.loads(KUHN_SOLVE.read_text())
    assert trace["iterations"] == solve["iterations"]
    # The generator keeps six decimals of an exploitability and five of a probability; each bound is one unit
    # of the last kept decimal, which a rounding (at most half a unit, a tie included) cannot reach.
    for curve in ("exploitabilityAverage", "exploitabilityCurrent"):
        assert trace[curve] == pytest.approx(solve[curve], abs=1e-6), f"{curve} is not the benchmark's"
    assert tuple(trace["bet"]) == INFOSETS == tuple(solve["bet"])
    for key in INFOSETS:
        assert trace["bet"][key] == pytest.approx(solve["bet"][key], abs=1e-5), f"the bet trace at {key} drifted"
        assert trace["closedForm"][key] == pytest.approx(solve["closedForm"][key], abs=1e-5)


def test_the_hero_caption_quotes_the_trace_and_the_readme(pages: dict[str, str]) -> None:
    """The caption's three numbers are the solve's own, and its grade is the one the README's table prints."""
    solve = json.loads(KUHN_SOLVE.read_text())
    captions = re.findall(r'<section class="hero">.*?<figcaption class="fig-cap"[^>]*>(.*?)</figcaption>', pages["index.html"], re.DOTALL)
    assert len(captions) == 1, "the hero should carry exactly one caption"
    caption = _squash(re.sub(r"<[^>]+>", "", captions[0]))
    grade = f"{solve['exploitabilityAverage'][-1]:.5f}"
    assert f"{len(solve['iterations'])} recorded marks" in caption
    assert f"iteration 1 to {solve['iterations'][-1]:,}" in caption
    assert f"{grade} chips per hand" in caption
    kuhn_row = next(line for line in (ROOT / "README.md").read_text().splitlines() if line.startswith("| 1 |"))
    assert f"{grade} chips/hand" in kuhn_row, f"the README's Kuhn row no longer says {grade}; the caption and it should agree"


def test_the_heros_canvas_is_described_by_its_caption(pages: dict[str, str]) -> None:
    """The canvas's label says what is drawn, not how the solve ends. The caption does, so the canvas names
    it as its description, and a reader who lands on the image itself hears the result with it."""
    home = pages["index.html"]
    canvases = re.findall(r'<canvas class="kuhn-replay"([^>]*)>', home)
    assert len(canvases) == 1
    described = re.search(r'aria-describedby="([^"]+)"', canvases[0])
    assert described, "the hero's canvas names no description"
    captions = re.findall(rf'<figcaption class="fig-cap" id="{re.escape(described.group(1))}">(.*?)</figcaption>', home, re.DOTALL)
    assert len(captions) == 1, f"the canvas is described by #{described.group(1)}, which is not one caption on the page"
    grade = f"{json.loads(KUHN_SOLVE.read_text())['exploitabilityAverage'][-1]:.5f}"
    assert f"{grade} chips per hand" in captions[0]


def test_only_the_homepage_loads_the_replay_and_the_build_serves_it(pages: dict[str, str]) -> None:
    """`/kuhn-replay.js` is copied to the site's root by the build, loaded by the homepage alone and mounted once."""
    build = (ROOT / "scripts" / "site" / "vercel_build.sh").read_text()
    assert re.search(r"^cp web/cover/kuhn-replay\.js public/kuhn-replay\.js$", build, re.MULTILINE), (
        "vercel_build.sh does not copy kuhn-replay.js to public/, so the homepage's hero would be a blank canvas"
    )
    for name in GENERATED:
        loads = 'src="/kuhn-replay.js"' in pages[name]
        assert loads == (name == "index.html"), f"{name}: loads the replay script = {loads}"
    home = pages["index.html"]
    assert home.count("mountKuhnReplay(") == 1 and home.count('<canvas class="kuhn-replay"') == 1


def test_the_replay_script_parses_and_reads_the_chips_reduced_motion_query() -> None:
    """It parses, and the setting it holds still under is the one the chip reads (what it does about it, and
    about a hidden tab and a hero scrolled away, is run under Node further down)."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not on PATH, so the replay script cannot be syntax-checked")
    result = subprocess.run([node, "--check", str(REPLAY)], capture_output=True, text=True, check=False)
    assert result.returncode == 0, f"kuhn-replay.js does not parse:\n{result.stderr}"
    js, chip = REPLAY.read_text(), (COVER / "chip.js").read_text()
    query = "(prefers-reduced-motion: reduce)"
    assert query in chip and query in js, "the replay and the chip should read one reduced-motion query"


@pytest.mark.parametrize("mark", [0, 1, 20, 41, -1])
def test_the_replay_reads_a_recorded_mark_back_as_recorded(mark: int, pages: dict[str, str]) -> None:
    """At a recorded iteration the replay shows that mark's numbers, not a neighbour's and not a blend."""
    home = pages["index.html"]
    trace = _trace(home)
    index = mark % len(trace["iterations"])
    got = _replay(home, f"R.sample(run, Math.log10(trace.iterations[{index}]))")
    assert got["average"] == pytest.approx(trace["exploitabilityAverage"][index], rel=1e-9)
    assert got["current"] == pytest.approx(trace["exploitabilityCurrent"][index], rel=1e-9)
    for key in INFOSETS:
        assert got["bet"][key] == pytest.approx(trace["bet"][key][index], abs=1e-9)


def test_between_two_marks_the_replay_interpolates_on_the_charts_own_axes(pages: dict[str, str]) -> None:
    """Halfway between two marks in log-iteration: the exploitability is their geometric mean (a straight
    segment on log-log axes) and a bet probability their plain mean (a straight glide along its track)."""
    home = pages["index.html"]
    trace = _trace(home)
    k = 30
    got = _replay(home, f"R.sample(run, (Math.log10(trace.iterations[{k}]) + Math.log10(trace.iterations[{k + 1}])) / 2)")
    for curve, name in (("exploitabilityAverage", "average"), ("exploitabilityCurrent", "current")):
        a, b = trace[curve][k], trace[curve][k + 1]
        assert got[name] == pytest.approx((a * b) ** 0.5, rel=1e-9)
    for key in INFOSETS:
        assert got["bet"][key] == pytest.approx((trace["bet"][key][k] + trace["bet"][key][k + 1]) / 2, abs=1e-9)


def test_the_replay_runs_to_the_last_mark_holds_it_and_starts_over(pages: dict[str, str]) -> None:
    """One cycle: the pen reaches the last iteration exactly as the drawing time ends, the finished solve is
    held at full strength, it has faded to nothing by the end of the fade, and the next cycle starts at mark one."""
    home = pages["index.html"]
    solve = json.loads(KUHN_SOLVE.read_text())
    clock = _replay(home, "R.CLOCK")
    draw, hold, fade, rest = (clock[k] for k in ("draw", "hold", "fade", "rest"))
    cycle = draw + hold + fade + rest
    at = lambda seconds: _replay(home, f"R.phase({seconds})")  # noqa: E731
    assert at(draw)["progress"] == 1 and at(draw + hold / 2) == {"progress": 1, "live": 1}
    assert at(draw + hold + fade)["live"] == pytest.approx(0, abs=1e-9)
    assert at(cycle)["progress"] == 0 and 0 < at(draw / 2)["progress"] < 1 and at(draw / 2)["live"] == 1
    end = _replay(home, "R.readout(run, run.last)")
    assert end["iteration"] == f"{solve['iterations'][-1]:,}"
    assert end["average"] == f"{solve['exploitabilityAverage'][-1]:.5f}"


def test_the_page_reserves_the_height_the_replay_draws(pages: dict[str, str]) -> None:
    """The canvas's CSS height is the two-column drawing's height, so the hero does not jump when the script
    runs; on a canvas too narrow for the infoset heads side by side the drawing goes to one column and grows."""
    home = pages["index.html"]
    heights = re.findall(r"\.kuhn-replay \{[^}]*\bheight: (\d+)px", home)
    assert len(heights) == 1, "the homepage's sheet should size .kuhn-replay once"
    wide, narrow = _replay(home, "R.layout(568)"), _replay(home, "R.layout(360)")
    assert wide["columns"] == 2 and wide["height"] == int(heights[0])
    assert narrow["columns"] == 1 and narrow["height"] > wide["height"]


@pytest.mark.parametrize("width", [568, 478, 360])
def test_a_late_font_cannot_change_the_height_of_the_canvas(width: int, pages: dict[str, str]) -> None:
    """The script first draws before the page's sans has loaded, in whatever face stands in for it, and draws
    again once it has. The canvas is the same height both times: at 478 px a wider stand-in used to set one
    column and the real face two, which moved everything under the hero twice."""
    heights = _replay(
        pages["index.html"],
        f"[4, 5, 7].map((glyph) => {{ page.glyph = glyph; page.width = {width}; R.mountKuhnReplay(page.canvas, trace)(); return page.canvas.style.height; }})",
        on_a_page=True,
    )
    assert len(set(heights)) == 1, f"at {width} px the canvas's height follows the measured type: {heights}"


# Each group head's width in CSS px as Chrome sets it on a canvas in Geist Sans 400 at 11.5 px (`measureText`
# with the page's fonts loaded), which is how the hero sets them, rounded up to a tenth. The face is the one the
# build serves, `geist-sans-latin-400-normal.woff2` of `@fontsource/geist-sans` 5.3.0, the version rung 0's
# lockfile installs; a bump of that package is a reason to measure again. The suite cannot take this measurement
# itself: the widths depend on Geist's kerning (the plain sum of its advance widths gives 225.8 for the widest
# head, the browser 222.2), so it takes a text shaper or a browser, and the suite has neither. The table is
# exactly the heads the script sets: one that is not here has not been measured (measure it the same way and
# add it), and one that is no longer set is taken out, so no width outlives its head.
HEAD_WIDTHS = {
    "first player, to open · bet": 128.7,
    "first player, passed then facing a bet · call": 222.2,
    "second player, after a pass · bet": 170.0,
    "second player, facing a bet · call": 170.5,
}


def test_two_columns_start_where_the_widest_head_fits_in_one(pages: dict[str, str]) -> None:
    """`TWO_COLUMNS` is a fixed measure standing in for a measurement of type, so it is held to the heads it
    was taken from: the widths on record are those of exactly the heads the script sets, on the narrowest
    two-column canvas a column is just wide enough for the widest of them (under 2 px to spare), and one pixel
    narrower the tracks stand in one column. A head that is reworded or added fails here until it is measured,
    and so does a width left on record for a head that is gone."""
    got = _replay(
        pages["index.html"],
        "({ heads: R.GROUPS.map((g) => g.head), at: R.layout(R.TWO_COLUMNS), under: R.layout(R.TWO_COLUMNS - 1) })",
    )
    unmeasured = [head for head in got["heads"] if head not in HEAD_WIDTHS]
    assert not unmeasured, f"no measured width on record for {unmeasured}; TWO_COLUMNS may no longer fit them"
    stale = [head for head in HEAD_WIDTHS if head not in got["heads"]]
    assert not stale, f"HEAD_WIDTHS still records {stale}, which the script no longer sets; take them out"
    widest = max(HEAD_WIDTHS[head] for head in got["heads"])
    assert got["at"]["columns"] == 2 and got["under"]["columns"] == 1
    assert widest <= got["at"]["columnWidth"] < widest + 2, (
        f"at TWO_COLUMNS a column is {got['at']['columnWidth']} px for a widest head of {widest} px: "
        "two columns start where the heads collide, or later than they need to"
    )


def test_an_exploitability_off_the_charts_axis_is_refused(pages: dict[str, str]) -> None:
    """The chart's axis is fixed, 0.0004 to 0.6 chips per hand, and nothing clips a line to it. The committed
    solve fits (every other test here prepares it); a re-exported one that dips under the axis or starts above
    it is an error naming the value, not a curve drawn through the tracks' heading."""
    refused = _replay(
        pages["index.html"],
        "[['exploitabilityAverage', 0.0003], ['exploitabilityCurrent', 0.7]].map(([curve, value]) => {"
        " try { R.prepare({ ...trace, [curve]: trace[curve].map((v, i) => (i === 40 ? value : v)) }); return null; } catch (error) { return error.message; } })",
    )
    assert refused[0] and "exploitabilityAverage" in refused[0] and "0.0003" in refused[0], refused[0]
    assert refused[1] and "exploitabilityCurrent" in refused[1] and "0.7" in refused[1], refused[1]


def test_under_reduced_motion_the_finished_solve_is_drawn_once(pages: dict[str, str]) -> None:
    """A visitor who asked for less motion gets the last mark, drawn, and no animation frame is ever requested."""
    got = _replay(
        pages["index.html"],
        "(() => { page.reduce(true); R.mountKuhnReplay(page.canvas, trace); return { waiting: page.waiting(), counter: page.counter() }; })()",
        on_a_page=True,
    )
    assert got == {"waiting": 0, "counter": f"{_trace(pages['index.html'])['iterations'][-1]:,}"}


def test_reduced_motion_switched_while_the_page_is_open_is_obeyed(pages: dict[str, str]) -> None:
    """The setting is not read once at mount. Switched on mid-replay, the frame in flight is cancelled and the
    finished solve is drawn and held; switched off again, the replay starts over from the first iteration."""
    last = f"{_trace(pages['index.html'])['iterations'][-1]:,}"
    got = _replay(
        pages["index.html"],
        "(() => { const seen = {}; const look = () => ({ waiting: page.waiting(), counter: page.counter() });"
        " R.mountKuhnReplay(page.canvas, trace); for (let n = 0; n < 100; n++) page.frame(0.05); seen.moving = look();"
        " page.reduce(true); seen.reduced = look(); page.reduce(false); seen.again = look();"
        " for (let n = 0; n < 100; n++) page.frame(0.05); seen.later = look(); return seen; })()",
        on_a_page=True,
    )
    assert got["moving"]["waiting"] == 1 and got["moving"]["counter"] not in ("1", last)
    assert got["reduced"] == {"waiting": 0, "counter": last}
    assert got["again"] == {"waiting": 1, "counter": "1"}
    assert got["later"] == got["moving"], "after reduced motion is switched off the replay should run as it did at first"


@pytest.mark.parametrize("away, back", [("page.hide(true)", "page.hide(false)"), ("page.scroll(false)", "page.scroll(true)")])
def test_no_frames_are_drawn_where_nobody_can_see_them(away: str, back: str, pages: dict[str, str]) -> None:
    """In a hidden tab, and once the hero is scrolled off screen, the frame in flight is the last one asked
    for; back in view the frames resume, and the time away is not played: the counter picks up where it stopped."""
    got = _replay(
        pages["index.html"],
        "(() => { const seen = {}; R.mountKuhnReplay(page.canvas, trace); for (let n = 0; n < 100; n++) page.frame(0.05);"
        f" {away}; page.frame(0.05); seen.away = [page.waiting(), page.counter()];"
        f" {back}; seen.back = page.waiting(); page.frame(30); seen.resumed = [page.waiting(), page.counter()]; return seen; }})()",
        on_a_page=True,
    )
    assert got["away"][0] == 0, "a frame was requested while the hero could not be seen"
    assert got["back"] == 1
    assert got["resumed"] == [1, got["away"][1]], "the first frame back in view should count no time at all"


def test_the_teardown_leaves_nothing_running_and_nothing_attached(pages: dict[str, str]) -> None:
    """The function `mountKuhnReplay` returns cancels the frame in flight and takes off every listener and
    observer the mount put on, so nothing the visitor does afterwards can start a frame."""
    got = _replay(
        pages["index.html"],
        "(() => { const stop = R.mountKuhnReplay(page.canvas, trace); page.frame(0.05); const before = page.attached(); stop();"
        " const after = [page.waiting(), page.attached()]; page.reduce(true); page.reduce(false); page.hide(false); page.scroll(true);"
        " return { before, after, then: page.waiting() }; })()",
        on_a_page=True,
    )
    assert got["before"] > 0
    assert got["after"] == [0, 0] and got["then"] == 0


@pytest.mark.parametrize(
    "broken, says",
    [("page.canvas.getContext = () => null", "2D context"), ("trace.iterations = [...trace.iterations].reverse()", "not increasing")],
)
def test_a_mount_that_refuses_has_attached_nothing(broken: str, says: str, pages: dict[str, str]) -> None:
    """Whatever makes `mountKuhnReplay` throw (a canvas that gives no context to draw on, a trace `prepare`
    refuses) does so before a listener or an observer is put on, so a failed mount leaves nothing behind for
    a teardown that the caller never received."""
    got = _replay(
        pages["index.html"],
        f"(() => {{ {broken}; let said = null; try {{ R.mountKuhnReplay(page.canvas, trace); }} catch (error) {{ said = error.message; }}"
        " return { said, attached: page.attached(), waiting: page.waiting() }; })()",
        on_a_page=True,
    )
    assert got["said"] and says in got["said"], got["said"]
    assert got["attached"] == 0 and got["waiting"] == 0


def test_a_hero_that_cannot_be_drawn_is_taken_out_not_left_blank(pages: dict[str, str]) -> None:
    """With scripting off a `<noscript>` sheet in the head removes the canvas (every browser honours one; the
    `scripting` media feature is too new to rely on), and when the replay script is missing or throws on the
    trace the page's own mount hides it (and lets the error through to the console), so the caption, which
    states the result, stands alone and not under a blank box the height of the figure."""
    home = pages["index.html"]
    head = home[: home.index("</head>")]
    assert re.search(r"<noscript><style>\s*\.kuhn-replay \{ display: none; \}\s*</style></noscript>", head), (
        "with scripting off nothing draws the hero's canvas, and no <noscript> sheet in the head takes it out"
    )
    sheet = " ".join(re.findall(r"<style>(.*?)</style>", home, re.DOTALL))
    assert re.search(r"\.kuhn-replay\[hidden\] \{ display: none; \}", sheet), (
        "`.kuhn-replay { display: block }` outranks the browser's own rule for [hidden], so the sheet has to restate it"
    )
    mounts = [block for block in re.findall(r"<script>(.*?)</script>", home, re.DOTALL) if "mountKuhnReplay(" in block]
    assert len(mounts) == 1
    got = _node(
        f"const source = {json.dumps(mounts[0])};"
        "const mounted = (mountKuhnReplay) => { const canvas = { hidden: false }; let threw = false;"
        " const document = { querySelector: () => canvas, getElementById: () => ({ textContent: '{}' }) };"
        " try { new Function('document', 'mountKuhnReplay', source)(document, mountKuhnReplay); } catch (error) { threw = true; }"
        " return { hidden: canvas.hidden, threw }; };"
        "console.log(JSON.stringify([mounted(() => () => {}), mounted(() => { throw new Error('a bad trace'); }), mounted(undefined)]));",
        "the homepage's mount of the replay",
    )
    drawn, bad_trace, no_script = got
    assert drawn == {"hidden": False, "threw": False}
    assert bad_trace == {"hidden": True, "threw": True} and no_script == {"hidden": True, "threw": True}


@pytest.mark.parametrize("width", [568, 468, 340])
def test_a_whole_cycle_draws_on_a_canvas_of_any_width(width: int, pages: dict[str, str]) -> None:
    """Every phase of the cycle draws without throwing at the desktop column, a narrow laptop's and a phone's,
    against a context that records nothing: the check is that no frame reads a mark past either end."""
    drawn = _replay(
        pages["index.html"],
        "(() => { const ctx = new Proxy({}, { get: (t, k) => k === 'measureText' ? ((s) => ({ width: 6 * String(s).length })) : (k in t ? t[k] : () => {}), set: (t, k, v) => { t[k] = v; return true; } });"
        f" const state = R.state(); let n = 0; for (let s = 0; s <= 2 * (R.CLOCK.draw + R.CLOCK.hold + R.CLOCK.fade + R.CLOCK.rest); s += 0.25) {{ R.draw(ctx, {width}, run, s, 0.25, R.inks(() => '#000'), state); n++; }} return n; }})()",
    )
    assert drawn > 150

