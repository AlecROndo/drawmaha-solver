"""Write the site's static pages — Rules, Benchmarks, Releases, the wiki — from committed data.

The pages under `web/cover/` are plain HTML served at the root of the site,
beside the three pages of `web/main-viz` (the homepage, the solver, the
research page).
Their charts are inline SVG and their tables are numbers, and every one of
those numbers is read here from a file in the repository, never typed:

* `README.md` — the results table (one row per game, with its method, what it
  is graded against and its grade) and the rock-paper-scissors run's line;
* `figures/rung3/grades.json` — the four regret rules' race, every mark;
* `figures/rung4/pot_1-256x4-s16000-lr5e-4.json` — the Deep CFR grades;
* `web/rung1-viz/src/data/solve.json`, `web/rung2-viz/src/data/solve.json` —
  the Kuhn and Leduc solves the live demos draw;
* `src/drawmaha_solver/minidrawmaha/answer/releases.py` — the release
  catalogue, read with `ast` rather than imported, so this script needs
  nothing beyond the standard library.

The one fact with no committed home is the release tags' publication dates
(`PUBLISHED`, from `gh release list`), named where it is set.

Run it after any of those files changes; the pages are its output and are
never edited by hand (`tests/test_cover_page.py` regenerates them in memory
and fails on any difference):

    uv run python scripts/site/make_static_pages.py

The chrome — the top bar, the footer — is the markup `site.tsx` renders in
the apps, written out as HTML with the same classes so the linked
`/theme.css` styles both the same way. Each page links `/fonts.css`
and `/theme.css` and carries one inline `<style>` of page layout.
"""

from __future__ import annotations

import ast
import html
import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wiki  # noqa: E402  (scripts/site/wiki.py, beside this file)

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "web" / "cover"
REPO = "https://github.com/AlecROndo/drawmaha-solver"
ME = "scripts/site/make_static_pages.py"


def load(rel: str):
    return json.loads((ROOT / rel).read_text())


def esc(text: object) -> str:
    return html.escape(str(text), quote=True)


# ===================================================================== data

# ------------------------------------------------------------ the README

# The README's results table names the method in its own words; three cells
# say "rung" or "ladder", which the product's pages leave to the README. Each
# is reworded here by its exact text, so a README edit that changes one fails
# loudly instead of slipping the old word through.
REWORD = {
    "rung 3's grader and rung 3's answer": "the same exact walk and the tabular answer",
    "a head-to-head checkpoint ladder and a trained exploiter": (
        "head-to-head checkpoint matches and a trained exploiter"
    ),
}

# Where each results row is told on the Benchmarks page, in the README's order.
BENCH_ANCHORS = ("rps", "kuhn", "leduc", "mini", "deep", "full")


def readme_results() -> list[dict[str, str]]:
    """The README's results table: game, method, graded against, the grade and what it is in."""
    lines = (ROOT / "README.md").read_text().splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("| Rung | Game |"))
    rows = []
    for line in lines[start + 2 :]:
        if not line.startswith("|"):
            break
        cells = [c.strip() for c in line.strip("|").split("|")]
        _, game, method, against, result, _ = cells
        against = REWORD.get(against, against)
        number = re.search(r"\d+\.\d+", result)
        if number:
            grade = number.group(0)
            note = result.replace(grade, "", 1)
            # "LCFR wins: 0.061 chips/hand …" — the label before the colon is the method's
            note = re.sub(r"^[^:]*:\s*", "", note) if ":" in result[: number.start()] else note
            note = re.sub(r"\s+", " ", note).strip()
        else:
            grade, note = "—", result
        rows.append({"game": game, "method": method, "against": against, "grade": grade, "note": note})
    assert len(rows) == len(BENCH_ANCHORS), f"the README's results table has {len(rows)} rows"
    for row, anchor in zip(rows, BENCH_ANCHORS):
        row["anchor"] = anchor
        for cell in row.values():
            assert not re.search(r"\b(rungs?|ladder)\b", cell, re.IGNORECASE), f"README cell {cell!r} needs a REWORD"
    return rows


def readme_rps() -> dict[str, object]:
    """Rock-paper-scissors' self-play average, its grade, and what it earns against a 50%-rock opponent."""
    text = (ROOT / "README.md").read_text()
    m = re.search(
        r"Self-play average strategy reaches \(([\d.]+), ([\d.]+), ([\d.]+)\) after (\S+) iterations, "
        r"exploitable for ([\d.]+) chips/round; against a 50%-rock opponent the ledger converges to pure "
        r"paper and earns \+([\d.]+)/round \(best response: \+([\d.]+)\)",
        text,
    )
    assert m, "the README's rock-paper-scissors line changed; update readme_rps"
    rock, paper, scissors, iterations, grade, earned, best = m.groups()
    return {
        "average": (float(rock), float(paper), float(scissors)),
        "iterations": iterations,
        "grade": grade,
        "earned": earned,
        "best": best,
    }


def readme_kuhn_table() -> list[tuple[str, str, str, str]]:
    """The README's Kuhn table: iterations, average and current exploitability, game value."""
    lines = (ROOT / "README.md").read_text().splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("| iterations | exploitability (average)"))
    rows = []
    for line in lines[start + 2 :]:
        if not line.startswith("|"):
            break
        rows.append(tuple(c.strip() for c in line.strip("|").split("|")))
    assert len(rows) == 5
    return rows


# ------------------------------------------------------------ grades

RUNG3 = load("figures/rung3/grades.json")
POT_ONE = load("figures/rung4/pot_1-256x4-s16000-lr5e-4.json")

RULES = (("lcfr", "LCFR"), ("vanilla", "Vanilla"), ("cfrplus", "CFR+"), ("dcfr", "DCFR"))


def race() -> dict[str, list[tuple[float, float]]]:
    """Each regret rule's linear average by hands per seat: iteration × the run's workers."""
    out: dict[str, list[tuple[float, float]]] = {}
    for rule, name in RULES:
        pts = []
        for key, entry in RUNG3.items():
            parts = key.split("/")
            if len(parts) == 3 and parts[0] == rule and parts[2] == "linear":
                pts.append((int(parts[1]) * entry["workers"], entry["exploitability"]))
        out[name] = sorted(pts)
    return out


def deep_marks(grades: dict, column: str) -> list[tuple[float, float]]:
    return sorted(
        (entry["hands_per_seat"], entry["exploitability"])
        for key, entry in grades.items()
        if key.endswith(f"/{column}")
    )


def at(points: list[tuple[float, float]], hands: float) -> float:
    return next(v for x, v in points if x == hands)


RACE = race()
LCFR = RACE["LCFR"]
# The ÷ pot arm's exact average: the one Deep CFR run taken to the race's own endpoint, 20M hands per
# seat, and the best graded Deep CFR object (0.068 at 10M). Its last mark is where the table has passed it.
DEEP = deep_marks(POT_ONE, "exact")
DEEP_HANDS = DEEP[-1][0]
# The ÷ √pot arm, stopped at 2M hands: the pot-weighting comparison is read at its last mark.
# The last mark at which the net is under the table, and the first at which it is not.
LEAD_HANDS = max(x for x, v in DEEP if v < at(LCFR, x))
assert LEAD_HANDS == 10_000_000, "the pages say the net leads to ten million hands"
UNIFORM = RUNG3["uniform_random"]["exploitability"]


def g3(v: float) -> str:
    """A grade as the pages print it: three decimals, or two significant figures under 0.01."""
    return f"{v:.3f}" if v >= 0.01 else f"{v:.2g}"


def g4(v: float) -> str:
    """A grade to four decimals, for two grades that agree to three: the net's last two marks, 0.0679 and 0.0685."""
    return f"{v:.4f}"


def hands(v: float) -> str:
    if v >= 1e6:
        return f"{v / 1e6:g} million"
    return f"{v / 1e3:g} thousand"


def short_hands(v: float) -> str:
    if v >= 1e6:
        return f"{v / 1e6:g}M"
    if v >= 1e3:
        return f"{v / 1e3:g}k"
    return f"{v:g}"


# ------------------------------------------------------------ the smaller games' solves, and the mini game's size

KUHN = load("web/rung1-viz/src/data/solve.json")
LEDUC = load("web/rung2-viz/src/data/solve.json")
MINI_INFOSETS = load("web/rung3-viz/src/data/exploit_by_reach.json")["infosets"]


# ------------------------------------------------------------ a card

SUIT_KEY = {"♠": "s", "♥": "h", "♦": "d", "♣": "c"}


def card_span(face: str) -> str:
    """One card as the theme's `.cardface`, the bleed pip: the rank in a `<b>` (a ten prints as `T`, one character like every other rank, as the apps print it; the `aria-label` keeps the face's own `10`, which a screen reader says as a number), the suit glyph in an `<i>` the theme crops at the card's lower-right edge, the suit's ink picked by `su-<letter>`."""
    rank, glyph = face[:-1], face[-1]
    rank = "T" if rank == "10" else rank  # one character like every other rank, as the apps print it
    return (
        f'<span class="pc cardface su-{SUIT_KEY[glyph]}" role="img" aria-label="{face}">'
        f'<b>{rank}</b><i aria-hidden="true">{glyph}</i></span>'
    )


# ------------------------------------------------------------ releases

def _module_constants(path: Path) -> dict[str, object]:
    tree = ast.parse(path.read_text())
    out = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            try:
                out[node.targets[0].id] = ast.literal_eval(node.value)
            except ValueError:
                pass
    return out


