"""The rung-4 grades quoted in prose are the committed grades.

`README.md`'s rung-4 table and the scoreboard in `docs/notes/rung4-run-log.md`
are typed by hand from `figures/rung4/*.json` (and `figures/rung3/grades.json`
for LCFR). These tests read every number in those two tables back from its
file, so a re-grade or a typo cannot leave the prose quoting a stale value.
"""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUNG4 = ROOT / "figures" / "rung4"

# Hands per seat at mark t are 10,000·t; LCFR's lockstep iteration is 1,000·t.
HANDS = {"100k": 10, "200k": 20, "500k": 50, "1M": 100, "2M": 200, "5M": 500, "10M": 1000, "20M": 2000}


def load(name: str) -> dict:
    return json.loads((ROOT / name).read_text())


def lcfr(t: int) -> float:
    return load("figures/rung3/grades.json")[f"lcfr/{1_000 * t:09d}/linear"]["exploitability"]


def mark(file: str, t: int) -> float:
    return load(file)[f"deep/{t:05d}/exact"]["exploitability"]


def sweep(size: str) -> float:
    return load("figures/rung4/sweep.json")["sizes"][size]["exact"]["exploitability"]


def rows(text: str, header_start: str) -> list[list[str]]:
    """The body rows of the Markdown table whose header line starts with `header_start`."""
    lines = text.splitlines()
    starts = [i for i, line in enumerate(lines) if line.startswith(header_start)]
    assert len(starts) == 1, f"expected one table headed {header_start!r}, found {len(starts)}"
    start = starts[0]
    assert re.fullmatch(r"\|(\s*-+\s*\|)+", lines[start + 1]), f"no separator row under {header_start!r}"
    body = []
    for line in lines[start + 2 :]:
        if not line.startswith("|"):
            break
        body.append([cell.strip().strip("*") for cell in line.strip("|").split("|")])
    return body


def quoted(cell: str) -> float | None:
    """A grade cell's value, or None for a cell with no digit in it; any other number fails."""
    if not re.search(r"\d", cell):
        return None
    assert re.fullmatch(r"\d+\.\d{3}", cell), f"grades are quoted to three decimals: {cell!r}"
    return float(cell)


def test_the_readme_rung4_table_quotes_the_committed_grades():
    readme = (ROOT / "README.md").read_text()
    table = rows(readme, "| hands per seat | LCFR | 3 × 64 |")
    columns = (
        lambda t: lcfr(t),
        # The Mac 3 × 64 run was graded to t = 50; its 1M point is the Modal sweep's.
        lambda t: mark("figures/rung4/grades.json", t) if t <= 50 else sweep("64x3"),
        lambda t: sweep("128x3") if t == 100 else mark("figures/rung4/sweep_128x3_t200.json", t),
        lambda t: mark("figures/rung4/sweep_256x4.json", t),
        lambda t: mark("figures/rung4/sweep_256x4-s8000.json", t),
        lambda t: mark("figures/rung4/sweep_256x4-s16000-lr5e-4.json", t),
        lambda t: mark("figures/rung4/pot_0.5-256x4-s16000-lr5e-4.json", t),
        lambda t: mark("figures/rung4/pot_1-256x4-s16000-lr5e-4.json", t),
    )
    checked = 0
    for hands, *cells in table:
        t = HANDS[hands]
        for column, (source, cell) in enumerate(zip(columns, cells, strict=True), start=1):
            if (value := quoted(cell)) is not None:
                assert value == round(source(t), 3), (hands, column, cell)
                checked += 1
    # Every cell with a digit is checked or fails in quoted(), so this guards only an empty table.
    assert checked > 0


def test_the_readme_rung4_columns_are_the_refits_the_caption_says():
    # The caption: Adam at 1e-3 and a 4,000-step refit unless the header says otherwise.
    def refit(file: str, key: str) -> tuple[int, float]:
        config = load(file)[key]["config"]
        return config["steps"], config["lr"]

    spec = (4_000, 1e-3)
    assert refit("figures/rung4/grades.json", "deep/00010/exact") == spec
    sizes = load("figures/rung4/sweep.json")["sizes"]
    for size in ("64x3", "128x3"):
        assert (sizes[size]["exact"]["config"]["steps"], sizes[size]["exact"]["config"]["lr"]) == spec
    assert refit("figures/rung4/sweep_128x3_t200.json", "deep/00200/exact") == spec
    assert refit("figures/rung4/sweep_256x4.json", "deep/00100/exact") == spec
    assert refit("figures/rung4/sweep_256x4-s8000.json", "deep/00100/exact") == (8_000, 1e-3)
    assert refit("figures/rung4/sweep_256x4-s16000-lr5e-4.json", "deep/00100/exact") == (16_000, 5e-4)
    pot = load("figures/rung4/pot_0.5-256x4-s16000-lr5e-4.json")["deep/00100/exact"]["config"]
    assert (pot["steps"], pot["lr"], pot["pot_power"]) == (16_000, 5e-4, 0.5)
    pot_one = load("figures/rung4/pot_1-256x4-s16000-lr5e-4.json")
    for key in ("deep/00100/exact", "deep/02000/exact"):
        config = pot_one[key]["config"]
        assert (config["steps"], config["lr"], config["pot_power"]) == (16_000, 5e-4, 1.0)


