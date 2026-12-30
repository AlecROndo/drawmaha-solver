"""The homepage, the solver and the research page promise only what the site serves.

`web/main-viz` holds the three as hand-written HTML over plain TypeScript.
Its own vitest suite holds what the scripts compute and print; this file
holds what a page can get wrong with every script right: a link to a route
nobody serves, a request to another host, a font or an icon that is not
there, a top bar that says something else than every other page's, and the
sentences that keep the homepage's demonstration honest.
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "web" / "main-viz"
PAGES = ("index.html", "solver.html", "research.html")
# The nav item each page is, or None: the homepage is none of them.
CURRENT = {"index.html": None, "solver.html": "/solver", "research.html": "/research"}
SITE_TSX = ROOT / "web" / "rung0-viz" / "src" / "ui" / "site.tsx"
REPO = "https://github.com/AlecROndo/drawmaha-solver"


def _page(name: str) -> str:
    """One page's HTML as committed."""
    return (APP / name).read_text()


def _sources() -> dict[str, str]:
    """Every page, script and sheet the build bundles, by path: the tests are run, not built."""
    files = [APP / name for name in PAGES]
    files += [p for p in (APP / "src").rglob("*") if p.suffix in (".ts", ".css") and ".test." not in p.name]
    return {str(p.relative_to(APP)): p.read_text() for p in files}


def _routes() -> set[str]:
    """Every address the deploy answers: the rewrites of `vercel.json`, and `/`, which is a file."""
    return {r["source"] for r in json.loads((ROOT / "vercel.json").read_text())["rewrites"]} | {"/"}


def _squash(text: str) -> str:
    """Text as a reader sees it: entities decoded, runs of whitespace one space."""
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


@pytest.mark.parametrize("name", PAGES)
def test_every_link_reaches_a_route_the_site_serves(name: str) -> None:
    page = _page(name)
    hrefs = re.findall(r'<a\b[^>]*\bhref="([^"]+)"', page)
    assert hrefs, f"{name}: no links found"
    for href in hrefs:
        if href.startswith(REPO):
            continue
        target, _, fragment = href.partition("#")
        if not target:
            assert f'id="{fragment}"' in page, f"{name}: {href} points at no id on the page"
            continue
        assert target in _routes(), f"{name}: {href} is not a route in vercel.json"


def test_the_solver_links_the_range_explorer() -> None:
    """Full Drawmaha and range against range are at `/explorer` alone; this line is the solver's way to them."""
    assert re.search(r'<a href="/explorer">Full Drawmaha and range vs range', _page("solver.html"))


def test_nothing_is_fetched_from_another_host() -> None:
    """No page, script or sheet names another host, but for the links a reader may follow.

    Those are the repository's in the footer and the papers' and files' in
    the research page, which `src/core/research.ts` builds from the content map.
    """
    for name, text in _sources().items():
        loaded = re.findall(r'\b(?:src|href)="((?:https?:)?//[^"]+)"', re.sub(r"<a\b[^>]*>", "", text))
        loaded += re.findall(r"url\(\s*['\"]?((?:https?:)?//[^)]+)\)", text)
        loaded += re.findall(r"(?:fetch|import)\(\s*[`'\"]((?:https?:)?//[^`'\"]+)", text)
        loaded += re.findall(r"@import[^;]*//[^;]+", text)
        assert not loaded, f"{name} loads {loaded}"


def test_every_font_is_in_the_repo_with_its_licence() -> None:
    fonts = APP / "src" / "fonts"
    named = {Path(ref).name for text in _sources().values() for ref in re.findall(r"[\w./-]+\.woff2", text)}
    held = {p.name for p in fonts.glob("*.woff2")}
    assert named == held, f"named and missing: {named - held}; held and unused: {held - named}"
    for family in {re.split(r"[-.]", name)[0] for name in held}:
        assert "SIL OPEN FONT LICENSE" in (fonts / f"{family}-OFL.txt").read_text().upper(), f"{family} has no licence beside it"


@pytest.mark.parametrize("name", PAGES)
def test_each_page_links_the_sites_icon_and_describes_itself(name: str) -> None:
    page = _page(name)
    assert '<link rel="icon" href="/favicon.svg" type="image/svg+xml">' in page
    assert re.search(r'<meta name="description" content="[^"]{40,}">', page)
    assert page.count("<h1") == 1


def _tsx_href(expr: str) -> str:
    """A JSX href of `site.tsx` as these pages write it: root-relative, or the repository's URL.

    Restated from `tests/test_cover_page.py`, which test modules do not import.
    """
    expr = expr.strip().strip("`'\"")
    return REPO if expr == "REPO" else expr.replace("${REPO}", REPO).replace("${HOME}", "") or "/"


