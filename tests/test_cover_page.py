"""The static pages only promise what the deploy actually serves.

Five plain HTML files under `web/cover/` sit at the root of the site: Rules,
Benchmarks, Releases and the wiki, written by
`scripts/site/make_static_pages.py` from committed data, and the Cover, the
old front page kept as an archive (see the README there). The homepage, the
solver and the research page beside them are `web/main-viz`'s, held by
`tests/test_main_pages.py`. Nothing here
re-checks their wording beyond the one rule the product copy keeps. What it
checks is the set of things a static page gets wrong silently, and that no
reviewer catches by reading:

- an `href` to a route that does not exist — the temptation each round is to
  link a page "for later", which ships a page whose every third click is a 404;
- a font the pages declare but the build never puts under `/fonts/`, which
  falls back to a system face and nobody notices until a screenshot, or a
  face the apps bundle that the pages never declare;
- an inline script that no longer parses;
- the old chrome coming back: the turning chip, its script, or a face of the
  paper theme, on any page but the archives;
- a request leaving the host — the pages self-host everything, no CDN;
- a page that drifted from what its generator writes, i.e. a hand edit to a
  file that is regenerated;
- the method's words ("rung", "ladder", "climb") in the product's copy (the
  wiki, which explains the method, is exempt).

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
PAGES = ("rules.html", "benchmarks.html", "releases.html", "wiki.html", "cover.html")
# The four written by the generator; the Cover is the archive and keeps its old chrome.
GENERATED = ("rules.html", "benchmarks.html", "releases.html", "wiki.html")
# The product's pages. The wiki is the method's reference, the README's twin for
# a new reader, so it is the one generated page that names the rungs.
PRODUCT = ("rules.html", "benchmarks.html", "releases.html")
GENERATOR = ROOT / "scripts" / "site" / "make_static_pages.py"

# The site's own origin; absolute links to it are the same as root-relative ones.
ORIGIN = "https://drawmaha.app"
# The one other place a page may send a reader: the repository, its files and its releases.
REPO = "https://github.com/AlecROndo/drawmaha-solver"

# Routes served by an app that reads its own fragment (a tab, a chapter).
APP_ROUTES = {"/rung0", "/rung1", "/rung2", "/rung3", "/mini-drawmaha", "/learn", "/play", "/explorer"}
# The Research page: its fragment names a research area or an experiment.
RESEARCH_ROUTE = "/research"
# The rung-3 app's write-up, "Mini-drawmaha, solved": its fragment names a chapter. It was at `/research` until 2026-12-23.
WRITE_UP_ROUTE = "/mini-drawmaha"
WRITE_UP_TITLE = "Mini-drawmaha, solved"


@pytest.fixture(scope="module")
def pages() -> dict[str, str]:
    return {name: (COVER / name).read_text() for name in PAGES}


@pytest.fixture(scope="module")
def routes() -> set[str]:
    """Every path the deploy answers, from vercel.json plus the filesystem.

    `public/` is served filesystem-first, so each page is reachable by file
    name and `/` is `web/main-viz`'s `index.html` with no rewrite;
    everything else needs a rewrite source.
    """
    config = json.loads((ROOT / "vercel.json").read_text())
    return {rewrite["source"] for rewrite in config["rewrites"]} | {"/"} | {f"/{name}" for name in PAGES}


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

        if target == "index.html":
            # The archived Cover's old link to the homepage, now web/main-viz's.
            # It asks for the old page's #rung4, so it arrives at the top.
            assert name == "cover.html", f"{name}: {href}: link the homepage as /"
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
        elif fragment and target == RESEARCH_ROUTE:
            # The page opens the research area or the experiment its fragment
            # names; any other id would open the first area and say nothing.
            assert fragment in _research_ids(), f"{name}: {href} names no research area or experiment"
        elif fragment:
            # Cross-page fragments into an app are the app's business; the
            # route existing is all this page can promise.
            assert target in APP_ROUTES, f"{name}: {href} anchors into a page with no app"


def _research_ids() -> set[str]:
    """The ids the Research page answers to in a fragment: every research area's and every experiment's.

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

    `/research` opened the write-up once. A link that means that one
    document (its title, a chapter of it) and still says `/research` opens
    the Research page instead, with every route valid and every page building.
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