def test_the_run_log_scoreboard_quotes_the_committed_grades():
    log = (ROOT / "docs" / "notes" / "rung4-run-log.md").read_text()
    table = rows(log, "| arm | where | net |")
    marks = (10, 20, 50, 100, 200, 500, 1000, 2000)
    checked = 0
    for arm, _where, net, _steps, _lr, _pot_power, *cells, file in table:
        file = file.strip("`")
        assert (ROOT / file).exists(), file
        for t, cell in zip(marks, cells, strict=True):
            if (value := quoted(cell)) is None:
                continue
            if file == "figures/rung3/grades.json":
                graded = lcfr(t)
            elif file == "figures/rung4/sweep.json":
                width_x_depth = "x".join(reversed(net.replace(" ", "").split("×")))
                graded = sweep(width_x_depth)
            else:
                graded = mark(file, t)
            assert value == round(graded, 3), (arm, t, cell)
            checked += 1
    # Every cell with a digit is checked or fails in quoted(), so this guards only an empty table.
    assert checked > 0


def test_the_readme_headline_rows_and_readings_quote_the_committed_grades():
    # The ladder table at the top of README.md, and the two rung-4 readings no table carries.
    readme = (ROOT / "README.md").read_text()
    pot_sqrt = "figures/rung4/pot_0.5-256x4-s16000-lr5e-4.json"
    pot_one = "figures/rung4/pot_1-256x4-s16000-lr5e-4.json"
    quotes = {
        "| 3 | Mini-drawmaha": f"LCFR wins: {lcfr(2_000):.3f} chips/hand at 20M hands per seat",
        "| 4 | Mini-drawmaha": (
            f"{mark(pot_one, 1_000):.3f} chips/hand at 10M hands per seat, where LCFR is at {lcfr(1_000):.3f}, "
            f"and still {mark(pot_one, 2_000):.3f} at 20M, where LCFR has reached {lcfr(2_000):.3f}"
        ),
    }
    for row_start, text in quotes.items():
        (row,) = [line for line in readme.splitlines() if line.startswith(row_start)]
        assert text in row, (row_start, text)
    assert f"reaches {lcfr(1_000):.3f} at 10M and {lcfr(2_000):.3f} at 20M" in readme
    assert f"grades {mark(pot_sqrt, 200):.3f} with ÷ √pot and {mark(pot_one, 200):.3f} with ÷ pot" in readme
    # the final arm's curve and the table's, as the reading quotes them, and the two four-figure grades of its last marks
    curve = " → ".join(f"{mark(pot_one, t):.3f}" for t in (100, 200, 500, 1_000, 2_000))
    assert f"{curve} from 1M to 20M hands" in readme
    assert f"from {mark(pot_one, 1_000):.4f} to {mark(pot_one, 2_000):.4f}" in readme
    # the headline's claim: below the table at every mark to 10M, above it at 20M
    for t in (100, 200, 500, 1_000):
        assert mark(pot_one, t) < lcfr(t)
    assert mark(pot_one, 2_000) > lcfr(2_000)


def test_the_final_arm_hours_quoted_in_prose_are_the_committed_wall_clock():
    # The README's "49 hours" for the net's last 10M hands, and the run log's clock row and total, are
    # `wall_clock_s` from the ÷ pot arm's file, so a re-grade cannot leave the prose quoting a stale clock.
    pot_one = load("figures/rung4/pot_1-256x4-s16000-lr5e-4.json")
    hours = {t: pot_one[f"deep/{t:05d}/exact"]["wall_clock_s"] / 3600 for t in (100, 200, 500, 1_000, 2_000)}
    last_10m = round(hours[2_000] - hours[1_000])
    readme = (ROOT / "README.md").read_text()
    assert f"The net's last 10M hands, {last_10m} hours of training, moved its grade" in readme
    log = (ROOT / "docs" / "notes" / "rung4-run-log.md").read_text()
    assert f"the second 10M hands, {last_10m} hours" in log
    assert f"{hours[2_000]:.1f} hours of training clock in all" in log
    (clock_row,) = [row for row in rows(log, "| hands per seat | 1M |") if row[0] == "training clock, hours"]
    assert clock_row[1:] == [f"{hours[t]:.1f}" for t in (100, 200, 500, 1_000, 2_000)]