# When each release tag was published on GitHub (`gh release list`, read 2026-10-29).
PUBLISHED = {
    "rung3-lcfr-2m": "2026-10-02",
    "rung4-deep-t500": "2026-10-26",
    "rung4-deep-pot0.5-t200": "2026-10-28",
}

ANSWER = ROOT / "src" / "drawmaha_solver" / "minidrawmaha" / "answer"


def releases() -> list[dict[str, object]]:
    """`RELEASES` in releases.py, each with its grade read from the file and key the catalogue names."""
    names = _module_constants(ANSWER / "strategy.py") | _module_constants(ANSWER / "releases.py")
    pack_release = _module_constants(ANSWER / "deal_pack.py")["PACK_RELEASE"]
    out = []
    for node in ast.walk(ast.parse((ANSWER / "releases.py").read_text())):
        if not (isinstance(node, ast.Call) and getattr(node.func, "id", None) == "Release"):
            continue
        fields = {}
        for kw in node.keywords:
            fields[kw.arg] = names[kw.value.id] if isinstance(kw.value, ast.Name) else ast.literal_eval(kw.value)
        entry = load(fields["grade_file"])[fields["grade_key"]]
        hands_per_seat = entry.get("hands_per_seat") or entry["iteration"] * entry["workers"]
        if "config" in entry:
            cfg = entry["config"]
            column = fields["grade_key"].split("/")[2]
            mark = int(fields["grade_key"].split("/")[1])
            what = (
                f"Deep CFR, {cfg['depth']} × {cfg['width']} net, "
                f"{'the policy net Π' if column == 'pi' else 'the exact average'} at iteration {mark}"
            )
            if cfg.get("pot_power") == 0.5:
                what += ", regret targets ÷ √pot"
        else:
            what = f"Tabular {entry['rule'].upper()}, the {entry['column']} average at {entry['iteration']:,} iterations"
        if fields["directory"] is not None:
            shipped = [("/explorer", "Range explorer"), ("/learn", "Learn")]
            command = f"uv run minidraw-ranges --release {fields['name']}"
        elif fields["name"] == pack_release:
            shipped = [("/play", "Play")]
            command = "uv run minidraw-deals"
        else:
            shipped = []
            command = None
        out.append(
            {
                "name": fields["name"],
                "tag": fields["tag"],
                "asset": fields["asset"],
                "published": PUBLISHED[fields["tag"]],
                "what": what,
                "grade": entry["exploitability"],
                "hands": hands_per_seat,
                "source": f"{fields['grade_file']} · {fields['grade_key']}",
                "shipped": shipped,
                "command": command,
            }
        )
    assert len(out) == 5, f"releases.py names {len(out)} releases"
    return sorted(out, key=lambda r: (r["published"], r["name"]), reverse=True)


# ===================================================================== charts

# One chart language for the site: an L of two hairlines with a small cross at each far end, 1.5 px
# lines, a ring at a checkpoint and a dot at the end, and each line's name and last value written
# there. Every chart is drawn twice, for a desk and for a phone, and the page shows one: text in a
# drawing scaled to a phone's width would be 5 px high.
WIDE, NARROW = 760, 350
LOG_TITLE = "<b>exploitability, chips/hand</b> · lower is better ↓ · both axes log"
CHAR = 7.2  # DM Mono's advance at 12 px


def _drawings(draw, label: str) -> str:
    """`draw(width, narrow)` called for both widths, each result set in its own `<svg>`."""
    out = []
    for w, narrow in ((WIDE, False), (NARROW, True)):
        h, body, xs = draw(w, narrow)
        cols = f' data-x="{" ".join(f"{x:.1f}" for x in xs)}"' if xs else ""
        out.append(
            f'<svg class="{"c-phone" if narrow else "c-desk"}" viewBox="0 0 {w} {h}" style="max-width:{w}px" '
            f'role="img" aria-label="{esc(label)}"{cols}>{body}</svg>'
        )
    return "".join(out)


def line_chart(
    series: list[dict],
    *,
    h: int,
    x: tuple[float, float],
    y: tuple[float, float],
    xticks: list[tuple[str, float]],
    yticks: list[tuple[str, float]],
    xend: tuple[str, str],
    title: str,
    label: str,
    stops: list[float],
) -> str:
    """Lines on log–log axes, each named at its end with its last value.

    `series`: dicts of `name`, `pts` [(x, y)], `cls` (`r-subject` ink, `r-second` accent, `r-third` draw
    blue dotted, `r-control` muted dashed), `last` (the printed value), and optionally `trace`, a denser
    run of the same quantity drawn faint behind. `x` and `y` are the axes' ranges, `xend` the last x value
    and its unit, `stops` the checkpoints a reader can step through.
    """
    room = max(len(f"{s['name']} {s['last']}") for s in series) * CHAR + 18

    def draw(w: int, narrow: bool):
        left, top, bottom = 44, 8, 46 if narrow else 30
        pw, ph = w - left - room, h - top - bottom

        def X(v: float) -> float:
            return left + math.log(v / x[0]) / math.log(x[1] / x[0]) * pw

        def Y(v: float) -> float:
            return top + (1 - math.log(v / y[0]) / math.log(y[1] / y[0])) * ph

        def path(pts) -> str:
            return "M" + "L".join(f"{X(a):.1f} {Y(b):.1f}" for a, b in pts)

        right, foot = left + pw, top + ph
        o = [f'<path class="c-grid" d="M{left} {Y(v):.1f}H{right:.1f}"/>' for _, v in yticks if v < y[1]]
        o.append(f'<path class="c-axis" d="M{left} {top}V{foot}H{right:.1f}"/>')
        for cx, cy in ((left, top), (right, foot), (right, top)):
            o.append(f'<path class="c-axis" d="M{cx - 5:.1f} {cy}h10M{cx:.1f} {cy - 5}v10"/>')
        o += [f'<text class="c-tick" x="{left - 10}" y="{Y(v) + 4:.1f}" text-anchor="end">{t}</text>' for t, v in yticks]
        o += [f'<text class="c-tick" x="{X(v):.1f}" y="{foot + 20}" text-anchor="middle">{t}</text>' for t, v in xticks]
        last, unit = xend
        if narrow:  # no room on one line beside the ticks: the unit goes under
            o.append(f'<text class="c-tick" x="{right:.1f}" y="{foot + 20}" text-anchor="middle">{last}</text>')
            o.append(f'<text class="c-tick" x="{right:.1f}" y="{foot + 38}" text-anchor="end">{unit}</text>')
        else:
            o.append(f'<text class="c-tick" x="{right:.1f}" y="{foot + 20}" text-anchor="end">{last} {unit}</text>')
        o.append(f'<path class="c-at" d="M{X(stops[-1]):.1f} {top}V{foot}"/>')
        o.append('<g class="c-draw">')
        o += [f'<path class="c-trace" d="{path([p for p in s["trace"] if p[0] >= x[0]])}"/>' for s in series if "trace" in s]
        for s in series:
            o.append(f'<path class="c-line {s["cls"]}" d="{path(s["pts"])}"/>')
            o += [f'<circle class="c-pt {s["cls"]}" cx="{X(a):.1f}" cy="{Y(b):.1f}" r="2"/>' for a, b in s["pts"][:-1]]
        o.append("</g>")
        ends = sorted(([Y(s["pts"][-1][1]), s] for s in series), key=lambda e: e[0])
        for a, b in zip(ends, ends[1:]):  # two lines that end together: their names part by a line's height
            if b[0] - a[0] < 16:
                a[0], b[0] = (a[0] + b[0]) / 2 - 8, (a[0] + b[0]) / 2 + 8
        for ty, s in ends:
            ex, ey = s["pts"][-1]
            o.append(f'<circle class="c-dot {s["cls"]}" cx="{X(ex):.1f}" cy="{Y(ey):.1f}" r="3"/>')
            o.append(f'<text class="c-end {s["cls"]}" x="{X(ex) + 10:.1f}" y="{ty + 4:.1f}">{esc(s["name"])} <tspan>{s["last"]}</tspan></text>')
        return h, "".join(o), [X(v) for v in stops]

    return f'<div class="chart"><p class="c-title">{title}</p><div class="c-plot">{_drawings(draw, label)}</div></div>'


def bar_chart(
    rows: list[tuple[str, float, str, str]], *, title: str, label: str, top: float | None = None, guide: float | None = None
) -> str:
    """Thin bars from zero, one row each: (name, value, printed value, class), the value written at the bar's end.

    `top` is the value at full width (the largest row by default); `guide` sets a dashed line across the rows.
    """
    top = top or max(v for _, v, _, _ in rows)
    left = max(len(name) for name, *_ in rows) * CHAR + 14
    room = max(len(printed) for _, _, printed, _ in rows) * CHAR + 12
    h = len(rows) * 28 + 8

    def draw(w: int, narrow: bool):
        pw = w - left - room
        o, texts = ['<g class="c-draw">'], []
        for i, (name, v, printed, cls) in enumerate(rows):
            y, bw = 8 + i * 28, max(1, v / top * pw)
            o.append(f'<rect class="c-bar {cls}" x="{left:.1f}" y="{y}" width="{bw:.1f}" height="8"/>')
            texts.append(f'<text class="c-tick" x="{left - 12:.1f}" y="{y + 8}" text-anchor="end">{esc(name)}</text>')
            texts.append(f'<text class="c-end" x="{left + bw + 8:.1f}" y="{y + 8}"><tspan>{printed}</tspan></text>')
        o.append("</g>")
        o.append(f'<path class="c-axis" d="M{left:.1f} 0V{h}"/>')
        if guide:
            o.append(f'<path class="c-guide" d="M{left + guide / top * pw:.1f} 0V{h}"/>')
        return h, "".join(o + texts), []

    return f'<div class="chart"><p class="c-title">{title}</p>{_drawings(draw, label)}</div>'