# Faces the build copies that are not the site's: the archives load them, each
# from the page named, and nothing else may.
ARCHIVE_FONTS = {
    "ibm-plex-mono-latin-400-normal.woff2": "web/cover/cover.html",
    "ibm-plex-mono-latin-600-normal.woff2": "web/cover/cover.html",
    "instrument-serif-latin-400-normal.woff2": "web/hero-studies/index.html",
}


def test_the_fonts_it_loads_are_the_ones_the_build_serves() -> None:
    """`fonts.css` declares the five files the build copies for the site, and only those.

    Onest 400 / 500 / 600 and DM Mono 400 / 500. The build copies three more
    for the two archives (`ARCHIVE_FONTS`), and each has to be loaded by the
    page it is kept for. A file declared and not copied is a 404 the browser
    hides behind a fallback face.
    """
    declared = re.findall(r"url\(/fonts/([a-z0-9-]+\.woff2)\)", (COVER / "fonts.css").read_text())
    assert len(declared) == 5 == len(set(declared)), f"fonts.css declares {declared}"
    copied = _copied_fonts()
    assert set(declared) <= copied, f"fonts.css declares {set(declared) - copied}, which the build never copies"
    assert copied - set(declared) == set(ARCHIVE_FONTS), (
        f"the build copies {copied - set(declared)} that fonts.css does not declare"
    )
    for font, page in ARCHIVE_FONTS.items():
        assert f"/fonts/{font}" in (ROOT / page).read_text(), f"{page} no longer loads {font}; stop copying it"


def test_the_faces_the_theme_declares_are_served_with_the_licences() -> None:
    """The theme's two `@font-face` rules (the symbols, and the byline's face) name files the build copies.

    Every surface links or bundles the theme, so a missing file would drop the
    suits to a system emoji face everywhere at once. The faces' OFL texts are
    copied beside the files, as the licence asks.
    """
    theme = (ROOT / "web" / "rung0-viz" / "src" / "theme.css").read_text()
    named = re.findall(r"url\('/fonts/([\w-]+\.woff2)'\)", theme)
    assert named == ["NotoSansMath-symbols.woff2", "Signature.woff2"], f"the theme declares {named}"
    fonts = "web/main-viz/src/fonts"
    script = (ROOT / "scripts" / "site" / "vercel_build.sh").read_text()
    faces = "{" + ",".join(name.removesuffix(".woff2") for name in named) + "}"
    assert f"cp {fonts}/{faces}.woff2 {fonts}/*-OFL.txt public/fonts/" in script, "the build does not copy the theme's faces"
    assert all((ROOT / fonts / name).is_file() for name in named)
    licences = {p.name for p in (ROOT / fonts).glob("*-OFL.txt")}
    assert len(licences) >= 3, f"a licence text is missing: {sorted(licences)}"


def test_the_static_pages_load_the_faces_the_apps_bundle() -> None:
    """`fonts.css` declares exactly the faces the apps import from @fontsource.

    The apps bundle their fonts through `main.tsx` (one copy, held equal across
    the five by `test_shared_chrome.py`); the static pages read the same faces
    through `fonts.css`. The two lists are written by hand, so a weight added
    to `main.tsx` alone would render in the apps and fall back to a system
    face on Rules, Benchmarks and Releases.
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
def test_each_page_links_the_theme_and_the_fonts(name: str, pages: dict[str, str]) -> None:
    """Fonts come through /fonts.css alone and the chrome through /theme.css; the wordmark is text."""
    page = pages[name]
    for asset in ('href="/fonts.css"', 'href="/theme.css"'):
        assert asset in page, f"{name} does not load {asset}"
    assert "/fonts/" not in page, f"{name} names a font file directly; fonts.css is the one place"
    assert page.count('<a class="word" href="/" aria-label="drawmaha, home">drawmaha</a>') == 1, f"{name} has no wordmark"
    assert page.count('<span class="signed"><small>made by</small> Alec Ondo</span>') == 1, f"{name} is not signed once"


APPS = ("rung0", "rung1", "rung2", "rung3", "solver")


def test_the_favicon_every_page_links_is_one_the_build_serves(pages: dict[str, str]) -> None:
    """Every page and every app links `/favicon.svg`, and the build copies it to exactly that path.

    A linked icon the build never copies is a 404 in every page's console.
    The mark is the wordmark's first letter over the current page's rule, so
    it is drawn in the theme's ink and accent and nothing else but white.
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
    theme = (ROOT / "web" / "rung0-viz" / "src" / "theme.css").read_text()
    ink, accent = (re.search(rf"--{t}: (#[0-9a-f]{{6}});", theme).group(1) for t in ("ink", "accent"))
    assert svg.lstrip().startswith("<svg"), "favicon.svg is not an SVG"
    assert set(re.findall(r"#[0-9a-f]{6}", svg)) == {"#ffffff", ink, accent}, "favicon.svg is not in the theme's ink and accent"


