"""The research map's records: what an area module hands the generator, and what it refuses.

`scripts/site/make_research_map.py` writes `web/research-studies/content-map.js`
from one module per research area beside this file. Each module returns an
`Area` and its `Experiment`s built from these records, with every number in
them read from a committed result file through `load` or `load_jsonl`: a
sentence is an f-string over loaded values, a chart's points are a
comprehension over a loaded list. Nothing a reader sees is typed from memory.

The records are frozen dataclasses so a module cannot half-build one, and
`check` is the one place the map's rules are enforced before a page can draw
it: a figure names the files it was read from and they exist, an axis with a
better direction says which, a line chart stays within the four series the
site's tokens can tell apart, and every experiment carries a figure and the
paper its method comes from.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]

STATUSES = ("WIN", "NULL", "NEGATIVE", "SETTLED")
DIRECTION = {"lower": "lower is better", "higher": "higher is better"}
MAX_LINES = 4
MAX_FIGURES = 3
MAX_STATS = 3


def load(rel: str) -> Any:
    """A committed JSON result file, parsed.

    In: `rel`, a path from the repo root (`figures/rung4/sweep.json`). Out:
    the parsed value. Every number on the map enters through here or
    `load_jsonl`, so the path a figure lists under `sources` is the path its
    points were read from.
    """
    return json.loads((ROOT / rel).read_text())


def load_jsonl(rel: str) -> list[dict]:
    """A committed JSON-lines result file as a list of records, one per non-empty line."""
    return [json.loads(line) for line in (ROOT / rel).read_text().splitlines() if line.strip()]


@dataclass(frozen=True)
class Citation:
    """One paper a method comes from, as the pane prints it under an experiment.

    `authors`, `year`, `title` and `venue` are the reference; `arxiv` is the
    identifier (`1811.00164`), from which the pane builds the link, and `url`
    is where the paper is read when it has no arXiv listing. `cited_in` is
    the source file whose docstring makes the same citation, kept so the
    test can find the paper named there; it is not shown.
    """

    authors: str
    year: int
    title: str
    venue: str
    arxiv: str = ""
    url: str = ""
    cited_in: str = ""


@dataclass(frozen=True)
class Stat:
    """One headline number as a tile: `value` as printed ("0.068", "−36%") and what it is."""

    value: str
    label: str


@dataclass(frozen=True)
class Axis:
    """One axis of a figure.

    `label` is what is printed along it, units included. `scale` is 'log' or
    'linear' for a numeric axis and 'band' for the categories of a bar chart.
    `better` is 'lower' or 'higher' where the quantity has a better
    direction, and `check` then requires the label to say so in those words;
    None is for a count, a share or a time.
    """

    label: str
    scale: str = "linear"
    better: str | None = None


@dataclass(frozen=True)
class Series:
    """One line of a line chart, or one group of bars.

    `name` is its direct label. `points` are `(x, y)` pairs: numbers on a
    line chart, `(category, value)` on a bar chart. `tone` 1–4 picks the
    site's series ink (1 ink, 2 accent, 3 muted, 4 dashed ink), so the same
    method keeps one tone across an experiment's figures. `band` is optional
    `(x, low, high)` triples drawn as a shaded range behind the line, for the
    spread of several seeds around their mean.
    """

    name: str
    points: tuple[tuple[Any, float], ...]
    tone: int = 1
    band: tuple[tuple[float, float, float], ...] = ()


@dataclass(frozen=True)
class Figure:
    """One chart in an experiment's pane, drawn by `charts.js` from these fields alone.

    `title` states the finding the chart shows, not its axes. `kind` is
    'line' or 'bars'. `sources` are the committed files the points were read
    from, printed under the chart. `note` is one optional line of reading
    help (what a band is, why an axis is logarithmic).
    """

    title: str
    kind: str
    x: Axis
    y: Axis
    series: tuple[Series, ...]
    sources: tuple[str, ...]
    note: str = ""


@dataclass(frozen=True)
class Experiment:
    """One experiment: a dot on the map, a row in the side list and a section of the pane.

    `title` is the short technical name the map's row shows; `method` the
    full name with its CFR variant, printed as the section's heading. `what`
    is what was run, `result` what was measured, and `why` an optional
    paragraph or two of argument (the mechanism, what is and is not
    established). `status` is one of `STATUSES`, the colour of the dot;
    `headline` is the one line that states the result over it, since a
    status word alone cannot say "lower at equal hands, level at equal
    training time". `follows` lists the ids of the experiments
    this one grew out of, or 'root'. `seeds` is how many independent seeds
    the result rests on and `date` the ISO day it finished.
    """

    id: str
    title: str
    method: str
    what: str
    result: str
    status: str
    date: str
    figures: tuple[Figure, ...]
    cites: tuple[Citation, ...]
    headline: str
    stats: tuple[Stat, ...] = ()
    why: tuple[str, ...] = ()
    follows: tuple[str, ...] = ("root",)
    seeds: int = 1


@dataclass(frozen=True)
class Area:
    """One research area: a disc on the map and a block in the side lists.

    `name` is at most a few words; `question` the one line under it; `blurb`
    the paragraph that opens the area's pane. `experiments` are in the order
    they are argued, which need not be the order they ran.
    """

    id: str
    name: str
    question: str
    blurb: str
    experiments: tuple[Experiment, ...] = field(default_factory=tuple)


def _fail(where: str, why: str) -> None:
    raise ValueError(f"research map: {where}: {why}")


def _check_figure(where: str, fig: Figure) -> None:
    """Refuse a figure a page could not draw honestly; `where` names it in the error."""
    if fig.kind not in ("line", "bars"):
        _fail(where, f"kind {fig.kind!r} is not 'line' or 'bars'")
    if not fig.sources:
        _fail(where, "names no source file")
    for rel in fig.sources:
        if not (ROOT / rel).is_file():
            _fail(where, f"source {rel} is not a file in the repository")
    for axis in (fig.x, fig.y):
        if axis.better is not None and DIRECTION.get(axis.better, "\0") not in axis.label:
            _fail(where, f"axis {axis.label!r} has a better direction and does not say {DIRECTION.get(axis.better)!r}")
        if axis.scale not in ("log", "linear", "band"):
            _fail(where, f"axis scale {axis.scale!r}")
    if (fig.kind == "bars") != (fig.x.scale == "band"):
        _fail(where, "a bar chart has a 'band' x axis and a line chart a numeric one")
    if not fig.series or any(not s.points for s in fig.series):
        _fail(where, "has a series with no points")
    if fig.kind == "line" and len(fig.series) > MAX_LINES:
        _fail(where, f"draws {len(fig.series)} lines; the site's tokens tell {MAX_LINES} apart")
    for s in fig.series:
        if s.tone not in (1, 2, 3, 4):
            _fail(where, f"series {s.name!r} has tone {s.tone}")
        for point in s.points:
            if fig.y.scale == "log" and point[1] <= 0:
                _fail(where, f"series {s.name!r} has {point[1]} on a log axis")
            if fig.kind == "line" and fig.x.scale == "log" and point[0] <= 0:
                _fail(where, f"series {s.name!r} has x = {point[0]} on a log axis")


def check(areas: tuple[Area, ...]) -> None:
    """Refuse a map that is not closed or not sourced.

    In: every area with its experiments. Out: nothing; raises `ValueError`
    naming the record and the rule. Ids are unique lowercase slugs across
    areas and experiments, every `follows` names an experiment that exists,
    and each experiment has a known status, a date, a headline, one to three
    figures that pass `_check_figure`, at most three stats and at least one citation
    whose `cited_in` file, where given, exists.
    """
    ids = [a.id for a in areas] + [e.id for a in areas for e in a.experiments]
    for slug in ids:
        if not re.fullmatch(r"[a-z][a-z0-9-]*", slug):
            _fail(slug, "an id is a lowercase slug")
        if ids.count(slug) > 1 or slug == "root":
            _fail(slug, "the id is used twice or is 'root'")
    known = {e.id for a in areas for e in a.experiments} | {"root"}
    for area in areas:
        if not area.experiments:
            _fail(area.id, "an area with no experiment is not drawn")
        for e in area.experiments:
            if e.status not in STATUSES:
                _fail(e.id, f"status {e.status!r} is not one of {STATUSES}")
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", e.date):
                _fail(e.id, f"date {e.date!r} is not an ISO day")
            if not 1 <= len(e.figures) <= MAX_FIGURES:
                _fail(e.id, f"has {len(e.figures)} figures; one to {MAX_FIGURES}")
            if len(e.stats) > MAX_STATS:
                _fail(e.id, f"has {len(e.stats)} stats; at most {MAX_STATS}")
            if not e.cites:
                _fail(e.id, "cites no paper")
            if not e.headline.strip():
                _fail(e.id, "has no headline: one line that states the result")
            for parent in e.follows:
                if parent not in known or parent == e.id:
                    _fail(e.id, f"follows {parent!r}, which is not another experiment")
            for c in e.cites:
                if c.cited_in and not (ROOT / c.cited_in).is_file():
                    _fail(e.id, f"citation's cited_in {c.cited_in} is not a file in the repository")
            for i, fig in enumerate(e.figures):
                _check_figure(f"{e.id} figure {i + 1}", fig)


def as_content_map(root: dict, areas: tuple[Area, ...]) -> dict:
    """The checked map in the shape the two studies read.

    In: `root`, the centre's record `{value, unit, note}`, and the areas.
    Out: `{root, angles, tests}` as plain JSON-ready values: an angle is an
    area without its experiments, a test an experiment with its area's id
    under `angle` and its parents under `from` (the names `layout.js` and
    `orbit.js` were written against).
    """
    check(areas)
    angles = [{"id": a.id, "name": a.name, "question": a.question, "blurb": a.blurb} for a in areas]
    tests = []
    for a in areas:
        for e in a.experiments:
            record = asdict(e)
            record["angle"] = a.id
            record["from"] = list(record.pop("follows"))
            tests.append(record)
    return {"root": root, "angles": angles, "tests": tests}