def readout(names: list[str], stops: list[str], cols: list[list[str]], unit: str, fixed: tuple[tuple[str, str], ...] = ()) -> str:
    """The numbers of one checkpoint, printed for the last; the page's script writes another's as a reader points at it.

    `cols` holds one list of values per stop, in the order of `names`; `fixed` rows never change.
    """
    rows = "".join(f"<span>{n}</span><b data-v>{v}</b>" for n, v in zip(names, cols[-1]))
    rows += "".join(f"<span>{n}</span><b>{v}</b>" for n, v in fixed)
    return (
        f'<div class="readout" data-at="{esc(json.dumps(stops, ensure_ascii=False))}" data-cols="{esc(json.dumps(cols, ensure_ascii=False))}">'
        f'<p class="c-label">At <b data-now>{stops[-1]}</b> {unit}</p>{rows}</div>'
    )


def facts(label: str, rows: list[tuple[str, str]]) -> str:
    """Numbers beside a chart that has no checkpoints to step through: a label, then name and value."""
    return f'<div class="facts"><p class="c-label">{label}</p>' + "".join(f"<span>{n}</span><b>{v}</b>" for n, v in rows) + "</div>"


def figrow(chart: str, *aside: str) -> str:
    """A chart with its numbers and its sentences in the margin beside it."""
    return f'<div class="figrow">{chart}<aside>{"".join(aside)}</aside></div>'


HANDS_AXIS = dict(x=(1e5, 2e7), y=(0.04, 5), xticks=[("100k", 1e5), ("1M", 1e6)], yticks=[("1", 1), ("0.1", 0.1)],
                  xend=("20M", "hands per seat"), title=LOG_TITLE, h=340)


def equal_hands_chart() -> str:
    """Deep CFR's exact average against the table, at equal hands per seat."""
    return line_chart(
        [
            {"name": "LCFR", "pts": LCFR, "cls": "r-subject", "last": g3(LCFR[-1][1])},
            {"name": "Deep CFR", "pts": DEEP, "cls": "r-second", "last": g3(DEEP[-1][1])},
        ],
        **HANDS_AXIS,
        stops=[x for x, _ in LCFR],
        label="Exploitability by hands per seat: Deep CFR's exact average against tabular LCFR",
    )


def race_chart() -> str:
    """The four regret rules on mini-drawmaha, every graded mark."""
    inks = {"CFR+": "r-control", "DCFR": "r-third", "Vanilla": "r-second", "LCFR": "r-subject"}
    return line_chart(
        [{"name": n, "pts": RACE[n], "cls": cls, "last": g3(RACE[n][-1][1])} for n, cls in inks.items()],
        **HANDS_AXIS,
        stops=[x for x, _ in LCFR],
        label="Exploitability by hands per seat for four regret rules on mini-drawmaha",
    )


# ===================================================================== chrome

NAV = (("research", "Research", "/research"), ("solver", "Solver", "/solver"), ("play", "Play", "/play"),
       ("benchmarks", "Benchmarks", "/benchmarks"), ("rules", "Rules", "/rules"), ("wiki", "Wiki", "/wiki"))


def top_bar(here: str) -> str:
    """The site's top bar, `site.tsx`'s `TopBar` as HTML; `here` is the `NAV` key of the page it stands on.

    `.drift` is the empty element `/drift.js` draws the bar's strand in, and `.navrule` the blue rule a page change moves.
    """
    items = "\n".join(
        f'      <a class="navbtn" href="{href}"{" aria-current=\"page\"" if key == here else ""}>{label}</a>'
        for key, label, href in NAV
    )
    return f"""<header class="top" id="bar">
  <div class="wrap">
    <a class="word" href="/" aria-label="drawmaha, home">drawmaha</a>
    <span class="signed"><small>made by</small> Alec Ondo</span>
    <span class="drift" aria-hidden="true"></span>
    <nav class="nav" aria-label="Site">
{items}
      <i class="navrule" aria-hidden="true"></i>
    </nav>
  </div>
</header>"""


FOOTER = f"""<footer>
  <div class="wrap">
    <div class="foot-cols">
      <div class="foot-about">
        <p>A research project by Alec Ondo. A heads-up pot-limit Drawmaha solver, built one solved game at a time, each graded against a known answer. Python, NumPy and torch; training on Modal; the site on Vercel. The code, the graders and the data behind every figure are public.</p>
      </div>
      <div>
        <h4>Product</h4>
        <ul>
          <li><a href="/explorer">Range explorer</a></li>
          <li><a href="/play">Play the solver</a></li>
          <li><a href="/rules">Rules of Drawmaha</a></li>
          <li><a href="/releases">Releases</a></li>
        </ul>
      </div>
      <div>
        <h4>Research</h4>
        <ul>
          <li><a href="/mini-drawmaha">Mini-drawmaha, solved</a></li>
          <li><a href="/learn">Learn</a></li>
          <li><a href="/benchmarks">Benchmarks</a></li>
          <li><a href="{REPO}/blob/main/paper/drawmaha-ml-survey.pdf">ML survey (PDF)</a></li>
        </ul>
      </div>
      <div>
        <h4>Resources</h4>
        <ul>
          <li><a href="/wiki">Wiki</a></li>
          <li><a href="{REPO}">GitHub</a></li>
          <li><a href="{REPO}/tree/main/figures">Figure data</a></li>
          <li><a href="{REPO}/releases">Strategy packs</a></li>
        </ul>
      </div>
    </div>
    <div class="foot-line">
      <span>© 2026 Alec Ondo · Built in public</span>
      <a href="{REPO}">github.com/AlecROndo/drawmaha-solver</a>
    </div>
  </div>
</footer>"""

# Shared by every page's inline style: the links, the code, the cards. Page
# layout follows it per page. Nothing here moves but a link's colour.
BASE_CSS = """
/* Page layout only; the chrome, the tokens and the type come from /theme.css. */
main { padding-bottom: 0; }
.prose a, .fig-cap a, .note a { color: var(--accent); text-decoration: underline; text-decoration-color: var(--rule-2); text-underline-offset: 3px; transition: text-decoration-color 0.15s; }
.prose a:hover, .fig-cap a:hover, .note a:hover { text-decoration-color: var(--accent); }
code { font-family: var(--mono); font-size: max(12px, 0.86em); background: var(--paper-2); padding: 1px 5px; border-radius: var(--r-1); color: var(--ink); overflow-wrap: anywhere; }
/* cards */
.pc { --w: 46px; } /* the theme's .cardface at the page's size */
"""


# The frame and the chart language of Rules, Benchmarks and Releases: the main site's own page frame
# (web/main-viz), the window's width inside 48 px, in the theme's token names.
FRAME_CSS = """
:root { --edge: max(var(--gutter), calc((100vw - 1760px) / 2)); --faint: #8a94a3; }
main.wrap { max-width: none; padding: 48px var(--edge) 0; }
footer .wrap { max-width: none; padding: 0 var(--edge); }
h1 { font-size: 56px; line-height: 1.06; letter-spacing: -0.045em; }
h1 span { color: var(--faint); }
h2 { font-size: 36px; line-height: 1.08; letter-spacing: -0.035em; text-wrap: balance; }
.lede { max-width: 46ch; margin: 24px 0 0; line-height: 1.55; text-wrap: pretty; }
.eyebrow { margin-bottom: 16px; }
.sec { padding-top: 96px; }
.body { max-width: 640px; margin: 16px 0 0; color: var(--ink-2); }
.arrow { display: inline-block; font: var(--t-label); letter-spacing: var(--track-label); text-transform: uppercase; color: var(--ink); text-decoration: none; border-bottom: 1px solid var(--ink); padding-bottom: 3px; transition: color 0.15s, border-color 0.15s; }
.arrow.on::after { content: ' →'; }
.arrow:hover { color: var(--accent); border-color: var(--accent); }
.c-label { font: var(--t-label); letter-spacing: var(--track-label); text-transform: uppercase; color: var(--ink-3); margin: 0; }
.c-label b { color: var(--ink); font-weight: 500; }
.mono { font: 400 12px/1.5 var(--mono); color: var(--ink-3); margin: 0; }
.unseen { position: absolute; width: 1px; height: 1px; margin: 0; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
/* a moving figure (web/cover/*-figure.js): held back until its module has laid it out, so the plain list under it does not flash */
.js [data-figure]:not([data-live]) { visibility: hidden; }
/* the chart language */
.chart { min-width: 0; }
.chart svg { display: block; width: 100%; height: auto; overflow: visible; }
.chart text { font: 400 12px/1 var(--mono); }
.chart .c-phone { display: none; }
.c-title { margin: 0 0 14px; font: 400 12px/1.4 var(--mono); color: var(--ink-3); }
.c-title b { font-weight: 400; color: var(--ink); }
.c-axis { fill: none; stroke: var(--rule-2); }
.c-grid { stroke: var(--rule); }
.c-tick { fill: var(--ink-3); }
.c-line { fill: none; stroke: var(--c); stroke-width: 1.5; stroke-linejoin: round; stroke-linecap: round; }
.c-trace { fill: none; stroke: var(--rule-2); stroke-linejoin: round; }
.c-pt { fill: var(--paper); stroke: var(--c); }
.c-dot, .c-bar { fill: var(--c); }
.c-end { fill: var(--c); }
.c-end tspan { fill: var(--ink); font-weight: 500; }
.c-guide { fill: none; stroke: var(--ink); stroke-dasharray: 3 4; }
.c-at { stroke: var(--ink-3); visibility: hidden; }
.r-subject { --c: var(--series-1); }
.r-second { --c: var(--series-2); }
.r-control { --c: var(--series-3); }
.r-third { --c: var(--series-4); }
.c-line.r-control { stroke-dasharray: 5 4; }
.c-line.r-third { stroke-dasharray: 1.5 3.5; }
/* a chart draws once as it comes into view; only the script hides it, so with none, or on paper, it is whole */
.c-draw { clip-path: inset(-8px); transition: clip-path 700ms var(--ease-out); }
.c-draw.is-waiting { clip-path: inset(-8px 100% -8px -8px); }
@media print { .c-draw.is-waiting { clip-path: none; } }
@media (prefers-reduced-motion: reduce) { .c-draw { transition: none; } }
@media (max-width: 768px) {
  main.wrap { padding-top: 32px; }
  h1 { font-size: 36px; }
  h2 { font-size: 26px; }
  .sec { padding-top: 64px; }
  .chart .c-desk { display: none; }
  .chart .c-phone { display: block; }
}
"""

