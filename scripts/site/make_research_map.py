"""Write the research map's data, `web/research-studies/content-map.js`, from committed results.

    uv run python scripts/site/make_research_map.py

The research map's pages under `web/research-studies/` (`a.html`, the site's
Research page at `/research`, and `b.html`, the study kept beside it) are
plain pages with no build step: they load `content-map.js` as a script and
draw what it holds. That file is
this script's output and is never edited by hand
(`tests/test_research_map.py` regenerates it in memory and fails on any
difference). Each research area is one module under
`scripts/site/research_map/`, which reads its grade files and returns an
`Area` of `Experiment`s (`research_map/schema.py`): the sentences, the stat
tiles and every chart's points are computed there from the files a figure
lists under `sources`.

The centre of the map is one number, Deep CFR's last exact-average grade, read
here from the run that reached 20M hands.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from research_map import capacity, deep_cfr, regret, sampling, variance  # noqa: E402
from research_map.schema import ROOT, Area, as_content_map, load  # noqa: E402

OUT = ROOT / "web" / "research-studies" / "content-map.js"
ME = "scripts/site/make_research_map.py"
FINAL_RUN = "figures/rung4/pot_1-256x4-s16000-lr5e-4.json"

HEADER = f"""/*
 * content-map.js — the research map's data, as the two studies draw it.
 *
 * WRITTEN BY {ME}; do not edit. Every number, sentence and
 * chart point here is computed from a committed result file by the area
 * modules under scripts/site/research_map/, and each figure lists the files
 * it was read from under `sources`. To change a word or a chart, change its
 * module and run
 *
 *     uv run python {ME}
 *
 * The object sits between two marker comments as strict JSON, so the test
 * file can read it without running JavaScript.
 */
(function (root, factory) {{
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.CONTENT_MAP = factory();
}})(typeof self !== 'undefined' ? self : this, function () {{
  return /* content-map:begin */"""
FOOTER = """/* content-map:end */;
});
"""


def areas() -> tuple[Area, ...]:
    """Every research area in the order the map reads them, innermost first."""
    return (deep_cfr.area(), capacity.area(), regret.area(), sampling.area(), variance.area())


def centre() -> dict:
    """The record at the centre of the map: Deep CFR's exact-average grade at its last mark.

    Out: `{value, unit, note}`. The value is the exact average's
    exploitability at the last graded mark of the ÷ pot run, the longest
    Deep CFR run on this game, as that run's own file records it; the note
    says how many hands per seat that mark had seen.
    """
    grades = load(FINAL_RUN)
    last = max((key for key in grades if key.endswith("/exact")), key=lambda key: grades[key]["hands_per_seat"])
    millions = grades[last]["hands_per_seat"] // 1_000_000
    return {
        "value": f"{grades[last]['exploitability']:.3f}",
        "unit": "chips per hand",
        "note": f"Deep CFR at {millions}M hands",
    }


def render() -> str:
    """The whole of `content-map.js` as text: the header, the map as indented JSON, the footer."""
    body = json.dumps(as_content_map(centre(), areas()), indent=1, ensure_ascii=False)
    return f"{HEADER}{body}{FOOTER}"


def main() -> None:
    OUT.write_text(render())
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
