"""The research map's data is generated from committed results, sourced, and says what the files say.

`web/research-studies/content-map.js` is written by
`scripts/site/make_research_map.py` from one module per research area under
`scripts/site/research_map/`. `tests/test_research_studies.py` holds how the
map is drawn; this file holds what it claims:

- **The file is regenerated, never hand-edited.** It is rendered again here
  and compared byte for byte.
- **The generator refuses an unsourced map.** `schema.check` is run against a
  small valid area broken one rule at a time: a figure with no source file,
  an axis with a better direction that does not say which, a fifth line, an
  experiment with no paper.
- **A citation is one the code makes.** Where a citation names the source
  file that cites the same paper, the arXiv identifier is found in that file.
- **Numbers are recomputed, not transcribed.** The figures a reader is most
  likely to quote are derived a second time from the grade files, by another
  path than the area module's, and looked for in the generated sentences.
- **What Alec cut stays cut.** No area or sentence about research practice.
"""

from __future__ import annotations

import dataclasses
import importlib
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "scripts" / "site"
CONTENT_MAP = ROOT / "web" / "research-studies" / "content-map.js"

sys.path.insert(0, str(SITE))
schema = importlib.import_module("research_map.schema")
generator = importlib.import_module("make_research_map")


def _content_map() -> dict:
    """The committed map as a dict: the strict JSON between the file's two marker comments."""
    match = re.search(r"/\* content-map:begin \*/(.*?)/\* content-map:end \*/", CONTENT_MAP.read_text(), re.DOTALL)
    assert match, "content-map.js lost its begin/end markers"
    return json.loads(match.group(1))


def _grade(rel: str, key: str) -> float:
    """One exact exploitability from a grade file: `figures/...json` and a key such as `deep/02000/exact`."""
    return json.loads((ROOT / rel).read_text())[key]["exploitability"]


def _reader_text(test: dict) -> str:
    """Every sentence a reader is shown for one experiment, joined: what the pinned numbers are looked for in."""
    figures = " ".join(f"{f['title']} {f['note']}" for f in test["figures"])
    stats = " ".join(f"{s['value']} {s['label']}" for s in test["stats"])
    return " ".join([test["title"], test["method"], test["what"], test["result"], *test["why"], figures, stats])


# ------------------------------------------------------- the file is generated


def test_the_content_map_is_what_the_generator_writes() -> None:
    assert f"WRITTEN BY {generator.ME}" in CONTENT_MAP.read_text().split("(function")[0]
    assert generator.render() == CONTENT_MAP.read_text(), (
        "content-map.js is not what make_research_map.py writes; edit the area module and run "
        "`uv run python scripts/site/make_research_map.py`"
    )


def test_the_centre_is_the_last_exact_grade_of_the_longest_run() -> None:
    grades = json.loads((ROOT / generator.FINAL_RUN).read_text())
    hands = max(record["hands_per_seat"] for record in grades.values())
    last = next(r for key, r in grades.items() if key.endswith("/exact") and r["hands_per_seat"] == hands)
    root = _content_map()["root"]
    assert root["value"] == f"{last['exploitability']:.3f}"
    assert f"{hands // 1_000_000}M hands" in root["note"]


# ------------------------------------------------ the generator's own refusals


def _valid_area() -> object:
    """A one-experiment area that passes `check`, read from a file that exists, for breaking one rule at a time."""
    figure = schema.Figure(
        title="Deep CFR stops improving at 10M hands",
        kind="line",
        x=schema.Axis("hands per seat", "log"),
        y=schema.Axis("exploitability, chips per hand (lower is better ↓)", "log", "lower"),
        series=(schema.Series("Deep CFR", ((1e6, 0.11), (1e7, 0.07)), tone=2),),
        sources=(generator.FINAL_RUN,),
    )
    paper = schema.Citation("Brown, Lerer, Gross & Sandholm", 2019, "Deep Counterfactual Regret Minimization", "ICML")
    experiment = schema.Experiment(
        id="one", title="One", method="One", what="w", result="r", status="SETTLED", date="2026-10-01",
        figures=(figure,), cites=(paper,), headline="Deep CFR stops improving at 10M hands",
    )
    return schema.Area("area", "Area", "q", "b", (experiment,))


def _with(area: object, **experiment_fields: object) -> object:
    """`area` with its one experiment's fields replaced."""
    return dataclasses.replace(area, experiments=(dataclasses.replace(area.experiments[0], **experiment_fields),))


def _with_figure(area: object, **figure_fields: object) -> object:
    """`area` with its one figure's fields replaced."""
    figure = dataclasses.replace(area.experiments[0].figures[0], **figure_fields)
    return _with(area, figures=(figure,))


def test_a_valid_area_passes() -> None:
    schema.check((_valid_area(),))