# A chart waits undrawn until a third of it is in the window. Without the script, or under reduced
# motion, it is simply there.
DRAW_JS = """
  if (!matchMedia('(prefers-reduced-motion: reduce)').matches) {
    var seen = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (!e.isIntersecting) return;
        e.target.querySelectorAll('.c-draw').forEach(function (g) { g.classList.remove('is-waiting'); });
        seen.unobserve(e.target);
      });
    }, { threshold: 0.35 });
    document.querySelectorAll('.chart').forEach(function (c) {
      c.querySelectorAll('.c-draw').forEach(function (g) { g.classList.add('is-waiting'); });
      seen.observe(c);
    });
  }
"""


def figure_scripts(module: str) -> tuple[str, str]:
    """A moving figure's two scripts: one line before it that holds its plain markup back, and the module that lays it out.

    If the module does not load, the line is undone and the plain markup shows.
    """
    root = "document.documentElement.classList"
    return (
        f"<script>{root}.add('js')</script>",
        f'\n<script type="module" src="/{module}" onerror="{root}.remove(\'js\')"></script>',
    )


def page(*, title: str, description: str, here: str, css: str, body: str, sources: str, script: str = "") -> str:
    return f"""<!doctype html>
<!-- Written by {ME} from {sources}.
     Do not edit by hand: change the generator and run `uv run python {ME}`. -->
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<meta name="theme-color" content="#ffffff">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="/fonts.css">
<link rel="stylesheet" href="/theme.css">
<style>{BASE_CSS}{css}</style>
<script type="module" src="/drift.js"></script>
</head>
<body>
{top_bar(here)}
<main class="wrap">
{body}
</main>
{FOOTER}{script}
</body>
</html>
"""


# ===================================================================== rules

RANKS = {"A": "ace", "K": "king", "Q": "queen", "J": "jack", "T": "ten", "9": "nine", "7": "seven", "4": "four"}
SUITS = {"s": ("♠", "spades"), "h": ("♥", "hearts"), "d": ("♦", "diamonds"), "c": ("♣", "clubs")}


def figure_card(code: str, plays: str) -> str:
    """One card of the Rules figure, as `rules-figure.js` reads it: its code, and the halves of the pot it plays in."""
    glyph, suit = SUITS[code[1]]
    return (
        f'<span class="cardface su-{code[1]}{"" if plays else " dim"}" data-card="{code}" data-plays="{plays}" '
        f'role="img" aria-label="{RANKS[code[0]]} of {suit}"><b>{code[0]}</b><i aria-hidden="true">{glyph}</i></span>'
    )


