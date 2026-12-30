import json
import re
import shlex
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
VERCEL_JSON = REPO_ROOT / "vercel.json"
WEB = REPO_ROOT / "web"

# ---------------------------------------------------------------------------
# The deploy config's one load-bearing, invisible field
# ---------------------------------------------------------------------------
#
# Vercel auto-detects a framework preset when vercel.json does not pin one, and
# the pyproject.toml at the repo root makes it detect "python". A backend
# framework preset appends a `/(.*) -> /python` catch-all to the route table,
# which swallows every path below the explicit rewrites and hands it to a
# serverless function — so /, /rules, /rung0, /rung1, their /assets/* bundles
# and /fonts/* all build correctly into public/ and then never get served.
# Nothing fails: the build is green, the deploy is green, and the site is gone.
#
# `"framework": null` is what turns that off, and it is a single line in a JSON
# file that no other code references. Dropping it during a merge or a config
# regeneration re-breaks the live demo silently, so it gets an explicit test.

def _vercel_config() -> dict:
    return json.loads(VERCEL_JSON.read_text())

def test_framework_detection_is_pinned_off():
    config = _vercel_config()
    # `in` before the value check on purpose: a missing key is the regression,
    # and `config.get("framework") is None` would pass for it.
    assert "framework" in config, (
        'vercel.json must pin "framework": null; without it Vercel detects the '
        '"python" preset from pyproject.toml and routes every path to a function'
    )
    assert config["framework"] is None


def test_the_homepage_is_served_from_the_filesystem():
    # The homepage used to be a python function behind a "/" -> "/api/index"
    # rewrite. It is public/index.html now and the function is gone, so a "/"
    # rewrite coming back (say, from a merge) would point the root at nothing.
    # The Rules tab is the other half: a bare file is not an extensionless
    # URL, so /rules needs its rewrite spelled out the way each rung's is.
    rewrites = {r["source"]: r["destination"] for r in _vercel_config()["rewrites"]}
    assert "/" not in rewrites, 'a "/" rewrite would point the root at a function that no longer exists'
    assert rewrites.get("/rules") == "/rules.html"
    # The Cover — the site's original front page, kept — is the third file.
    assert rewrites.get("/cover") == "/cover.html"

def test_the_product_paths_reach_their_pages():
    # The nav speaks the product's names (Research, Solver, Benchmarks, Play,
    # Rules) over files that kept their build paths. Benchmarks and Releases are
    # static pages like Rules. The solver and the research page are two of
    # web/main-viz's three pages; both addresses opened something else before
    # (the range explorer, the research map), and a merge that brings an old
    # rewrite back puts the old page behind the nav again with every build green.
    # A missing rewrite here is a nav item that 404s while every app still builds.
    rewrites = {r["source"]: r["destination"] for r in _vercel_config()["rewrites"]}
    assert rewrites.get("/benchmarks") == "/benchmarks.html"
    assert rewrites.get("/releases") == "/releases.html"
    assert rewrites.get("/wiki") == "/wiki.html"
    for page in ("solver", "research"):
        assert rewrites.get(f"/{page}") == f"/{page}.html", f"/{page} must open web/main-viz's {page}.html"
        assert (WEB / "main-viz" / f"{page}.html").is_file(), f"web/main-viz/{page}.html is gone"
    # The explorer lived at /solver, a directory, so /solver/ and its index file were addresses people have.
    for old in ("/solver/", "/solver/index.html"):
        assert rewrites.get(old) == "/solver.html", f"{old} must open the solver"
    assert rewrites.get("/explorer") == "/explorer/index.html", "/explorer must open the range explorer"
    # The research map's two drawings keep their own address.
    assert rewrites.get("/research-studies") == "/research-studies/index.html"
    # The write-up, Learn and Play are the three tabs of the rung-3 app, which
    # reads location.pathname to open the right one.
    for path in ("/mini-drawmaha", "/learn", "/play"):
        assert rewrites.get(path) == "/rung3/index.html", f"{path} must open the rung-3 app"