# What the chrome this site left was made of: the turning chip and its two
# scripts, the paper theme's faces, and its oxblood.
OLD_CHROME = re.compile(r"mountChip|chip\.js|ui/mark|Newsreader|Geist|--serif|#8e2038", re.IGNORECASE)


def test_the_old_chrome_is_left_only_in_the_archives() -> None:
    """No source of a live surface names the chip, its scripts or the paper theme's faces.

    Read: the apps' sources, manifests and shells, the static pages with
    their generator, and the research map. The Cover and /hero are archives
    that carry their own chrome, and are not read.
    """
    files = [p for app in APPS for p in (ROOT / "web" / f"{app}-viz" / "src").rglob("*") if p.suffix in (".ts", ".tsx", ".css")]
    files += [ROOT / "web" / f"{app}-viz" / name for app in APPS for name in ("index.html", "package.json")]
    files += [COVER / name for name in (*GENERATED, "fonts.css") if name != "wiki.html"]  # the wiki's changelog tells the old look's history
    files += [p for p in (ROOT / "web" / "research-studies").iterdir() if p.suffix in (".html", ".css", ".js")]
    files += list((ROOT / "scripts" / "site").glob("*.py")) + [ROOT / "scripts" / "site" / "vercel_build.sh"]
    found = {str(p.relative_to(ROOT)): sorted(set(OLD_CHROME.findall(p.read_text()))) for p in files}
    assert not any(found.values()), f"the old chrome is still named: { {k: v for k, v in found.items() if v} }"


@pytest.mark.parametrize("name", PAGES)
def test_every_inline_script_parses(name: str, pages: dict[str, str]) -> None:
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not on PATH, so the inline scripts cannot be syntax-checked")

    scripts = re.findall(r"<script>(.*?)</script>", pages[name], re.DOTALL)
    opened = len(re.findall(r"<script(?![^>]*\bsrc=)", pages[name]))
    assert len(scripts) == opened, f"{name} opens {opened} inline scripts and {len(scripts)} were read"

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


# ------------------------------------------------------- the three rebuilt pages


def _tag(page: str, name: str, attrs: str) -> str:
    """One element's inner HTML by its tag and an attribute it carries; the element holds no nested tag of its own name."""
    found = re.search(rf"<{name}\b[^>]*{re.escape(attrs)}[^>]*>(.*?)</{name}>", page, re.DOTALL)
    assert found, f"no <{name}> with {attrs}"
    return found.group(1)


def test_benchmarks_prints_every_kuhn_checkpoint_without_hovering(pages: dict[str, str]) -> None:
    """The chart's readout adds to the table and does not replace it: the README's five rows stay printed."""
    table = _squash(re.sub(r"<[^>]+>", " ", _tag(pages["benchmarks.html"], "table", 'id="kuhn-table"')))
    for row in _generator().readme_kuhn_table():
        assert " ".join(row) in table, f"the Kuhn table lost {row}"