def rules() -> str:
    """The Rules page: one holding scored both ways, the six stations of a hand, and why the game is unsolved."""
    holdings = math.comb(52, 5)
    holdem, omaha = math.comb(52, 2), math.comb(52, 4)
    discards = 2**5
    hold, module = figure_scripts("rules-figure.js")

    hand = "".join(figure_card(c, p) for c, p in (("As", "draw"), ("Ks", "omaha draw"), ("Ts", "omaha draw"), ("7h", "draw"), ("7d", "draw")))
    board = "".join(figure_card(c, p) for c, p in (("Qs", "omaha"), ("Js", "omaha"), ("7c", ""), ("4d", ""), ("9s", "omaha")))

    def cards(faces: str) -> str:
        return "".join(card_span(face) for face in faces.split())

    # one hand, the same at every station: (name, label, a betting round?, cards, what happens)
    stations = [
        ("Deal", "1 · no betting", False, cards("A♠ K♠ 7♥ 7♦ 3♣"),
         "Five cards to each player, face down. Both players put in an ante, a forced bet, and nobody bets before the flop: a bomb pot."),
        ("Flop", "2 · betting round", True, cards("Q♠ J♠ 7♣"), "Three cards to the board, face up and shared."),
        ("Draw", "3 · no betting", False,
         f'<span class="gone">{cards("3♣")}</span><span class="to" role="img" aria-label="thrown for">→</span>{cards("10♠")}',
         "Each player discards none to all five and takes as many back. A player who draws exactly one card gets it dealt face up; keep it, or take the next one face down."),
        ("Turn", "4 · betting round", True, cards("4♦"), "A fourth card to the board."),
        ("River", "5 · betting round", True, cards("9♠"), "The fifth and last board card."),
        ("Showdown", "6 · the pot splits", False, cards("9♦ 8♥ 7♠ 6♣ 5♦"),
         "The other player shows a straight. It wins the draw half and your straight flush wins the Omaha half, so each takes half the pot. A tie for a half splits that half."),
    ]
    streets = "".join(
        f'<li{" data-bet" if bet else ""}><p class="c-label">{label}</p><h3>{name}</h3>'
        f'<div class="st-cards">{shown}</div><p class="st-say">{text}</p></li>'
        for name, label, bet, shown, text in stations
    )
    sizes = bar_chart(
        [("Hold'em", holdem, f"{holdem:,}", "r-control"), ("Omaha", omaha, f"{omaha:,}", "r-control"), ("Drawmaha", holdings, f"{holdings:,}", "r-subject")],
        title="<b>holdings a player can be dealt</b>",
        label=f"Holdings a player can be dealt: {holdem:,} in hold'em, {omaha:,} in Omaha, {holdings:,} in Drawmaha",
    )
    body = f"""
<section class="hero" id="hand">
  <div>
    <p class="eyebrow">Rules</p>
    <h1>Omaha meets<br><span>five-card draw.</span></h1>
    <p class="lede">Drawmaha is a poker game with a split pot, played here by two players. Each holds five private cards, may swap any of them once, and shares five board cards with the other. Half the pot goes to the best Omaha hand, two held cards with three from the board. The other half goes to the best five-card hand held.</p>
    <p class="next"><a class="arrow" href="#streets">One hand, street by street ↓</a></p>
  </div>
  {hold}
  <div class="fig two" data-figure="two-readings" role="group" aria-label="One holding scored by both rules" aria-describedby="two-say">
    <p id="two-say" class="unseen">King and ten of spades, with the queen, jack and nine of spades from the board, make a king-high straight flush for the Omaha half. All five held cards, with no board, make a pair of sevens for the draw half; against a nine-high straight that half is lost.</p>
    <p class="c-label" data-part="hand-label">Your hand, after the draw</p>
    <div class="flat" data-part="hand">{hand}</div>
    <p class="c-label" data-part="board-label">Board</p>
    <div class="flat" data-part="board">{board}</div>
    <p class="mono" data-part="stop-note" data-card="As">the ace cannot join:<br>two held cards only</p>
    <div class="out" data-part="result" data-half="omaha" tabindex="0"><p class="c-label">Omaha half</p><p class="made">King-high straight flush</p><p class="mono">K♠ 10♠ + Q♠ J♠ 9♠<br>two held, three from the board</p></div>
    <div class="out" data-part="result" data-half="draw" tabindex="0"><p class="c-label">Draw half</p><p class="made">Pair of sevens</p><p class="mono">A♠ K♠ 10♠ 7♥ 7♦<br>all five held, no board</p></div>
  </div>
</section>

<section class="sec" id="streets">
  <p class="eyebrow">The order of one hand</p>
  <h2>Three betting rounds, one draw.</h2>
  <p class="lede">The black dots are the betting rounds. The draw, which Omaha does not have, comes after the first of them.</p>
  <ol class="streets">{streets}</ol>
  <div class="reads">
    <div><p class="c-label">Betting</p><p>In turn, each player checks, bets, calls, raises or folds. A bet is at most the size of the pot. If one player folds, the other takes the whole pot.</p></div>
    <div><p class="c-label">Omaha half</p><p>Exactly two from the hand and exactly three from the board. The A♠ cannot join: only two held cards may play.</p></div>
    <div><p class="c-label">Draw half</p><p>The five held cards as they stand after the draw, no board. Against 9♦ 8♥ 7♠ 6♣ 5♦, a nine-high straight, this half is lost.</p></div>
    <div><p class="c-label">Which hand wins</p><p>Both halves use the usual poker order, best first: straight flush, four of a kind, full house, flush, straight, three of a kind, two pair, pair, high card. On a card, T is the ten.</p></div>
  </div>
</section>

<section class="sec" id="size">
  <p class="eyebrow">Why it is unsolved</p>
  <h2>Two rankings and a draw.</h2>
  <p class="lede">Every bet in the hand was made with both readings in mind. A holding right for one half and wrong for the other is the ordinary case.</p>
  <div class="why">
    <div>
      <p class="big"><b>{holdings:,}</b><span>five-card holdings a player can be dealt, against {holdem:,} in hold'em and {omaha:,} in Omaha</span></p>
      <p class="big"><b>{discards}</b><span>ways to discard from each holding at the draw, each opening onto fresh cards off the deck</span></p>
      <p class="big"><b>2</b><span>rankings on one pot: an Omaha hand and a draw hand, read from the same five cards</span></p>
    </div>
    <div>
      {sizes}
      <p class="body">The solver works up to the full game through smaller ones with known answers. Mini-drawmaha keeps the draw and the split pot on three cards and a fifteen-card deck, and it is solved.</p>
      <p class="links"><a class="arrow" href="/research">Read the research →</a><a class="arrow" href="/benchmarks">See the benchmarks →</a><a class="arrow" href="/play">Play the solver →</a></p>
    </div>
  </div>
</section>
"""
    css = FRAME_CSS + """
/* the first screen: words at left, the holding scored twice at right */
.hero { display: grid; grid-template-columns: minmax(0, 560px) minmax(0, 1fr); gap: 48px; align-items: center; min-height: max(760px, calc(min(100vh, 1080px) - var(--nav-h) - 96px)); }
.next { margin: 32px 0 0; }
.next .arrow { border-bottom-color: var(--rule-2); color: var(--ink-3); }
.two { width: min(680px, 100%); justify-self: end; }
.js .two:not([data-live]) { aspect-ratio: 680 / 760; }
.two p { margin: 0; }
.two .cardface { --w: 44px; }
.two .dim, .gone { opacity: 0.38; }
.two:not([data-live]) > * { margin-bottom: 16px; }
.two:not([data-live]) .flat { display: flex; gap: 6px; }
.two .mono[data-part] { text-align: right; }
.two:not([data-live]) .mono[data-part] { text-align: left; }
.out .c-label { color: var(--ink); }
.out .made { margin: 8px 0; font: 600 24px/1 var(--sans); letter-spacing: -0.03em; color: var(--ink); white-space: nowrap; }
/* six stations on one hairline: a dot where there is a betting round, a ring where there is none */
.streets { position: relative; display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); margin: 48px 0 0; padding: 0; list-style: none; }
.streets::before { content: ''; position: absolute; left: 0; right: 0; top: 3px; height: 1px; background: var(--rule-2); }
.streets li { position: relative; padding: 32px 24px 0 0; }
.streets li::before { content: ''; position: absolute; left: 0; top: 0; width: 7px; height: 7px; border-radius: 50%; background: var(--paper); box-shadow: inset 0 0 0 1px var(--ink-3); }
.streets li[data-bet]::before { background: var(--ink); box-shadow: none; }
.streets li[data-bet] .c-label { color: var(--ink); }
.streets h3 { margin: 12px 0 16px; font-size: 24px; line-height: 1.15; letter-spacing: -0.025em; }
.st-cards { display: flex; align-items: center; gap: 4px; height: 41px; margin-bottom: 16px; }
.st-cards .pc { --w: 30px; }
.st-cards .to { margin: 0 4px; font: 400 12px/1 var(--mono); color: var(--ink-3); }
.st-say { margin: 0; max-width: 26ch; font-size: 15px; line-height: 1.5; color: var(--ink-2); }
.reads { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 32px; margin-top: 48px; padding-top: 20px; border-top: 1px solid var(--rule); }
.reads p:not(.c-label) { margin: 10px 0 0; max-width: 52ch; font-size: 15px; line-height: 1.5; color: var(--ink-2); }
/* three numbers at left, the sizes and the ways on at right */
.why { display: grid; grid-template-columns: 560px minmax(0, 1fr); gap: 48px; align-items: start; margin-top: 48px; }
.big { margin: 0; }
.big + .big { margin-top: 32px; }
.big b { display: block; font: 600 44px/1 var(--sans); letter-spacing: -0.04em; color: var(--ink); }
.big span { display: block; margin-top: 8px; max-width: 40ch; font-size: 13px; line-height: 1.45; color: var(--ink-3); }
.why .body { margin-top: 48px; }
.links { display: flex; flex-wrap: wrap; gap: 12px 24px; margin: 24px 0 0; }
@media (min-width: 1600px) { .two { justify-self: center; } }
@media (max-width: 1400px) {
  .hero, .why { grid-template-columns: minmax(0, 43fr) minmax(0, 57fr); }
}
@media (max-width: 1024px) {
  .hero, .why { grid-template-columns: minmax(0, 1fr); }
  .hero { min-height: 0; }
  .two { justify-self: start; }
  .streets { grid-template-columns: repeat(3, minmax(0, 1fr)); row-gap: 32px; }
  .streets::before { display: none; }
  .reads { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 768px) {
  .streets, .reads { grid-template-columns: minmax(0, 1fr); }
  .streets li { padding: 0 0 0 24px; }
  .streets li::before { top: 4px; }
  .st-cards:empty { display: none; }
  .two .out + .out { margin-top: 20px; }
  .st-say { max-width: 46ch; }
}
"""
    return page(
        title="Rules of Drawmaha · Drawmaha Solver",
        description="How Drawmaha is played: five cards each, a shared board with one draw after the flop, and a pot paid half to the best Omaha hand and half to the best draw hand.",
        here="rules",
        css=css,
        body=body,
        sources="README.md (the target game)",
        script=f"{module}\n<script>\n(function () {{{DRAW_JS}}})();\n</script>",
    )


# ===================================================================== benchmarks

# The six sections in the rail's three groups: (heading, where it goes, [(id, name)]).
BENCH_RAIL = (
    ("Four games", "games", (("rps", "Rock-paper-scissors"), ("kuhn", "Kuhn poker"), ("leduc", "Leduc poker"), ("mini", "Mini-drawmaha"))),
    ("With a network", "deep", (("deep", "Deep CFR"),)),
    ("Next", "full", (("full", "Full Drawmaha"),)),
)
# The game each results row plays, by its section: the figure's plane and its rows light each other.
PLANE_OF = {"rps": "rps", "kuhn": "kuhn", "leduc": "leduc", "mini": "mini", "deep": "mini"}

BENCH_JS = """
  // the rail: the last section whose top has passed two fifths of the window is the one being read
  var links = Array.prototype.slice.call(document.querySelectorAll('.rail a'));
  function here() {
    var line = innerHeight * 0.4, at = links[0];
    links.forEach(function (a) {
      if (a.className === 'rail-item' && document.getElementById(a.hash.slice(1)).getBoundingClientRect().top < line) at = a;
    });
    if (scrollY > 0 && innerHeight + scrollY >= document.documentElement.scrollHeight - 2) at = links[links.length - 1];
    links.forEach(function (a) {
      if (a === at) a.setAttribute('aria-current', 'true'); else a.removeAttribute('aria-current');
      if (a.className === 'rail-area') a.parentNode.toggleAttribute('data-here', a.parentNode.contains(at));
    });
  }
  addEventListener('scroll', function () { requestAnimationFrame(here); }, { passive: true });
  addEventListener('resize', here);
  here();

  // a chart's checkpoints: the pointer or the arrow keys pick one, and the margin prints its column
  document.querySelectorAll('.figrow').forEach(function (row) {
    var out = row.querySelector('.readout'), plot = row.querySelector('.c-plot');
    if (!out || !plot) return;
    var ats = JSON.parse(out.dataset.at), cols = JSON.parse(out.dataset.cols), last = ats.length - 1, now = last;
    var names = Array.prototype.map.call(out.querySelectorAll('b[data-v]'), function (b) { return b.previousSibling.textContent; });
    var steps = row.parentNode.querySelectorAll('tr[data-step]');
    function show(i) {
      now = Math.max(0, Math.min(last, i));
      out.querySelector('[data-now]').textContent = ats[now];
      out.querySelectorAll('b[data-v]').forEach(function (b, k) { b.textContent = cols[now][k]; });
      plot.querySelectorAll('svg').forEach(function (svg) {
        var x = svg.dataset.x.split(' ')[now];
        var at = svg.querySelector('.c-at');
        at.setAttribute('d', at.getAttribute('d').replace(/^M[^ ]+/, 'M' + x));
      });
      steps.forEach(function (tr, k) { tr.toggleAttribute('data-lit', k === now); });
      plot.setAttribute('aria-valuenow', now + 1);
      plot.setAttribute('aria-valuetext', out.querySelector('.c-label').textContent + ': ' + names.map(function (n, k) { return n + ' ' + cols[now][k]; }).join(', '));
    }
    plot.tabIndex = 0;
    plot.setAttribute('role', 'slider');
    plot.setAttribute('aria-label', plot.querySelector('svg').getAttribute('aria-label') + '. Checkpoint');
    plot.setAttribute('aria-valuemin', 1);
    plot.setAttribute('aria-valuemax', ats.length);
    show(last);
    row.querySelector('.hint').hidden = false;
    function point(e) {
      var svg = Array.prototype.filter.call(plot.querySelectorAll('svg'), function (s) { return s.clientWidth; })[0];
      var box = svg.getBoundingClientRect(), x = (e.clientX - box.left) * svg.viewBox.baseVal.width / box.width, best = 0;
      var xs = svg.dataset.x.split(' ').map(Number);
      xs.forEach(function (v, i) { if (Math.abs(v - x) < Math.abs(xs[best] - x)) best = i; });
      plot.setAttribute('data-picked', '');
      if (best !== now) show(best);
    }
    plot.addEventListener('pointermove', point);
    plot.addEventListener('pointerdown', point);
    plot.addEventListener('keydown', function (e) {
      var to = { ArrowLeft: now - 1, ArrowDown: now - 1, ArrowRight: now + 1, ArrowUp: now + 1, Home: 0, End: last }[e.key];
      if (to === undefined) return;
      e.preventDefault();
      plot.setAttribute('data-picked', '');
      show(to);
    });
  });
"""