def test_every_path_the_rung3_app_writes_is_rewritten_to_it():
    # The rung-3 app moves between its tabs with history.replaceState, writing
    # the product path of the tab it shows (`PATH_OF` in src/learn.ts). A path
    # it writes that vercel.json does not rewrite to the app works until the
    # reader reloads or shares the address, and then opens another page or a
    # 404. `/research` is the case this guards: it was the write-up's path and
    # is the research page's now.
    source = (HOST_SRC / "learn.ts").read_text()
    table = re.search(r"const PATH_OF: Record<TabId, string> = \{([^}]*)\}", source)
    assert table, "src/learn.ts no longer declares PATH_OF, the path each tab is served at"
    paths = dict(re.findall(r"(\w+):\s*'([^']+)'", table.group(1)))
    assert set(paths) == {"research", "learn", "play"}, f"PATH_OF names {sorted(paths)}, not the three tabs"
    rewrites = {r["source"]: r["destination"] for r in _vercel_config()["rewrites"]}
    for tab, path in paths.items():
        assert rewrites.get(f"/{path}") == "/rung3/index.html", (
            f"the {tab} tab writes /{path} into the address bar, and vercel.json does not send /{path} to the rung-3 app"
        )


def test_static_output_is_served_from_public():
    # The other half of the same contract: the catch-all only mattered because
    # scripts/site/vercel_build.sh writes the visualizers into public/, which Vercel
    # serves filesystem-first once no framework preset outranks it.
    assert _vercel_config()["outputDirectory"] == "public"

def _rungs() -> list[str]:
    """The build script's rungs=(...) list: the apps served at their own name."""
    # Matched, not split: `split("rungs=(")[1]` raises IndexError before the
    # assert below can fire, so renaming the variable in the shell script would
    # fail this test with a traceback about list indices instead of the message
    # written for exactly that case. shlex, not str.split, so the idiomatic
    # `rungs=("rung0" "rung1")` yields rung0 rather than a quote-wrapped token
    # that then fails the rewrite lookup on a config that is actually correct.
    build_script = (REPO_ROOT / "scripts" / "site" / "vercel_build.sh").read_text()
    declaration = re.search(r"^rungs=\(([^)]*)\)", build_script, re.MULTILINE)
    assert declaration, "could not find a rungs=(...) list in scripts/site/vercel_build.sh"
    rungs = shlex.split(declaration.group(1))
    assert rungs, "the rungs=(...) list in scripts/site/vercel_build.sh is empty"
    return rungs


def test_every_rung_the_build_script_emits_has_a_rewrite():
    # scripts/site/vercel_build.sh builds `rungs=(rung0 rung1 ...)` into public/<rung>,
    # but a directory is not a URL: /rung0 with no trailing slash needs an
    # explicit rewrite to its index.html. Adding a rung to the script without
    # adding its rewrite here is the next version of this same silent break.
    rungs = _rungs()

    rewrites = {r["source"]: r["destination"] for r in _vercel_config()["rewrites"]}
    for rung in rungs:
        assert rewrites.get(f"/{rung}") == f"/{rung}/index.html"


# ---------------------------------------------------------------------------
# What an app imports from solver-viz may need no package of solver-viz's
# ---------------------------------------------------------------------------
#
# Two apps import from web/solver-viz/src: /rung3's Learn takes the range
# explorer's model, and web/main-viz takes the mini game's rules and its reader of the
# exported strategies. scripts/site/vercel_build.sh runs `npm ci && npm run
# build` app by app, so when rung3-viz builds, solver-viz/node_modules does not
# exist yet, and main-viz must not lean on it either: each app builds alone.
# `react` is the one package rung3 may reach, resolved from its own
# node_modules (vite.config.ts `dedupe`, tsconfig.app.json `paths`); main-viz
# has no React and may reach none. Any other package imported by a solver-viz
# module reachable from them resolves nowhere on Vercel and fails the deploy,
# while every local check passes because all the apps were installed first.