BROKEN = {
    "a figure with no source": lambda a: _with_figure(a, sources=()),
    "a source that is not a file": lambda a: _with_figure(a, sources=("figures/rung4/never-run.json",)),
    "a direction the axis does not state": lambda a: _with_figure(a, y=schema.Axis("exploitability", "log", "lower")),
    "a fifth line": lambda a: _with_figure(a, series=a.experiments[0].figures[0].series * 5),
    "a zero on a log axis": lambda a: _with_figure(a, series=(schema.Series("s", ((1e6, 0.0),)),)),
    "bars on a numeric axis": lambda a: _with_figure(a, kind="bars"),
    "an experiment with no figure": lambda a: _with(a, figures=()),
    "an experiment with no paper": lambda a: _with(a, cites=()),
    "an experiment with no headline": lambda a: _with(a, headline=" "),
    "a status the pages cannot name": lambda a: _with(a, status="PLANNED"),
    "a parent that is not on the map": lambda a: _with(a, follows=("gone",)),
    "an area with no experiment": lambda a: dataclasses.replace(a, experiments=()),
    "a citation to a file that is not there": lambda a: _with(
        a, cites=(dataclasses.replace(a.experiments[0].cites[0], cited_in="src/nowhere.py"),)
    ),
}


@pytest.mark.parametrize("fault", BROKEN)
def test_check_refuses(fault: str) -> None:
    with pytest.raises(ValueError, match="research map"):
        schema.check((BROKEN[fault](_valid_area()),))


# ------------------------------------------------------------- the citations


def test_a_citation_is_one_the_code_makes() -> None:
    """Where a citation names the file that cites the paper, that file carries its arXiv id or first author and year."""
    for test in _content_map()["tests"]:
        for cite in test["cites"]:
            assert cite["authors"] and cite["title"] and cite["venue"] and 2000 < cite["year"] < 2030, test["id"]
            if not cite["cited_in"]:
                continue
            source = (ROOT / cite["cited_in"]).read_text()
            surname = re.split(r"[ ,&]", cite["authors"])[0]
            named = (cite["arxiv"] and cite["arxiv"] in source) or surname in source
            assert named, f"{test['id']}: {cite['cited_in']} does not cite {surname} {cite['year']} ({cite['arxiv']})"


def test_an_arxiv_id_is_an_arxiv_id() -> None:
    for test in _content_map()["tests"]:
        for cite in test["cites"]:
            assert cite["arxiv"] == "" or re.fullmatch(r"\d{4}\.\d{4,5}", cite["arxiv"]), (test["id"], cite["arxiv"])


# ------------------------------------------------------ what was cut stays cut

PRACTICE = (
    "pre-regist", "preregist", "placebo", "modal", "the mac", "win rule", "written before the run",
    "fair comparison", "equal work", "bit-identical",
)


def test_no_research_practice_is_on_the_map() -> None:
    """Alec's cut of 2026-12-23: the science, not how a comparison was policed."""
    content = _content_map()
    assert {a["id"] for a in content["angles"]} == {"deepcfr", "capacity", "regret", "sampling", "variance"}
    for angle in content["angles"]:
        text = f"{angle['name']} {angle['question']} {angle['blurb']}".lower()
        assert not any(word in text for word in PRACTICE), angle["id"]
    for test in content["tests"]:
        text = _reader_text(test).lower()
        said = next((word for word in PRACTICE if word in text), None)
        assert said is None, f"{test['id']} says {said!r}"


def test_every_experiment_has_a_result_to_show() -> None:
    """No section for the sake of a section: each experiment finished, and draws at least one chart from a file."""
    for test in _content_map()["tests"]:
        assert test["status"] in schema.STATUSES, test["id"]
        assert test["figures"] and all(f["sources"] for f in test["figures"]), test["id"]
        assert len(test["result"]) > 80, f"{test['id']} has a one-line result"


# --------------------------------------------- the numbers, derived a second way
#
# Each area module computes its sentences from the grade files. The functions
# below compute the same quantities by another route (a different key, a
# per-seed file where the module reads a summary, raw rows where it reads a
# median) and return the string a reader would quote. A module that misreads
# a file, or a file regenerated with other values, fails here by experiment.


def _fold_of_lcfr_over_deep_cfr_at_1m() -> str:
    lcfr = _grade("figures/rung3/grades.json", "lcfr/000100000/linear")  # 100,000 iterations × 10 workers
    return f"{lcfr / _grade(generator.FINAL_RUN, 'deep/00100/exact'):.1f}×"


def _width_cut_64_to_128() -> str:
    sizes = json.loads((ROOT / "figures/rung4/sweep.json").read_text())["sizes"]
    return f"{100 * (1 - sizes['128x3']['exact']['exploitability'] / sizes['64x3']['exact']['exploitability']):.0f}%"


def _representational_share() -> str:
    distill = json.loads((ROOT / "figures/rung4/distill/results.json").read_text())
    teacher = distill["teacher"]["exploitability"]
    copy = distill["arms"]["4x256-400k"]["exploitability"]
    return f"{100 * (copy - teacher) / (distill['deep_cfr']['exact']['exploitability'] - teacher):.0f}%"