def results_table() -> str:
    """The README's results, one row a game, each linked to its section of the page."""
    rows = []
    for r in readme_results():
        plane = PLANE_OF.get(r["anchor"])
        attrs = f' data-game="{plane}"' if plane else ' class="dim"'
        rows.append(
            f'<tr{attrs}><td class="t"><a href="#{r["anchor"]}">{esc(r["game"])}</a></td><td data-h="Method">{esc(r["method"])}</td>'
            f'<td data-h="Graded against">{esc(r["against"])}</td><td class="grade"><b>{esc(r["grade"])}</b><small>{esc(r["note"])}</small></td></tr>'
        )
    return (
        '<table class="games" id="grades"><thead><tr><th>Game</th><th>Method</th><th>Graded against</th>'
        f'<th>Exploitability, lower is better ↓</th></tr></thead><tbody>{"".join(rows)}</tbody></table>'
    )


def bench_rail() -> str:
    """The contents: three groups, each heading over its games; the script marks the one being read."""
    groups = []
    for i, (heading, to, items) in enumerate(BENCH_RAIL):
        first = ' aria-current="true"' if i == 0 else ""
        links = "".join(f'<a class="rail-item" href="#{a}">{name}</a>' for a, name in items)
        groups.append(f'<div class="rail-group"{" data-here" if i == 0 else ""}><a class="rail-area" href="#{to}"{first}>{heading}</a>{links}</div>')
    return f'<nav class="rail" aria-label="On this page">{"".join(groups)}</nav>'