HOST_SRC = WEB / "rung3-viz" / "src"
GUEST_SRC = WEB / "solver-viz" / "src"
# Each app that imports from solver-viz, with the packages it resolves for it.
RESOLVED_BY = {"rung3-viz": {"react", "react/jsx-runtime"}, "main-viz": set()}
# Every way a module names another, with comments stripped first so prose
# cannot name one. `from '…'` is matched wherever it sits, not only on a line
# that starts with `import`, so a wrapped `import {\n a,\n} from 'pkg'` counts;
# a side-effect `import '…'` and a dynamic `import('…')` are the other two.
COMMENTS = re.compile(r"/\*.*?\*/|^[ \t]*//[^\n]*", re.DOTALL | re.MULTILINE)
SPECS = (
    re.compile(r"""\bfrom\s*['"]([^'"]+)['"]"""),
    re.compile(r"""^\s*import\s*['"]([^'"]+)['"]""", re.MULTILINE),
    re.compile(r"""\bimport\s*\(\s*['"]([^'"]+)['"]\s*\)"""),
)
CSS_IMPORT = re.compile(r"""@import\s+(?:url\()?['"]?([^'")\s;]+)""")


def _specs(text: str, suffix: str) -> list[str]:
    if suffix == ".css":
        return CSS_IMPORT.findall(text)
    text = COMMENTS.sub("", text)
    return [spec for pattern in SPECS for spec in pattern.findall(text)]


def _imports(path: Path) -> list[str]:
    return _specs(path.read_text(), path.suffix)


def test_the_import_scan_reads_wrapped_dynamic_and_side_effect_imports_and_not_comments():
    # The guard below is only as good as this scan: a form it misses is a
    # package that passes locally and fails on Vercel. Each form once, and a
    # comment that names a package the scan must not report.
    module = """\
import { useEffect } from 'react'
import type { X } from './x'
import {
  a,
  b,
} from 'wrapped-package'
import './side-effect.css'
export type { TabId } from './hash'
export { thing } from 'reexported-package'
// a comment that mentions from 'commented-package'
/* and a block one: import 'blocked-package' */
const later = () => import('dynamic-package')
"""
    assert sorted(_specs(module, ".tsx")) == sorted(
        ["react", "./x", "wrapped-package", "./side-effect.css", "./hash", "reexported-package", "dynamic-package"]
    )
    assert _specs("@import 'pkg/sheet.css';\n@import url(\"./local.css\");", ".css") == ["pkg/sheet.css", "./local.css"]


def _resolve(importer: Path, spec: str) -> Path:
    target = importer.parent / spec
    candidates = (
        target,
        *(target.with_name(target.name + ext) for ext in (".ts", ".tsx", ".css")),
        target / "index.ts",
        target / "index.tsx",
    )
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()
    raise AssertionError(f"{importer} imports {spec!r}, which resolves to no file")


def _sources(root: Path) -> list[Path]:
    """The modules and sheets the build bundles: tests are run, not built."""
    return [p for p in root.rglob("*") if p.suffix in (".ts", ".tsx", ".css") and ".test." not in p.name]


@pytest.mark.parametrize("host", RESOLVED_BY)
def test_what_an_app_imports_from_solver_viz_needs_no_package_of_its_own(host: str):
    reached: set[Path] = set()
    queue = [
        _resolve(importer, spec)
        for importer in _sources(WEB / host / "src")
        for spec in _imports(importer)
        if spec.startswith(".") and "solver-viz" in spec
    ]
    assert queue, f"{host} no longer imports anything from solver-viz; take it out of RESOLVED_BY"
    packages: dict[str, Path] = {}
    while queue:
        path = queue.pop()
        if path in reached:
            continue
        reached.add(path)
        assert GUEST_SRC in path.parents, f"{path} is outside {GUEST_SRC}"
        for spec in _imports(path):
            if spec.startswith("."):
                queue.append(_resolve(path, spec))
            else:
                packages.setdefault(spec, path)
    foreign = {spec: str(path.relative_to(WEB)) for spec, path in packages.items() if spec not in RESOLVED_BY[host]}
    assert not foreign, (
        f"solver-viz modules reachable from {host} import {foreign}; {host} may build before "
        "solver-viz/node_modules exists on Vercel, so these resolve to nothing there"
    )