def test_every_chart_readout_opens_on_its_last_checkpoint(pages: dict[str, str]) -> None:
    """A readout's printed column is the last of the columns it carries, so it reads right with no script."""
    page = pages["benchmarks.html"]
    readouts = re.findall(r'<div class="readout"[^>]*data-cols="([^"]+)"[^>]*>(.*?)</div>', page, re.DOTALL)
    assert len(readouts) == 3, "Kuhn, the four rules and the network each have a readout"
    for cols, printed in readouts:
        data = json.loads(html.unescape(cols))
        assert len(data) >= 5
        assert len({len(col) for col in data}) == 1, "a column is missing a value"
        assert [_squash(v) for v in re.findall(r"<b data-v>(.*?)</b>", printed)] == data[-1]


def test_every_chart_of_exploitability_says_which_way_is_better(pages: dict[str, str]) -> None:
    """A chart's title line names its measure, and one of exploitability says lower is better."""
    titles = [_squash(re.sub(r"<[^>]+>", "", t)) for t in re.findall(r'<p class="c-title">(.*?)</p>', pages["benchmarks.html"])]
    graded = [t for t in titles if "exploitability" in t]
    assert len(graded) == 4, titles
    assert all("lower is better ↓" in t for t in graded), graded


def test_a_chart_is_complete_without_script_and_in_print(pages: dict[str, str]) -> None:
    """The draw-in hides lines only behind a class a script adds, which no page is written with and print undoes."""
    for name in ("rules.html", "benchmarks.html"):
        page = pages[name]
        assert 'class="c-draw"' in page
        assert not re.search(r'class="[^"]*is-waiting', page)
        assert re.search(r"@media print \{ \.c-draw\.is-waiting \{ clip-path: none; \} \}", page)


def test_the_games_table_and_the_figure_name_the_same_four_games(pages: dict[str, str]) -> None:
    """A plane lights its table row by `data-game`, so each game of the figure has exactly one row."""
    page = pages["benchmarks.html"]
    games = re.findall(r'<li data-game="(\w+)" data-infosets="(\d+)">.*?<span class="f-num">([\d.]+)</span></li>', page)
    assert [int(sets) for _, sets, _ in games] == [1, 12, 288, 6220050]
    rows = re.findall(r'<tr data-game="(\w+)">.*?<b>([\d.]+)</b>', page)
    assert rows[:4] == [(key, grade) for key, _, grade in games]
    assert [key for key, _ in rows[4:]] == ["mini"], "the network plays the last game, so its row lights the same plane"


def test_every_release_keeps_its_tag_file_grade_source_and_command(pages: dict[str, str]) -> None:
    """What the row's disclosure holds is on the page for every release, in a native `<details>` that opens with no script."""
    page = pages["releases.html"]
    for release in _generator().releases():
        row = _tag(page, "article", f'id="{release["name"]}"')
        closed = _tag(row, "details", 'class="more-file"')
        assert f"{REPO}/releases/tag/{release['tag']}" in closed
        assert release["asset"] in closed
        assert release["source"] in html.unescape(closed)
        assert (release["command"] or "not exported to a page") in closed
        for href, label in release["shipped"]:
            assert f'href="{href}"' in row and label in row


def test_the_range_explorer_is_linked_at_its_own_address(pages: dict[str, str]) -> None:
    """`/solver` is the one-hand solver; a link named for the range explorer opens `/explorer`."""
    for name in PRODUCT:
        for href, label in re.findall(r'<a\b[^>]*\bhref="([^"]+)"[^>]*>(.*?)</a>', pages[name]):
            if "range explorer" in label.lower():
                assert href == "/explorer", f"{name}: {label} opens {href}"


def test_the_rules_keep_both_readings_in_words(pages: dict[str, str]) -> None:
    """The figure is a picture; what it shows, and the half that is lost, stay on the page as text."""
    copy = _squash(_copy(pages["rules.html"]))
    for words in (
        "King-high straight flush",
        "Pair of sevens",
        "Exactly two from the hand and exactly three from the board.",
        "Against 9♦ 8♥ 7♠ 6♣ 5♦, a nine-high straight, this half is lost.",
        "Every bet in the hand was made with both readings in mind.",
        "against 1,326 in hold'em and 270,725 in Omaha",
    ):
        assert words in copy, f"the Rules page lost {words!r}"