def benchmarks() -> str:
    """The Benchmarks page: the four games as planes, the results table, then a section a game."""
    rps = readme_rps()
    grade_of = {r["anchor"]: r["grade"] for r in readme_results()}
    kuhn_sets, leduc_sets = len(KUHN["bet"]), len(LEDUC["strategy"])
    kuhn_rows = readme_kuhn_table()
    l_avg, l_cur = LEDUC["exploitabilityAverage"], LEDUC["exploitabilityCurrent"]
    holdings, discards = math.comb(52, 5), 2**5
    hold, module = figure_scripts("benchmarks-figure.js")

    planes = "".join(
        f'<li data-game="{key}" data-infosets="{sets}"><span class="f-name">{name}</span>'
        f'<span class="f-text">{f"{sets:,} information sets" if sets > 1 else "one decision"}</span><span class="f-num">{grade_of[key]}</span></li>'
        for key, name, sets in (("rps", "Rock-paper-scissors", 1), ("kuhn", "Kuhn poker", kuhn_sets),
                                ("leduc", "Leduc poker", leduc_sets), ("mini", "Mini-drawmaha", MINI_INFOSETS))
    )

    rps_chart = bar_chart(
        [(t, v, f"{v:.3f}", "r-subject") for t, v in zip(("Rock", "Paper", "Scissors"), rps["average"])],
        top=0.5,
        guide=1 / 3,
        title="<b>self-play average strategy, share of throws</b> · the dashed line is the uniform Nash",
        label="Self-play average strategy of rock-paper-scissors, against a third of each throw",
    )

    # Kuhn: the README's five checkpoints, over the committed solve's every checkpoint.
    stops = [float(i.replace(",", "")) for i, *_ in kuhn_rows]
    kuhn_chart = line_chart(
        [
            {"name": "Current", "cls": "r-control", "last": f"{float(kuhn_rows[-1][2]):.3f}", "pts": [(x, float(r[2])) for x, r in zip(stops, kuhn_rows)],
             "trace": list(zip(KUHN["iterations"], KUHN["exploitabilityCurrent"]))},
            {"name": "Average", "cls": "r-subject", "last": kuhn_rows[-1][1], "pts": [(x, float(r[1])) for x, r in zip(stops, kuhn_rows)],
             "trace": list(zip(KUHN["iterations"], KUHN["exploitabilityAverage"]))},
        ],
        h=300,
        x=(10, 1e5),
        y=(0.0003, 1),
        xticks=[("10", 10), ("1k", 1e3)],
        yticks=[("1", 1), ("0.01", 0.01), ("0.001", 0.001)],
        xend=("100k", "iterations"),
        title=LOG_TITLE,
        label="Kuhn poker: exploitability of the average and current strategies by iteration",
        stops=stops,
    )
    kuhn_table = "".join(
        f'<tr data-step><td>{i}</td><td>{a}</td><td>{c}</td><td>{v}</td></tr>' for i, a, c, v in kuhn_rows
    )

    leduc_chart = bar_chart(
        [("Current strategy", l_cur, f"{l_cur:.3f}", "r-control"), ("Average strategy", l_avg, f"{l_avg:.4f}", "r-subject")],
        title="<b>exploitability, chips/hand</b> · lower is better ↓",
        label="Leduc poker: exploitability of the current and average strategies",
    )

    marks = [x for x, _ in LCFR]
    order = ("LCFR", "Vanilla", "CFR+", "DCFR")
    race_cols = [[g3(at(RACE[n], x)) for n in order] for x in marks]
    pi = dict(deep_marks(POT_ONE, "pi"))
    net = dict(DEEP)
    deep_cols = [[g4(at(LCFR, x)), *(g4(run[x]) if x in run else "—" for run in (net, pi))] for x in marks]
    lead, end = LEAD_HANDS, DEEP_HANDS

    def section(key: str, eyebrow: str, title: str, text: str, body: str) -> str:
        return f'<section class="sec" id="{key}"><p class="eyebrow">{eyebrow}</p><h2>{title}</h2><p class="body">{text}</p>{body}</section>'

    hint = '<p class="mono hint" hidden>Point at a checkpoint, or use the arrow keys, to read its column.</p>'

    def live(rung: int) -> str:
        return f'<p><a class="arrow" href="/rung{rung}">Run it live →</a></p>'

    sections = [
        section(
            "rps", "Benchmark 1 · Rock-paper-scissors", f"Rock-paper-scissors: exploitable by {rps['grade']}",
            "Two regret matchers play each other. Each keeps a ledger of how much better every throw would have done, and mixes in proportion to the positive part. The current strategy wanders; the average converges.",
            figrow(
                rps_chart,
                facts("Chips a round", [("Exploitable for", rps["grade"]), ("Against 50% rock", f"+{rps['earned']}"), ("Its best response", f"+{rps['best']}")]),
                f"<p><b>After {rps['iterations']} rounds the average throws each a third of the time.</b> Against a 50%-rock opponent the same ledger settles on pure paper. These are the graded run's numbers; the live page deals its own rounds and prints its own.</p>",
                live(0),
            ),
        ),
        section(
            "kuhn", "Benchmark 2 · Kuhn poker", f"Kuhn poker: exploitable by {kuhn_rows[-1][1]}",
            "Three cards, one bet, twelve information sets. The equilibrium is a one-parameter family known in closed form, and the game is small enough that all 64 pure strategies are enumerated for the grade. The game value is −1/18 for the first player.",
            figrow(
                kuhn_chart,
                readout(["Average", "Current", "Game value"], [r[0] for r in kuhn_rows], [list(r[1:]) for r in kuhn_rows], "iterations", (("Exact value", "−1/18"),)),
                "<p><b>The average strategy falls; the current one never settles.</b> The current iterate cycles around 0.2 and is worse at 1,000 iterations than at 10. Only the average converges, which is why every strategy on this site is an average.</p>",
                hint,
                live(1),
            )
            + f'<div class="under"><table class="checks" id="kuhn-table"><thead><tr><th>Iterations</th><th>Average</th><th>Current</th><th>Game value</th></tr></thead><tbody>{kuhn_table}</tbody></table>'
            '<p class="small">Vanilla CFR, exploitability in chips per hand; the faint lines are the same solve at every checkpoint kept. At 100 iterations the game value is within 0.0009 of −1/18 and looks solved, while the strategy is still 15 times more exploitable than at 10,000.</p></div>',
        ),
        section(
            "leduc", "Benchmark 3 · Leduc poker", f"Leduc poker: exploitable by {l_avg:.3f}",
            f"Six cards, two rounds, one community card, {leduc_sets} information sets. There is no closed form, so the reference is OpenSpiel's solve of the same game, frozen in the repository as a fixture.",
            figrow(
                leduc_chart,
                facts(f"After <b>{LEDUC['iterations']:,}</b> iterations", [
                    ("Exploitability", f"{l_avg:.4f}"), ("Game value, seat 0", f"{LEDUC['gameValue']:.4f}".replace("-", "−")),
                    ("OpenSpiel's value", f"{LEDUC['gameValueExact']:.4f}".replace("-", "−")), ("Information sets", f"{leduc_sets}"), ("OpenSpiel's count", "288")]),
                f"<p><b>The average is {l_cur / l_avg:.0f} times less exploitable than the current strategy.</b> Both come from the same run of vanilla CFR; only the average is the answer.</p>",
                "<p>The best response sums over the hidden hands a spot could be, then takes its maximum: a maximum inside the sum would be an opponent who sees face-down cards.</p>",
                live(2),
            ),
        ),
        section(
            "mini", "Benchmark 4 · Mini-drawmaha", f"Mini-drawmaha: exploitable by {g3(LCFR[-1][1])}",
            f"{MINI_INFOSETS:,} information sets, sampled by lockstep MCCFR, four regret rules raced on one seed. The grader is an exact best-response walk; no outside engine plays this game.",
            figrow(
                race_chart(),
                readout(list(order), [short_hands(x) for x in marks], race_cols, "hands per seat", (("Uniform random", f"{UNIFORM:.2f}"),)),
                f"<p><b>Linear CFR is four times less exploitable than CFR+ and DCFR at {hands(LCFR[-1][0])} hands per seat.</b></p>",
                hint,
                '<p class="mono">The linear average of each rule, seed 0, one run per rule.</p>',
                '<p><a class="arrow on" href="/mini-drawmaha">Mini-drawmaha, solved</a></p>',
            ),
        ),
        section(
            "deep", "Benchmark 5 · Deep CFR", f"Deep CFR: exploitable by {g3(DEEP[-1][1])}",
            "The same sampler and the same grader, with the regret table replaced by a 4 × 256 network per seat and its regret targets divided by the pot, run to the table's own endpoint. Graded at equal hands per seat against the table.",
            figrow(
                equal_hands_chart(),
                readout(["Table, LCFR", "Net, exact average", "Net, policy net Π"], [short_hands(x) for x in marks], deep_cols, "hands per seat"),
                f"<p><b>The net leads to {hands(lead)} hands per seat, then the table passes it.</b> There the table grades {g3(at(LCFR, lead))} against the net's {g3(at(DEEP, lead))}; at {hands(end)} it grades {g3(at(LCFR, end))}, under the net for the first time, while the net's last ten million hands moved it from {g4(at(DEEP, lead))} to {g4(DEEP[-1][1])}. The run's policy network grades {g3(pi[end])} at the end.</p>",
                hint,
                '<p><a class="arrow" href="/mini-drawmaha#ch-05">The chapter on it →</a></p>',
            ),
        ),
        section(
            "full", "Next · Full Drawmaha", "Full Drawmaha: not started",
            f"{holdings:,} holdings, {discards} discards from each, two rankings on one pot. The plan is Deep CFR at scale, graded by head-to-head checkpoint matches and a trained exploiter, since no exact walk crosses the full tree. The range explorer runs the full game already, with an illustrative strategy that it labels as such.",
            '<p class="go"><a class="arrow" href="/explorer">Open the range explorer →</a></p>',
        ),
    ]
    body = f"""
{bench_rail()}
<div class="head">
  <div>
    <h1>Benchmarks</h1>
    <p class="lede">Four games with known answers. Each solver is graded by exploitability: the chips per hand a perfect opponent would win from it. Lower is better, and at zero, a Nash equilibrium, there is nothing to win.</p>
    <p class="scale">For scale, a player who acts at random in mini-drawmaha loses {UNIFORM:.2f} chips a hand to that opponent. The best solver of that game loses {g3(LCFR[-1][1])}. The ante is one chip.</p>
  </div>
  <div class="head-fig">
    {hold}
    <div class="fig planes" data-figure="four-planes" role="group" aria-label="Four games as four planes of growing size, each with its measured exploitability" data-rows="#grades">
      <ol data-part="games">{planes}</ol>
    </div>
    <p class="mono">The large number is exploitability in chips per hand, lower is better ↓<br>Information set: one decision as its player sees it. One grid square per power of ten.</p>
  </div>
</div>
<section id="games">{results_table()}</section>
{"".join(sections)}
"""
    css = FRAME_CSS + """
/* the rail is the research page's: names only, in groups, fixed beside the text */
.rail { display: none; }
@media (min-width: 1100px) {
  main.wrap, footer .wrap { padding-left: calc(var(--edge) + 212px + 32px); }
  .rail { display: grid; align-content: start; gap: 18px; position: fixed; z-index: 3; left: var(--edge); top: var(--nav-h); bottom: 0; width: 212px; max-height: none; padding: 48px 0 24px; }
}
.rail .rail-area { margin-bottom: 7px; padding: 0 0 8px 16px; border-bottom: 1px solid var(--rule-2); box-shadow: 0 4px 0 0 var(--paper), 0 5px 0 0 var(--rule); font: var(--t-label); letter-spacing: var(--track-label); text-transform: uppercase; }
.rail [data-here] > .rail-area { color: var(--ink); border-bottom-color: var(--ink); }
.rail .rail-area[aria-current='true']::before { top: 3px; }
/* the head: words in 400, the figure in the rest */
.head { display: grid; grid-template-columns: minmax(0, 400px) minmax(0, 1fr); gap: 48px; align-items: start; }
.head-fig { display: grid; justify-items: end; gap: 12px; }
.head-fig > .mono { text-align: right; }
.scale { max-width: 46ch; margin: 16px 0 0; font-size: 15px; line-height: 1.55; color: var(--ink-3); }
.planes { width: min(652px, 100%); }
.js .planes:not([data-live]) { aspect-ratio: 652 / 470; }
.planes ol { margin: 0; padding: 0; list-style: none; }
.planes:not([data-live]) li { margin-bottom: 20px; }
.planes li span { display: block; white-space: nowrap; text-align: right; }
.f-name { font: 600 13px/1.3 var(--sans); letter-spacing: -0.005em; color: var(--ink); }
.f-text { font: 400 12px/1.4 var(--mono); color: var(--ink-3); }
.f-num { margin-top: 6px; font: 600 24px/1 var(--sans); letter-spacing: -0.03em; color: var(--ink); }
/* the results */
#games { margin-top: 48px; }
.games, .checks { width: 100%; border-collapse: collapse; text-align: left; }
.games th, .checks th { padding: 0 16px 10px 0; border-bottom: 1px solid var(--ink); font: var(--t-label); letter-spacing: var(--track-label); text-transform: uppercase; color: var(--ink-3); }
.games td { padding: 14px 16px 14px 0; border-bottom: 1px solid var(--rule); vertical-align: baseline; font-size: 13px; line-height: 1.45; color: var(--ink-2); transition: background 0.15s; }
.games th:nth-child(2) { width: 21%; }
.games th:nth-child(3) { width: 23%; }
.games th:nth-child(4) { width: 30%; padding-right: 0; }
.games .t { font-weight: 600; font-size: 17px; line-height: 1.25; letter-spacing: -0.015em; color: var(--ink); }
.games .t a { text-decoration: none; transition: color 0.15s; }
.games .t a:hover { color: var(--accent); }
.grade b { display: block; font: 600 24px/1 var(--sans); letter-spacing: -0.03em; color: var(--ink); }
.grade small { display: block; margin-top: 6px; font-size: 13px; color: var(--ink-3); }
.games .dim td, .games .dim b { color: var(--ink-3); }
.games tr[data-lit] td, .checks tr[data-lit] td { background: var(--paper-2); }
/* a chart at 760 and its margin */
.figrow { display: grid; grid-template-columns: minmax(0, 760px) minmax(230px, 1fr); gap: 48px; margin-top: 48px; align-items: start; }
.figrow aside { display: grid; gap: 16px; padding-top: 2px; }
.figrow aside p { margin: 0; max-width: 40ch; }
.figrow aside p:not([class]) { font-size: 13px; line-height: 1.5; color: var(--ink-2); }
.figrow aside p b { font-weight: 500; color: var(--ink); }
.readout, .facts { display: grid; grid-template-columns: auto auto; justify-content: start; gap: 6px 24px; font: 400 13px/1.4 var(--mono); color: var(--ink-3); }
.readout .c-label, .facts .c-label { grid-column: 1 / -1; margin-bottom: 6px !important; }
.readout > b, .facts > b { font-weight: 500; color: var(--ink); text-align: right; }
.c-plot { touch-action: pan-y; }
.c-plot[tabindex] { cursor: crosshair; }
.c-plot[tabindex]:focus-visible { outline-offset: 8px; }
.c-plot[data-picked] .c-at { visibility: visible; }
.under { max-width: 760px; margin-top: 32px; }
.checks th, .checks td { text-align: right; }
.checks th:first-child, .checks td:first-child { text-align: left; padding-left: 8px; }
.checks th:last-child, .checks td:last-child { padding-right: 8px; }
.checks td { padding: 7px 16px 7px 0; border-bottom: 1px solid var(--rule); font: 400 13px/1.4 var(--mono); color: var(--ink); }
.small { margin: 12px 0 0; max-width: 640px; font-size: 13px; line-height: 1.5; color: var(--ink-3); }
.go { margin: 24px 0 0; }
@media (max-width: 1360px) {
  .head { grid-template-columns: minmax(0, 340px) minmax(0, 1fr); gap: 32px; }
  .figrow { gap: 32px; }
}
@media (max-width: 1024px) {
  .head, .figrow { grid-template-columns: minmax(0, 1fr); }
  .head-fig { justify-items: start; }
  .head-fig > .mono { text-align: left; }
  .figrow aside p { max-width: 60ch; }
}
/* a phone: each game is a block, its grade under its name */
@media (max-width: 768px) {
  .games thead { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
  .games, .games tbody { display: block; }
  .games tr { display: flex; flex-direction: column; gap: 8px; padding: 16px 0; border-bottom: 1px solid var(--rule); }
  .games td { padding: 0; border: 0; }
  .games .grade { order: 1; }
  .games td[data-h] { order: 2; }
  .games td[data-h]::before { content: attr(data-h) ' '; font: 400 12px/1.4 var(--mono); color: var(--ink-3); }
  .checks th { letter-spacing: 0; padding-right: 8px; vertical-align: bottom; }
  .checks td { font-size: 12px; padding-right: 8px; }
}
"""
    return page(
        title="Benchmarks · Drawmaha Solver",
        description="Rock-paper-scissors, Kuhn poker, Leduc poker and mini-drawmaha, each solved and graded by exploitability against a known answer.",
        here="benchmarks",
        css=css,
        body=body,
        sources="README.md, figures/rung3/, figures/rung4/ and web/rung{1,2,3}-viz/src/data/",
        script=f"{module}\n<script>\n(function () {{{DRAW_JS}{BENCH_JS}}})();\n</script>",
    )