@pytest.mark.parametrize("name", PAGES)
def test_the_top_bar_and_footer_say_what_site_tsx_says(name: str) -> None:
    """The bar's items and the footer's words and links are `site.tsx`'s, in order; the solver, one window, has no footer."""
    source = SITE_TSX.read_text()
    page = _page(name)
    want_nav = [
        (_tsx_href(href), label)
        for label, href in re.findall(r"\{\s*id:\s*'\w+',\s*label:\s*'([^']+)',\s*href:\s*(`[^`]+`|'[^']+')\s*\}", source)
    ]
    assert want_nav, "site.tsx's NAV stopped matching"
    nav = re.search(r'<nav class="nav"[^>]*>(.*?)</nav>', page, re.DOTALL).group(1)
    assert re.findall(r'<a class="navbtn" href="([^"]+)"[^>]*>(.*?)</a>', nav) == want_nav
    current = re.findall(r'href="([^"]+)" aria-current="page"', nav)
    assert current == ([CURRENT[name]] if CURRENT[name] else [])

    if name == "solver.html":
        assert "<footer" not in page
        return
    link = re.compile(r"<li>\s*<a\s+href=(?:\{([^}]*(?:\}[^}]*)?)\}|\"([^\"]+)\")\s*>(.*?)</a>\s*</li>", re.DOTALL)

    def said(footer: str) -> tuple[list[tuple[str, str]], list[str], str]:
        """A footer's links, its column headings and its paragraph."""
        links = [(_tsx_href(a or b), _squash(label)) for a, b, label in link.findall(footer)]
        return links, [_squash(h) for h in re.findall(r"<h4>(.*?)</h4>", footer)], _squash(re.search(r"<p>(.*?)</p>", footer, re.DOTALL).group(1))

    want = said(re.search(r"<footer>(.*?)</footer>", source, re.DOTALL).group(1))
    assert want[0], "site.tsx's footer links stopped matching"
    assert said(re.search(r"<footer>(.*?)</footer>", page, re.DOTALL).group(1)) == want


def test_the_homepages_network_is_called_a_demonstration() -> None:
    """The network trains on finished answers in the browser. It is not the solver, and the page says so where its numbers are."""
    page = _squash(re.sub(r"<[^>]+>", " ", _page("index.html").split("<body>")[1]))
    assert "Demonstration · mini-drawmaha" in page
    assert "demonstration, not the lab's network or its method" in page
    assert "Lower is better ↓" in page


def test_every_sheet_that_moves_something_has_a_reduced_motion_rule() -> None:
    """A sheet with a keyframe animation or a `transform` transition says what a visitor who asked for less motion gets."""
    for name, text in _sources().items():
        if name.endswith(".css") and re.search(r"@keyframes|transition:[^;}]*\btransform\b", text):
            assert "prefers-reduced-motion" in text, f"{name} moves things and has no reduced-motion rule"
    # the figure draws only when `frames.ts` lets it, and that module reads the query for as long as the page is open
    assert "prefers-reduced-motion" in _sources()["src/motion/frames.ts"], "the homepage's figure ignores reduced motion"
    assert "createFrames(" in _sources()["src/motion/figure.ts"], "the homepage's figure draws without asking frames.ts"


def test_the_homepage_without_its_figure_claims_no_training() -> None:
    """With script off, or when the table or the worker fails, the sentences about a demonstration that ran are
    hidden and one that says it did not start is shown: each sentence is marked for the case it is true in."""
    page = _page("index.html")
    said = {kind: _squash(" ".join(re.sub(r"<[^>]+>", " ", m) for m in re.findall(rf'<p class="[^"]*\bwhen-{kind}\b[^"]*">(.*?)</p>', page, re.DOTALL))) for kind in ("on", "off")}
    for claim in ("has just trained in your browser", "Scroll to rewind", "That was a 2,522-weight demonstration"):
        assert claim in said["on"], f"“{claim}” is true only while the figure runs and is not marked `when-on`"
    assert "It could not start in this one." in said["off"]
    sheet = _sources()["src/home.css"]
    assert re.search(r"html:not\(\.js\), html\.no-figure\) [^{]*\.when-on[^{]*\{ display: none; \}", sheet), "home.css no longer hides the running demonstration's sentences when there is no figure"
    assert 'classList.add("js")' in page.split("</head>")[0], "nothing tells the sheet that script is running, so every visitor gets the page without its figure"
    assert "<noscript>" in page


@pytest.mark.parametrize("name", PAGES)
def test_the_top_bar_is_signed_once_beside_the_wordmark(name: str) -> None:
    """Each page's bar carries the byline right after the wordmark, and no page's own sheet uses its class.

    `.signed` belongs to the chrome: a page that reuses the name would move or
    restyle the byline on that page alone.
    """
    page = (APP / name).read_text()
    byline = '<span class="signed"><small>made by</small> Alec Ondo</span>'
    assert page.count('class="signed"') == 1
    assert re.search(r'class="word"[^>]*>drawmaha</a>\s*' + re.escape(byline), page), f"{name} is not signed"
    for sheet in (APP / "src").rglob("*.css"):
        assert sheet.name == "chrome.css" or ".signed" not in sheet.read_text(), f"{sheet.name} restyles the byline"