def _pot_cut(power: str) -> str:
    raw = _grade("figures/rung4/sweep_256x4-s16000-lr5e-4.json", "deep/00200/exact")
    return f"{100 * (1 - _grade(f'figures/rung4/pot_{power}-256x4-s16000-lr5e-4.json', 'deep/00200/exact') / raw):.0f}%"


def _cfrplus_over_lcfr_at_20m() -> str:
    grades = "figures/rung3/grades.json"
    return f"{_grade(grades, 'cfrplus/002000000/linear') / _grade(grades, 'lcfr/002000000/linear'):.1f}×"


def _per_sample_rule_over_linear(rule: str) -> str:
    linear = _grade("figures/rung4/sweep_256x4.json", "deep/00050/exact")
    return f"{_grade(f'figures/rung4/rule_{rule}-256x4.json', 'deep/00050/exact') / linear:.0f}×"


def _rtcfr_current_gain(pick) -> str:
    """The largest or smallest cut RTCFR+ at μ = 10 makes to its control's current strategy at 1M hands, in percent."""
    rows = [json.loads(line) for line in (ROOT / "figures/rung3/friction_mini.jsonl").read_text().splitlines() if line]
    at = {(r["rule"], r["workers"], r["mu"]): r["current"] for r in rows if r["hands_per_seat"] == 1_000_000}
    gains = [1 - at[rule, workers, 10.0] / at[rule, workers, 0.0] for rule, workers, mu in at if mu == 10.0]
    return f"{100 * pick(gains):.1f}"


def _pcs_gain() -> str:
    def last(arm: str, seed: int) -> float:
        return _grade(f"figures/rung4/pcs/table-{arm}-s{seed}.json", "deep/00200/exact")

    gains = [1 - last("pcs", seed) / last("none", seed) for seed in range(3)]
    return f"{100 * sum(gains) / 3:.0f}%"


def _round_two_variance_reduction() -> str:
    """The betting-line arm's median variance ratio over its round-2 rows, inverted and at two significant figures."""
    rows = json.loads((ROOT / "figures/rung4/targeting/variance-table-line-s0.json").read_text())["rows"]
    ratios = sorted(row["ratio"] for row in rows if row["stage"] == "round 2")
    middle = len(ratios) // 2
    median = ratios[middle] if len(ratios) % 2 else (ratios[middle - 1] + ratios[middle]) / 2
    return f"{round(1 / median, -2):,.0f}×"


def _vr_gain_at_1m() -> str:
    mark = json.loads((ROOT / "figures/rung3/vr/verdict-vr_class.json").read_text())["by_mark"]["100"]
    gains = [(mark["b"][seed] - mark["a"][seed]) / mark["b"][seed] for seed in mark["a"]]
    return f"{100 * sum(gains) / len(gains):.1f}%"


def _class_key_round_two_residual() -> str:
    stages = json.loads((ROOT / "figures/rung3/vr/schemes-mean-t10-100k-hands.json").read_text())["by_stage"]
    return f"{100 * stages['round 2']['residual_share']['class']:.0f}%"


def _vr_gain_in_deep_cfr() -> str:
    """The mean over three seeds of the baseline's cut to Deep CFR's exact average at 1M hands, in percent."""

    def last(arm: str, seed: int) -> float:
        return _grade(f"figures/rung4/vr/net-{arm}-s{seed}.json", "deep/00100/exact")

    return f"{100 * sum(1 - last('vr_class', seed) / last('none', seed) for seed in range(3)) / 3:.1f}%"


PINNED = (
    ("convergence", _fold_of_lcfr_over_deep_cfr_at_1m),
    ("size-sweep", _width_cut_64_to_128),
    ("distill", _representational_share),
    ("pot-targets", lambda: _pot_cut("0.5")),
    ("pot-targets", lambda: _pot_cut("1")),
    ("rules-tabular", _cfrplus_over_lcfr_at_20m),
    ("rules-deep", lambda: _per_sample_rule_over_linear("dcfr")),
    ("rules-deep", lambda: _per_sample_rule_over_linear("cfrplus")),
    ("rtcfr", lambda: _rtcfr_current_gain(min)),
    ("rtcfr", lambda: _rtcfr_current_gain(max)),
    ("pcs", _pcs_gain),
    ("targeted", _round_two_variance_reduction),
    ("vr-mccfr", _vr_gain_at_1m),
    ("vr-deep", _vr_gain_in_deep_cfr),
    ("baselines", _class_key_round_two_residual),
)


@pytest.mark.parametrize("pin", range(len(PINNED)))
def test_a_quoted_number_is_what_its_file_says(pin: int) -> None:
    experiment, derive = PINNED[pin]
    test = next(t for t in _content_map()["tests"] if t["id"] == experiment)
    number = derive()
    assert number in _reader_text(test), f"{experiment} does not say {number}, which its grade files give"