# ===================================================================== releases

def releases_page() -> str:
    """The Releases page: one row a frozen strategy, its files and its command behind the row's own disclosure."""
    found = releases()
    worst, best = max(r["grade"] for r in found), min(found, key=lambda r: r["grade"])
    rows = []
    for r in found:
        shipped = "".join(f'<a href="{href}">{esc(label)} →</a>' for href, label in r["shipped"]) or "<span>no page; published only</span>"
        rows.append(
            f'<article class="rel" id="{esc(r["name"])}"><div><h2>{esc(r["name"])}</h2><p>{esc(r["what"])}</p></div>'
            f'<p class="when">{esc(r["published"])}</p>'
            f'<div class="score"><b>{g3(r["grade"])}</b><small>chips/hand at {short_hands(r["hands"])} hands per seat</small>'
            f'<span class="track"><i style="width:{r["grade"] / worst * 100:.1f}%"></i></span></div>'
            f'<div class="ships">{shipped}</div>'
            f'<details class="more-file"><summary class="file"><span class="unseen">{esc(r["name"])}: </span></summary><dl>'
            f'<dt>Tag</dt><dd><a href="{REPO}/releases/tag/{esc(r["tag"])}">{esc(r["tag"])}</a></dd>'
            f'<dt>File</dt><dd>{esc(r["asset"])}</dd>'
            f'<dt>Grade read from</dt><dd>{esc(r["source"])}</dd>'
            f'<dt>Exported by</dt><dd>{esc(r["command"] or "not exported to a page")}</dd></dl></details></article>'
        )
    body = f"""
<div class="head">
  <span class="drift-layer" aria-hidden="true"></span>
  <h1>Releases</h1>
  <p class="lede">Every strategy the solver has released, frozen so that anyone can check it. The grade is exploitability: the chips per hand a perfect opponent would win from it, so a shorter bar is better. The best so far is <a href="#{best["name"]}">{best["name"]}</a>, at {g3(best["grade"])}.</p>
</div>
<div class="rel-heads" aria-hidden="true"><span>Release</span><span>Published</span><span>Exploitability, lower is better ↓</span><span>Shipped to</span></div>
{"".join(rows)}
<div class="after">
  <p>Each release is a GitHub release asset, fetched by its SHA-256. The catalogue is <code>RELEASES</code> in <code>src/drawmaha_solver/minidrawmaha/answer/releases.py</code>; each grade is read from the file and key it names (<code>figures/rung3/answer_sheet.json</code>, <code>figures/rung4/</code>). An export copies the grade into its manifest, and the tests hold the copy to the file.</p>
  <p class="prose">Π is the original Deep CFR's policy net: a second net fit to the strategies a run sampled, standing in for their average. The exact average sums those strategies with no second fit, and it is less exploitable than the Π of the same run; <a href="/mini-drawmaha#ch-07">the write-up</a> traces the gap to Π's fit.</p>
</div>
"""
    css = FRAME_CSS + """
.head { display: grid; grid-template-columns: 400px minmax(0, 1fr); gap: 48px; align-items: end; margin-bottom: 48px; }
.head .lede { max-width: 62ch; margin: 0; }
/* right of the lede, where the head is empty on a wide window: one faint plane of the home figure (/drift.js draws it) */
.head { position: relative; }
.head .drift-layer { position: absolute; right: 0; bottom: -6px; width: 200px; height: 104px; }
@media (max-width: 1399px) { .head .drift-layer { display: none; } }
/* one release, one row; the last column holds the disclosure's handle, set on the row itself */
.rel, .rel-heads { display: grid; grid-template-columns: 470fr 150fr 330fr 250fr 144fr; align-items: baseline; }
.rel-heads { padding-bottom: 10px; border-bottom: 1px solid var(--ink); font: var(--t-label); letter-spacing: var(--track-label); text-transform: uppercase; color: var(--ink-3); }
.rel { position: relative; padding: 22px 0; border-bottom: 1px solid var(--rule); font-size: 13px; line-height: 1.45; scroll-margin-top: 80px; }
.rel h2 { margin: 0 0 6px; font: 500 17px/1.25 var(--mono); letter-spacing: 0; }
.rel p { margin: 0; max-width: 44ch; color: var(--ink-3); }
.rel .when { font: 400 13px/1.4 var(--mono); }
.score { display: grid; grid-template-columns: 86px minmax(0, 1fr); align-items: baseline; row-gap: 8px; padding-right: 32px; }
.score b { font: 600 24px/1 var(--sans); letter-spacing: -0.03em; color: var(--ink); }
.score small { font-size: 13px; color: var(--ink-3); }
.track { grid-column: 1 / -1; height: 3px; background: var(--paper-2); }
.track i { display: block; height: 100%; background: var(--ink); }
.head .lede a { color: var(--accent); text-underline-offset: 3px; }
.ships { margin: -4px 0; }
.ships :is(a, span) { display: block; padding: 4px 0; }
.ships a { width: max-content; color: var(--accent); text-decoration: none; }
.ships a:hover { text-decoration: underline; text-underline-offset: 3px; }
.ships span { color: var(--ink-3); }
.more-file { grid-column: 1 / -1; }
.file { position: absolute; right: 0; top: 22px; padding: 8px 0; list-style: none; cursor: pointer; font: var(--t-label); letter-spacing: var(--track-label); text-transform: uppercase; color: var(--ink-3); transition: color 0.15s, transform var(--t-press) var(--ease-out); }
.file::-webkit-details-marker { display: none; }
.file::after { content: 'File +'; }
[open] > .file::after { content: 'Close −'; }
.file:hover { color: var(--ink); }
.file:active { transform: translateY(1px); }
.file:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.more-file dl { display: grid; grid-template-columns: 150px minmax(0, 1fr); gap: 8px 0; margin: 16px 0 0; padding: 16px 24px; border-radius: var(--r-2); background: var(--paper-2); font: 400 13px/1.4 var(--mono); }
.more-file[open] dl { animation: open-file 220ms var(--ease-out); }
@keyframes open-file { from { opacity: 0; transform: translateY(-4px); } }
.more-file dt { color: var(--ink-3); }
.more-file dd { margin: 0; color: var(--ink); overflow-wrap: anywhere; }
.more-file dd a { color: var(--accent); text-underline-offset: 3px; }
.after { display: grid; grid-template-columns: repeat(2, minmax(0, 520px)); gap: 48px; margin-top: 48px; font-size: 13px; line-height: 1.5; color: var(--ink-2); }
.after p { margin: 0; }
@media (prefers-reduced-motion: reduce) {
  .file:active { transform: none; }
  .more-file[open] dl { animation: none; }
}
@media (max-width: 1400px) {
  .rel, .rel-heads { grid-template-columns: minmax(0, 1fr) 124px 328px 180px 90px; }
}
@media (max-width: 1024px) {
  .head, .after { grid-template-columns: minmax(0, 1fr); gap: 20px; }
  .rel-heads { display: none; }
  .rel { grid-template-columns: minmax(0, 1fr); row-gap: 12px; }
  .rel h2 { padding-right: 88px; }
  .score { padding-right: 0; }
  .more-file dl { grid-template-columns: minmax(0, 1fr); gap: 2px; padding: 14px 16px; }
  .more-file dd + dt { margin-top: 10px; }
}
"""
    return page(
        title="Releases · Drawmaha Solver",
        description="The frozen strategies drawmaha.app ships, each with its release tag, its grade and the command that exports it.",
        here="releases",
        css=css,
        body=body,
        sources="src/drawmaha_solver/minidrawmaha/answer/releases.py and the grade files it names",
    )


# ===================================================================== main

def wiki_page() -> str:
    body, css, script, sources = wiki.render()
    return page(
        title="Wiki · Drawmaha Solver",
        description="Everything about the Drawmaha solver for a new reader: the game, the theory, the code, the site and where the research stands.",
        here="wiki",
        css=css,
        body=body,
        sources=sources,
        script=script,
    )


def render() -> dict[str, str]:
    return {
        "wiki.html": wiki_page(),
        "rules.html": rules(),
        "benchmarks.html": benchmarks(),
        "releases.html": releases_page(),
    }


def main() -> None:
    for name, text in render().items():
        (OUT / name).write_text(text)
        print(f"wrote web/cover/{name}")


if __name__ == "__main__":
    main()