def test_the_run_log_distillation_table_quotes_the_results_file():
    # Finding 9's table: each row names its arm in the results file, and quotes its error and grade to four places.
    log = (ROOT / "docs" / "notes" / "rung4-run-log.md").read_text()
    results = load("figures/rung4/distill/results.json")
    table = rows(log, "| arm | net | differs by |")
    teacher = results["teacher"]["exploitability"]
    assert len(table) >= 8
    for arm, _net, _what, steps, err, grade, ratio in table:
        record = results["arms"][arm.strip("`")]
        assert int(steps.replace(",", "")) == record["steps"], arm
        assert float(err) == round(record["rw_error"], 4), arm
        assert float(grade) == round(record["exploitability"], 4), arm
        assert ratio == f"{record['exploitability'] / teacher:.1f}×", arm
    # the three numbers the finding's prose and the README lean on
    assert f"graded {teacher:.4f}" in log
    headline = results["arms"]["4x256"]["exploitability"]
    deep = results["deep_cfr"]["exact"]["exploitability"]
    assert f"teacher {teacher:.4f} → copy {headline:.4f}" in log
    assert f"exact average {deep:.4f}" in log


def test_the_readme_distillation_bullet_quotes_the_results_file():
    readme = (ROOT / "README.md").read_text()
    results = load("figures/rung4/distill/results.json")
    arms, teacher, deep = results["arms"], results["teacher"]["exploitability"], results["deep_cfr"]["exact"]["exploitability"]
    (bullet,) = [line for line in readme.splitlines() if line.startswith("- **Distilling the table into the net")]
    assert f"graded {teacher:.4f}" in bullet
    assert f"The 4 × 256 copy grades {arms['4x256']['exploitability']:.4f} against the table's {teacher:.4f} and Deep CFR's {deep:.4f}" in bullet
    assert f"the 4 × 512 copy grades {arms['4x512']['exploitability']:.4f} and the 4 × 1024 copy {arms['4x1024']['exploitability']:.4f}" in bullet
    assert f"({arms['4x256']['exploitability']:.4f} against {arms['4x256-unweighted']['exploitability']:.4f})" in bullet
    assert f"half the infosets grades {arms['4x256-f0.5']['exploitability']:.4f}" in bullet
    whole = deep - teacher
    share = (arms["4x256"]["exploitability"] - teacher) / whole
    assert f"after 100,000 steps the split is about {share:.0%} / {1 - share:.0%}" in bullet
    long_share = (arms["4x256-400k"]["exploitability"] - teacher) / whole
    # "at most about a third": the tightest copy's share, the bound the headline states
    assert "at 4 × 256 at most about a third is what the net cannot hold" in bullet
    assert long_share < 0.34
    assert f"takes the 4 × 256 copy to {arms['4x256-400k']['exploitability']:.4f} and the split to {long_share:.0%} / {1 - long_share:.0%}" in bullet


def vr_grades(arm: str, t: int, column: str = "exact") -> list[float]:
    """The VR test's Deep CFR grades at mark `t`, one per seed 0–2, for `none` or `vr_class`."""
    return [load(f"figures/rung4/vr/net-{arm}-s{seed}.json")[f"deep/{t:05d}/{column}"]["exploitability"] for seed in range(3)]


def vr_gain(t: int, column: str = "exact") -> float:
    """The baseline's mean cut to exploitability at mark `t`, in percent of plain; negative is worse."""
    pairs = zip(vr_grades("none", t, column), vr_grades("vr_class", t, column), strict=True)
    return 100 * sum(1 - after / before for before, after in pairs) / 3


def test_the_vr_finding_quotes_the_committed_grades():
    """Finding 10, in the run log, its wiki page and the test's own note, says what `figures/rung4/vr/` holds."""
    note = (ROOT / "docs/notes/rung4-run-log.md").read_text()
    wiki = (ROOT / "docs/wiki/research/run-log.md").read_text()
    record = (ROOT / "docs/notes/vr-preregistration.md").read_text()
    plain, baselined = vr_grades("none", 100), vr_grades("vr_class", 100)
    for grades in (plain, baselined):
        assert " / ".join(f"{g:.4f}" for g in grades) in note
        assert " | ".join(f"{g:.4f}" for g in grades) in wiki
    for t in (20, 50, 100):
        for arm in ("none", "vr_class"):
            assert " / ".join(f"{g:.4f}" for g in vr_grades(arm, t)) in record
    assert f"{vr_gain(100):.1f}% lower on average" in note and f"{vr_gain(100):.1f}% lower on average" in wiki
    assert f"{-vr_gain(20):.1f}% and {-vr_gain(50):.1f}% higher" in " ".join(note.split())
    assert f"{vr_gain(100, 'pi'):.1f}% lower on average at 1M hands but {-vr_gain(50, 'pi'):.1f}% higher at 500k" in wiki
    assert max(plain) / min(plain) - 1 <= 0.01, "the plain seeds no longer lie within 1.0% of each other"
