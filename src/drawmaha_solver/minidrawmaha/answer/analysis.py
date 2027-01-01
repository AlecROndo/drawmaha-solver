"""Rung 3's analysis: which regret rule solved mini-drawmaha, and what the answer plays.

Rungs 1 and 2 solved their game inside this script. Rung 3 cannot: the race
that settles it trained four regret rules for 2,000,000 lockstep iterations
each on Modal (W = 10 hands per seat per iteration, so 20M hands per seat),
and grading one checkpoint with the exact best-response walk takes about two
minutes. So the work is split in two:

* `--grade-runs DIR` grades every checkpoint under `DIR/<rule>/` that
  `figures/rung3/grades.json` does not already hold, in every averaging column
  the run banked, and adds the result. This is the slow, rare half, and it
  needs the checkpoints (555 MB each), which live on the Modal Volume.
* Without it, the script reads the committed `grades.json` and the frozen
  strategy (`strategy.py`, fetched from the release) and draws the figures.
  That half takes about two minutes, and every number it prints is
  reproducible from two committed or pinned files.

`grades.json` maps a key to one grade (both best responses, their mean — the
exploitability — and P0's self-play value, in chips per hand). A run's key is
`rule/iteration/column`: the rule's directory name on the Volume, the
iteration zero-padded to nine digits so the keys sort in training order, and
the averaging column the strategy was read from. The one other key is
`uniform_random`, the reference line: every infoset played uniformly.

The four figures:

1. **The race.** Exploitability against hands sampled, one line per rule. LCFR
   and vanilla — the two rules that keep negative regret — finish 3–4× below
   CFR+ and DCFR, which floor it or discount it away. CFR+ and DCFR share
   one hue (in two shades) because, under sampling, they treat negative regret
   the same way: a row is revisited every ~37,000 iterations at the median,
   and DCFR's per-iteration halving takes a negative regret to exactly zero
   long before that, which is CFR+'s floor. They are not one algorithm —
   DCFR also discounts positive regret and the two average differently — so
   the curves lie close (24.8 against 25.0 per 100), not identically.
2. **The averaging columns at 2M.** The same strategies, averaged under
   different weights. Linear beats uniform for both vanilla and CFR+.
3. **Round-1 betting**, by what the dealt hand already is on its own (its
   inner category): how often P0 bets out, how often P1 bets when checked
   to, and how often P1 folds to a bet. P0 leads 19–40% of every category
   and slowplays trips (21%); P1 checked to bets trips and straight flushes
   97% of the time; and facing a bet P1 folds a pair (39%) more often than
   high card (28%).
4. **The draw**, after round 1 is checked through: how often each player
   throws a card, by inner category. High cards and pairs throw 88–98% of
   the time, flushes and better at most 10%. P1 throws more often after
   P0 stands pat (a straight: 41% against 32%).

Every figure's title is read off the data it draws, so a regrade that moves a
number moves the title with it; the readings in this docstring are the
committed data's.

**Rung 4 reads its answer against this one.** `deep-analysis` (`deep_main`)
takes `figures/rung4/grades.json` — rung 4's Deep CFR run graded three ways
at each grid mark, keyed `deep/<t>/<exact|pi|current>` by
`scripts/deepcfr/modal_rung4.py` — and this file's `grades.json`, and
draws the price figure: exploitability against hands per seat for LCFR's
linear average and for Deep CFR's exact average, Π and current iterate,
with a second panel of each object's grade divided by LCFR's at EQUAL
hands (`price_table`). That ratio is the spec's one number: how much more
exploitable the net is than the table once both have seen the same hands.
It lives here, beside rung 3's figures, because it is a reading of rung 3's
record as much as rung 4's, and because the grader, the keys and the
figure style are all this module's.

Figures 3 and 4 average the strategy over every physical deal of a category
with equal weight: they answer "holding this, what does the solution do", not
"how often does this line happen". A spot's reach is not in them, and neither
is the outer half: the category is the three held cards alone, so a gap
between two categories can be a mixture of the board textures their deals
meet rather than a property of the category. The readings above are what the
strategy does, not tested reasons for it.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import asdict, dataclass
from itertools import combinations
from pathlib import Path

import numpy as np
from matplotlib.colors import to_hex, to_rgb
from matplotlib.ticker import FormatStrFormatter

from drawmaha_solver.deepcfr.targeting import groups, n_rows, row_offsets
from drawmaha_solver.minidrawmaha.rules.cards import DECK, Card
from drawmaha_solver.minidrawmaha.rules.enumeration import PublicPoint, public_decision_points
from drawmaha_solver.minidrawmaha.exploitability import (
    best_response_value,
    expected_value,
    gains_by_infoset,
    minidrawmaha_game,
)
from drawmaha_solver.minidrawmaha.rules.game import (
    DRAW_ACTIONS,
    Action,
    DrawSignal,
    InfoSet,
    canonical_picture,
)
from drawmaha_solver.minidrawmaha.rules.hands import InnerCategory, inner_score
from drawmaha_solver.minidrawmaha.rules.settings import POT_LIMIT_26
from drawmaha_solver.minidrawmaha.solver.lockstep import read_lockstep
from drawmaha_solver.minidrawmaha.solver.regret_rules import (
    PRIMARY_AVERAGE,
    Average,
    RegretRule,
    validate_averages,
)
from drawmaha_solver.minidrawmaha.answer.strategy import (
    STRATEGY_SHA256,
    StrategyInfo,
    fetch_strategy,
    from_checkpoint,
    load_strategy,
    sha256_of,
    uniform_strategy,
)
from drawmaha_solver.plotting import (
    BASELINE,
    CATEGORICAL,
    MUTED,
    SECONDARY,
    SURFACE,
    legend,
    new_axes,
    save,
)
from drawmaha_solver.plotting import GRID as GRID_COLOUR

# ---------------------------------------------------------------------------
# Files, keys and the four rules
# ---------------------------------------------------------------------------

FIGURES = Path("figures/rung3")
GRADES = FIGURES / "grades.json"

# The reference line's key in `grades.json`: the only key that names no run.
UNIFORM_RANDOM = "uniform_random"

# One entry of `grades.json`. A run's entry also carries its `workers` and
# `seed`, which the reference line has no use for.
Grade = dict[str, float]

@dataclass(frozen=True, slots=True)
class _Rule:
    """One regret rule as the analysis reads and draws it.

    `trains` is what the rule's checkpoints record, which is not the directory
    name (`cfrplus` holds runs that record `cfr+`). `keeps_negative_regret`
    splits the race's verdict: vanilla and LCFR carry negative regret forward,
    CFR+ floors it and DCFR halves it to zero between a row's visits.
    """

    trains: RegretRule
    label: str
    keeps_negative_regret: bool
    colour: str
    linestyle: str | tuple[int, tuple[int, int]]
    linewidth: float
    zorder: int

# CFR+ and DCFR are one family (both drop negative regret) and their curves
# lie almost on top of each other, so they share CATEGORICAL[1]'s hue in two
# shades: DCFR goes wide underneath in a light tint, CFR+ dashed on top in a
# dark shade. In one shade the dashes vanish into the wide line beneath them.
_FAMILY_LIGHT = to_hex((np.array(to_rgb(CATEGORICAL[1])) + to_rgb(SURFACE)) / 2)
_FAMILY_DARK = to_hex(0.7 * np.array(to_rgb(CATEGORICAL[1])))

# Keyed by the directory name the Volume and `grades.json` both use, in the
# order the legend and the answer sheet list them.
RULES: dict[str, _Rule] = {
    "vanilla": _Rule(RegretRule.VANILLA, "vanilla", True, CATEGORICAL[0], "-", 1.8, 3),
    "lcfr": _Rule(RegretRule.LCFR, "LCFR", True, CATEGORICAL[2], "-", 1.8, 3),
    "cfrplus": _Rule(RegretRule.CFR_PLUS, "CFR+", False, _FAMILY_DARK, (0, (4, 3)), 1.8, 4),
    "dcfr": _Rule(RegretRule.DCFR, "DCFR", False, _FAMILY_LIGHT, "-", 4.0, 3),
}

COLUMN_COLOURS = {
    Average.LINEAR: CATEGORICAL[0],
    Average.UNIFORM: CATEGORICAL[1],
    Average.QUADRATIC: CATEGORICAL[2],
}

# Rung 4's files, and the three graded objects of one Deep CFR grid mark.
RUNG4 = Path("figures/rung4")
DEEP_GRADES = RUNG4 / "grades.json"
# The first word of a rung-4 key, and the `rule` its frozen strategies carry.
DEEP = "deep"
# In the spec's order; the column each `FrozenStrategy` names in its info.
DEEP_COLUMNS = ("exact", "pi", "current")

@dataclass(frozen=True, slots=True)
class _DeepLine:
    """How one graded object is drawn: its legend label and its ink."""

    label: str
    colour: str
    linestyle: str | tuple[int, tuple[int, int]]

# LCFR keeps its race colour; the exact average, the headline object, takes
# the first categorical ink, Π the second, and the current iterate — the one
# that cycles and never converges — is dashed in the secondary ink.
DEEP_LINES = {
    "exact": _DeepLine("Deep CFR, exact average", CATEGORICAL[0], "-"),
    "pi": _DeepLine("Deep CFR, Π (policy net)", CATEGORICAL[1], "-"),
    "current": _DeepLine("Deep CFR, current iterate", SECONDARY, (0, (4, 3))),
}

@dataclass(frozen=True, slots=True)
class _Point:
    """One run entry of `grades.json`, its key parsed and checked."""

    rule: str
    iteration: int
    column: Average
    grade: Grade

    @property
    def hands(self) -> int:
        """Hands sampled per seat: `workers` hands each lockstep iteration."""
        return self.iteration * int(self.grade["workers"])

@dataclass(frozen=True, slots=True)
class _Spot:
    """A place in the tree the readouts visit with every deal: who acts, after what."""

    player: int
    draws: tuple[DrawSignal, ...]
    betting: tuple[tuple[Action, ...], ...]

_CHECK, _BET = Action.CHECK_CALL, Action.POT

# Round 1's three spots. Columns: check, bet for the first two; fold, call,
# raise facing the bet.
ROUND_ONE_SPOTS = {
    "p0_open": _Spot(player=0, draws=(), betting=((),)),
    "p1_checked_to": _Spot(player=1, draws=(), betting=((_CHECK,),)),
    "p1_facing_bet": _Spot(player=1, draws=(), betting=((_BET,),)),
}

# The draw after a checked-through round 1. P1 sees how many cards P0 threw,
# so its row is read after each answer. Columns: stand pat, throw low, mid, top.
DRAW_SPOTS = {
    "p0": _Spot(player=0, draws=(), betting=((_CHECK, _CHECK),)),
    "p1_after_pat": _Spot(player=1, draws=(DrawSignal(0),), betting=((_CHECK, _CHECK),)),
    "p1_after_draw": _Spot(player=1, draws=(DrawSignal(1),), betting=((_CHECK, _CHECK),)),
}

# The inner categories each figure title reads its claim off.
_MADE = ("trips", "straight_flush")
_WEAK = ("high_card", "pair")
_STRONG = ("flush", "straight_flush", "trips")

# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> None:
    """Grade what is new, then draw the four figures and write the answer sheet.

    Steps:
      1. With `--grade-runs DIR`, grade every checkpoint column `--grades` lacks.
      2. Read the grades and load the frozen strategy (`--strategy`, else the
         release, checked against `STRATEGY_SHA256`).
      3. Grade the frozen strategy and read its round-1 and draw spots.
      4. Draw the four figures into `--out`.
      5. Write `answer_sheet.json` beside them and print its summary.
    """
    args = _parse_args(argv)

    # Step 1: grade new checkpoints
    if args.grade_runs is not None:
        grade_runs(args.grade_runs, args.grades)

    # Step 2: read the inputs
    grades = json.loads(args.grades.read_text())
    strategy = load_strategy(args.strategy or fetch_strategy())

    # Step 3: read the frozen strategy
    print("grading the frozen strategy...", flush=True)
    frozen = grade(strategy)
    round_one = round_one_frequencies(strategy)
    draw = draw_frequencies(strategy)

    # Step 4: draw the figures
    fig_race(grades, args.out / "race.png")
    fig_columns(grades, args.out / "averaging_columns.png")
    fig_round_one(round_one, args.out / "round_one_betting.png")
    fig_draw(draw, args.out / "draw.png")

    # Step 5: write and print the answer sheet
    sheet = answer_sheet(
        grades=grades, info=strategy.info, frozen=frozen, round_one=round_one, draw=draw
    )
    (args.out / "answer_sheet.json").write_text(json.dumps(sheet, indent=2) + "\n")
    print(f"wrote {(args.out / 'answer_sheet.json').resolve()}")
    print_summary(sheet)

def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Rung-3 analysis")
    parser.add_argument("--grades", type=Path, default=GRADES)
    parser.add_argument("--out", type=Path, default=FIGURES)
    parser.add_argument(
        "--grade-runs", type=Path, help="grade DIR/<rule>/iter-*.npz into --grades first"
    )
    parser.add_argument("--strategy", type=Path, help="a frozen strategy .npz")
    return parser.parse_args(argv)

# ---------------------------------------------------------------------------
# Grading checkpoints into grades.json
# ---------------------------------------------------------------------------

def grade_runs(runs: Path, grades_path: Path) -> None:
    """Grade every checkpoint and column not yet in `grades_path`, saving after each.

    Reads `runs/<rule>/iter-*.npz` for each rule in `RULES`; any other
    directory under `runs` (the Volume keeps a `grades/` there) is not a run
    and is left alone. Each checkpoint is graded in its primary column and
    every extra column it banked. A key already in the file is never redone,
    and the file is rewritten after each grade, so an interrupted pass keeps
    what it finished and the next one resumes.

    Also grades the uniform-random profile once, as the `uniform_random`
    reference line the race is drawn against, so every entry in the committed
    file has a producer here.

    Refuses a `runs` that is not a directory — a mistyped path would otherwise
    grade nothing and look like a pass with nothing new — and a checkpoint
    whose recorded rule is not the one its directory names, which would bank
    one rule's grade under another's line.
    """
    if not runs.is_dir():
        raise FileNotFoundError(f"--grade-runs {runs} is not a directory")
    grades = json.loads(grades_path.read_text()) if grades_path.exists() else {}

    def bank(key: str, value: Grade) -> None:
        grades[key] = value
        grades_path.parent.mkdir(parents=True, exist_ok=True)
        grades_path.write_text(json.dumps(grades, indent=2, sort_keys=True) + "\n")

    if UNIFORM_RANDOM not in grades:
        print(f"grading {UNIFORM_RANDOM}...", flush=True)
        bank(UNIFORM_RANDOM, grade(uniform_strategy()))
    for name, rule in RULES.items():
        for checkpoint in sorted((runs / name).glob("iter-*.npz")):
            run = read_lockstep(checkpoint)
            if RegretRule(run["rule"]) is not rule.trains:
                raise ValueError(
                    f"{checkpoint} was trained under {run['rule']!r}, "
                    f"not the {rule.trains.value!r} its directory names"
                )
            for column in (PRIMARY_AVERAGE, *validate_averages(run["averages"])):
                key = grade_key(name, run["iteration"], column)
                if key in grades:
                    continue
                print(f"grading {key}...", flush=True)
                bank(key, {
                    **grade(from_checkpoint(checkpoint, column)),
                    "workers": run["workers"],
                    "seed": run["seed"],
                })

def grade_key(rule: str, iteration: int, column: Average | str) -> str:
    """The `grades.json` key for one rule's checkpoint read in one averaging column."""
    return f"{rule}/{int(iteration):09d}/{Average(column).value}"

def grade(strategies: Mapping) -> Grade:
    """Both best responses, their mean, and P0's value in self-play, in chips/hand.

    `strategies` is any profile the exact grader takes: a `Mapping` from
    `InfoSet` to its probability row. This is the two-minute call. Graded
    as the 26-chip game, which is the game every strategy this module reads
    was solved at.
    """
    game = minidrawmaha_game(POT_LIMIT_26)
    br = [best_response_value(strategies, responder=seat, game=game) for seat in (0, 1)]
    return {
        "br0": br[0],
        "br1": br[1],
        "exploitability": (br[0] + br[1]) / 2,
        "value_p0": expected_value(strategies, game=game)[0],
    }

# ---------------------------------------------------------------------------
# Reading the frozen strategy, spot by spot
# ---------------------------------------------------------------------------

def round_one_frequencies(strategies: Mapping) -> dict[str, dict[str, list[float]]]:
    """Round-1 strategies by inner category, averaged over every physical deal.

    Keyed by spot (`ROUND_ONE_SPOTS`), then by category name in `InnerCategory`
    order; each value is the mean probability row.
    """
    return _spot_frequencies(strategies, ROUND_ONE_SPOTS)

def draw_frequencies(strategies: Mapping) -> dict[str, dict[str, list[float]]]:
    """Draw strategies after a checked-through round 1, by inner category.

    Keyed by spot (`DRAW_SPOTS`), then by category name in `InnerCategory`
    order; each value is the mean probability row.
    """
    return _spot_frequencies(strategies, DRAW_SPOTS)

def _spot_frequencies(
    strategies: Mapping, spots: Mapping[str, _Spot]
) -> dict[str, dict[str, list[float]]]:
    rows: dict[str, dict[InnerCategory, list[np.ndarray]]] = {name: {} for name in spots}
    for hole, board in _holes_and_boards():
        category = inner_score(hole).category
        for name, spot in spots.items():
            rows[name].setdefault(category, []).append(_row(strategies, spot, hole, board))
    # Every category is dealt (455 holes cover all six), so indexing each one
    # is safe, and a category that went missing would raise here.
    return {
        name: {c.name.lower(): np.mean(found[c], axis=0).tolist() for c in InnerCategory}
        for name, found in rows.items()
    }

def _holes_and_boards() -> Iterator[tuple[tuple[Card, ...], tuple[Card]]]:
    """Every physical (hole, first board card) pair: 455 holes × 12 boards."""
    for hole in combinations(DECK, 3):
        for card in DECK:
            if card not in hole:
                yield hole, (card,)

def _row(
    strategies: Mapping, spot: _Spot, hole: tuple[Card, ...], board: tuple[Card]
) -> np.ndarray:
    hole, discarded, board = canonical_picture(hole, (), board)
    key = InfoSet(
        player=spot.player, hole=hole, discarded=discarded, board=board,
        draws=spot.draws, betting=spot.betting,
        settings=POT_LIMIT_26,
    )
    return np.asarray(strategies[key], dtype=np.float64)

# ---------------------------------------------------------------------------
# Reading grades.json
# ---------------------------------------------------------------------------

def series(
    grades: Mapping[str, Grade], rule: str, *, column: Average | str = PRIMARY_AVERAGE
) -> list[tuple[int, float]]:
    """(hands per seat, exploitability) for one rule and column, in training order."""
    return sorted(
        (point.hands, point.grade["exploitability"])
        for point in _points(grades)
        if point.rule == rule and point.column == column
    )

def _points(grades: Mapping[str, Grade]) -> Iterator[_Point]:
    """Every run entry, skipping the reference line and refusing any key it cannot read."""
    for key, value in grades.items():
        if key == UNIFORM_RANDOM:
            continue
        parts = key.split("/")
        if len(parts) != 3:
            raise ValueError(f"{key!r} is neither {UNIFORM_RANDOM!r} nor rule/iteration/column")
        rule, iteration, column = parts
        if rule not in RULES:
            raise ValueError(f"{key!r} names no known rule; expected one of {list(RULES)}")
        if column not in {average.value for average in Average}:
            raise ValueError(
                f"{key!r} names no averaging column; expected one of {[a.value for a in Average]}"
            )
        yield _Point(rule=rule, iteration=int(iteration), column=Average(column), grade=value)

def _workers(grades: Mapping[str, Grade]) -> int:
    """The lockstep width every run shares; the figures' hand counts assume one."""
    widths = {int(point.grade["workers"]) for point in _points(grades)}
    if len(widths) != 1:
        raise ValueError(f"the runs disagree on hands per iteration: {sorted(widths)}")
    return widths.pop()

def _in_millions(hands: int) -> str:
    return f"{hands / 1e6:g}M"

# ---------------------------------------------------------------------------
# Figures
# ---------------------------------------------------------------------------

def fig_race(grades: Mapping[str, Grade], out: Path) -> None:
    """Exploitability against hands sampled, one line per rule, over the uniform line.

    Refuses grades without the `uniform_random` reference line, which
    `grade_runs` always banks. The title claims that keeping negative regret
    wins only when every rule that keeps it finishes below every rule that
    does not.
    """
    if UNIFORM_RANDOM not in grades:
        raise ValueError(f"no {UNIFORM_RANDOM!r} line to draw the race against; "
                         "`--grade-runs` banks it")
    lines = {name: series(grades, name) for name in RULES}
    fig, ax = new_axes(_race_title(lines))
    for name, rule in RULES.items():
        hands, value = zip(*lines[name])
        ax.plot(hands, np.array(value) * 100, color=rule.colour, linestyle=rule.linestyle,
                linewidth=rule.linewidth, marker="o", markersize=3.5, label=rule.label,
                zorder=rule.zorder)
    ax.axhline(grades[UNIFORM_RANDOM]["exploitability"] * 100, color=BASELINE,
               linewidth=1.2, linestyle="--", label="uniform random play")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel(f"hands sampled per seat ({_workers(grades)} per lockstep iteration)",
                  color=MUTED, fontsize=9)
    ax.set_ylabel("exploitability (chips per 100 hands, ante 1)", color=MUTED, fontsize=9)
    legend(ax, loc="lower left")
    save(fig, out)

def _race_title(lines: Mapping[str, list[tuple[int, float]]]) -> str:
    last = {name: line[-1] for name, line in lines.items()}
    final = {name: value * 100 for name, (_, value) in last.items()}

    def standings(keeps: bool) -> list[str]:
        names = [name for name, rule in RULES.items() if rule.keeps_negative_regret is keeps]
        return sorted(names, key=final.__getitem__)

    keepers, flooring = standings(True), standings(False)
    wins = max(final[name] for name in keepers) < min(final[name] for name in flooring)
    verdict = "Keeping negative regret wins" if wins else "Keeping negative regret does not win outright"
    hands = {count for count, _ in last.values()}
    at = f"at {_in_millions(hands.pop())} hands" if len(hands) == 1 else "at each run's last checkpoint"

    def listed(names: list[str]) -> str:
        return " and ".join(f"{RULES[name].label} {final[name]:.1f}" for name in names)

    return f"{verdict}: {listed(keepers)} vs {listed(flooring)} chips/100 {at}"

def fig_columns(grades: Mapping[str, Grade], out: Path) -> None:
    """Every averaging column at the race's last iteration, as bars.

    Refuses rather than draw a rule whose last checkpoint is missing, since its
    bars would then compare a shorter run against the others. The title's
    verdicts are read off the bars, each column against its rule's linear one.
    """
    points = list(_points(grades))
    last = max(point.iteration for point in points)
    behind = sorted({p.rule for p in points} - {p.rule for p in points if p.iteration == last})
    if behind:
        raise ValueError(f"{behind} have no checkpoint at iteration {last:,}")
    at = {(p.rule, p.column): p.grade["exploitability"] * 100
          for p in points if p.iteration == last}
    fig, ax = new_axes(
        "Averaging is a free choice at train time:\n" + "; ".join(_column_verdicts(at)),
        figsize=(8, 3.8),
    )
    bars = sorted(at.items(), key=lambda bar: bar[1])
    labels = [f"{RULES[rule].label} · {column.value}" for (rule, column), _ in bars]
    values = [value for _, value in bars]
    ax.barh(labels, values, color=[COLUMN_COLOURS[column] for (_, column), _ in bars],
            height=0.6)
    for y, value in enumerate(values):
        ax.text(value + 0.4, y, f"{value:.1f}", va="center", color=SECONDARY, fontsize=8.5)
    ax.invert_yaxis()
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=BASELINE, linewidth=0.5)
    ax.set_xlabel(f"exploitability at {_in_millions(last * _workers(grades))} hands "
                  "(chips per 100 hands)", color=MUTED, fontsize=9)
    save(fig, out)

def _column_verdicts(at: Mapping[tuple[str, Average], float]) -> list[str]:
    """One `winner beats loser for <rules>` clause per column pairing, in `RULES` order."""
    verdicts: dict[tuple[Average, Average], list[str]] = {}
    for name, rule in RULES.items():
        for column in Average:
            if column is PRIMARY_AVERAGE or (name, column) not in at:
                continue
            linear = at[name, PRIMARY_AVERAGE]
            pair = (PRIMARY_AVERAGE, column) if linear < at[name, column] else (column, PRIMARY_AVERAGE)
            verdicts.setdefault(pair, []).append(rule.label)
    return [f"{winner.value} beats {loser.value} for {' and '.join(labels)}"
            for (winner, loser), labels in verdicts.items()]

def fig_round_one(freqs: Mapping[str, Mapping[str, list[float]]], out: Path) -> None:
    """P0's lead, P1's bet when checked to and P1's fold to a bet, by inner category."""
    made = min(freqs["p1_checked_to"][c][1] for c in _MADE)
    fold = {c: freqs["p1_facing_bet"][c][0] for c in _WEAK}
    fig, ax = new_axes(
        f"Round 1: checked to, P1 bets trips and straight flushes {made:.0%};\n"
        f"facing a bet it folds a pair {fold['pair']:.0%}, high card {fold['high_card']:.0%}",
        figsize=(8.5, 4.5),
    )
    categories = list(freqs["p0_open"])
    _category_bars(ax, categories, (
        ("P0 bets out", CATEGORICAL[0], [freqs["p0_open"][c][1] for c in categories]),
        ("P1 bets when checked to", CATEGORICAL[2],
         [freqs["p1_checked_to"][c][1] for c in categories]),
        ("P1 folds to a bet", CATEGORICAL[1], [freqs["p1_facing_bet"][c][0] for c in categories]),
    ))
    ax.set_ylabel("frequency, every deal of the category weighted equally", color=MUTED, fontsize=9)
    legend(ax, loc="upper left")
    save(fig, out)

def fig_draw(freqs: Mapping[str, Mapping[str, list[float]]], out: Path) -> None:
    """How often each player throws a card after round 1 checks through, by inner category."""
    thrown = {name: {c: 1 - row[0] for c, row in by_category.items()}
              for name, by_category in freqs.items()}
    weak = [thrown[name][c] for name in thrown for c in _WEAK]
    strong = max(thrown[name][c] for name in thrown for c in _STRONG)
    straight = {name: thrown[name]["straight"] for name in ("p1_after_pat", "p1_after_draw")}
    fig, ax = new_axes(
        f"The draw: high cards and pairs throw {min(weak):.0%}–{max(weak):.0%}, "
        f"flushes and better at most {strong:.0%};\n"
        f"P1's straight throws {straight['p1_after_pat']:.0%} after a pat P0, "
        f"{straight['p1_after_draw']:.0%} after a draw",
        figsize=(8.5, 4.5),
    )
    categories = list(freqs["p0"])
    _category_bars(ax, categories, tuple(
        (label, colour, [thrown[name][c] for c in categories])
        for name, label, colour in (
            ("p0", "P0 draws", CATEGORICAL[0]),
            ("p1_after_pat", "P1 draws, P0 stood pat", CATEGORICAL[2]),
            ("p1_after_draw", "P1 draws, P0 drew one", CATEGORICAL[1]),
        )
    ))
    ax.set_ylabel("frequency of throwing a card (round 1 checked through)", color=MUTED, fontsize=9)
    legend(ax, loc="upper right")
    save(fig, out)

def _category_bars(
    ax, categories: list[str], bars: Sequence[tuple[str, str, list[float]]]
) -> None:
    """Three bars per inner category, side by side, on a 0–1 frequency axis."""
    positions = np.arange(len(categories))
    width = 0.27
    for offset, (label, colour, values) in zip((-width, 0, width), bars, strict=True):
        ax.bar(positions + offset, values, width, color=colour, label=label)
    ax.set_xticks(positions, [c.replace("_", " ") for c in categories])
    ax.set_ylim(0, 1.0)
    ax.set_xlabel("what the three dealt cards make on their own (inner half)",
                  color=MUTED, fontsize=9)

# ---------------------------------------------------------------------------
# The answer sheet
# ---------------------------------------------------------------------------

def answer_sheet(
    *,
    grades: Mapping[str, Grade],
    info: StrategyInfo,
    frozen: Grade,
    round_one: dict[str, dict[str, list[float]]],
    draw: dict[str, dict[str, list[float]]],
) -> dict:
    """Every number the figures and the README quote, as plain JSON.

    `race_final_linear` is each rule's last linear-column point; `frozen_strategy`
    is the frozen strategy's grade, where it came from and the digest it is
    pinned to; `columns` names the entries of each readout's rows.
    """
    final = {}
    for name, rule in RULES.items():
        hands, value = series(grades, name)[-1]
        final[rule.label] = {"hands_per_seat": hands, "exploitability": value}
    return {
        "race_final_linear": final,
        "frozen_strategy": {
            **frozen,
            "rule": info.rule,
            "column": info.column,
            "iteration": info.iteration,
            "workers": info.workers,
            "seed": info.seed,
            "sha256": STRATEGY_SHA256,
        },
        "round_one": round_one,
        "draw": draw,
        "columns": {
            "round_one": {"p0_open": ["check", "bet"], "p1_checked_to": ["check", "bet"],
                          "p1_facing_bet": ["fold", "call", "raise"]},
            "draw": ["stand pat", "throw low", "throw mid", "throw top"],
        },
    }

def print_summary(sheet: dict) -> None:
    """The frozen strategy's grade and the race's final standings, for the terminal."""
    frozen = sheet["frozen_strategy"]
    print(f"\nrung 3: {frozen['rule'].upper()} after {frozen['iteration']:,} iterations "
          f"({frozen['workers']} hands per seat each), {frozen['column']} average\n")
    print(f"  exploitability            {frozen['exploitability']:.6f} chips/hand "
          f"({frozen['exploitability'] * 100:.2f} per 100)")
    print(f"  best responses            BR_0 {frozen['br0']:+.6f}   BR_1 {frozen['br1']:+.6f}")
    print(f"  game value to P0          {frozen['value_p0']:+.6f} (self-play)")
    print("\n  the race, linear average, at the last checkpoint:")
    for rule, value in sheet["race_final_linear"].items():
        print(f"    {rule:<8} {value['exploitability'] * 100:6.2f} per 100 "
              f"at {value['hands_per_seat']:,} hands")

# ---------------------------------------------------------------------------
# Where the exploitability lives: spots binned by how often they are reached
# ---------------------------------------------------------------------------

STAGES = ("round 1", "draw", "round 2")

# Frequency floors, per hand: a spot in the first bin is reached in at least
# one hand in ten, in the last fewer than one hand in a hundred million.
REACH_FLOORS = (1e-1, 1e-2, 1e-3, 1e-4, 1e-5, 1e-6, 1e-7, 1e-8, 0.0)

def stage_of(node) -> str:
    """Which of the three stages a decision node belongs to, by what it offers."""
    if node.level == 2:
        return "round 2"
    if node.actions and node.actions[0] in DRAW_ACTIONS:
        return "draw"
    return "round 1"

def reach_profile(strategy: Mapping, *, game=None) -> dict:
    """Every spot's share of the exploitability, binned by how often the spot is reached.

    `gains_by_infoset` hands back, per seat and per decision node, each table
    infoset's one-step gain (what a best responder takes there, chips per
    hand) and its frequency (the probability per hand that the seat sits
    there when both seats play the strategy). A spot's share of the
    exploitability is half its gain, since exploitability averages the two
    seats' gains, so the shares of every spot sum to the number the race
    graded. The spots are binned by frequency at the `REACH_FLOORS`, and
    within each bin by stage, so the question "where does the exploitability
    sit, in the spots play reaches every few hands or in the ones it reaches
    once in a million?" is one row of the result.

    `check` carries each seat's `best_response_value − expected_value` from
    two further walks: the gains must sum to it exactly, and a reader of the
    file can see that they do.
    """
    game = game or minidrawmaha_game(POT_LIMIT_26)
    bins = [
        {"floor": floor, "ceiling": None if i == 0 else REACH_FLOORS[i - 1],
         "infosets": 0, "exploitability": 0.0, "frequency": 0.0,
         "stages": {stage: {"infosets": 0, "exploitability": 0.0} for stage in STAGES}}
        for i, floor in enumerate(REACH_FLOORS)
    ]
    stages = {stage: {"infosets": 0, "exploitability": 0.0, "frequency": 0.0} for stage in STAGES}
    gains = [0.0, 0.0]
    infosets = 0
    for seat in (0, 1):
        per_node = gains_by_infoset(strategy, responder=seat, game=game)
        for node in game.decisions:
            if node.player != seat:
                continue
            gain, frequency = per_node[node.index]
            gains[seat] += float(gain.sum())
            share = gain / 2.0
            stage = stage_of(node)
            # np.digitize over descending floors: bin i holds floor_i <= f < floor_{i-1}
            index = np.searchsorted(-np.asarray(REACH_FLOORS), -frequency, side="right") - 1
            index = np.clip(index, 0, len(REACH_FLOORS) - 1)
            for i, row in enumerate(bins):
                chosen = index == i
                if not chosen.any():
                    continue
                count = int(chosen.sum())
                row["infosets"] += count
                row["exploitability"] += float(share[chosen].sum())
                row["frequency"] += float(frequency[chosen].sum())
                row["stages"][stage]["infosets"] += count
                row["stages"][stage]["exploitability"] += float(share[chosen].sum())
            stages[stage]["infosets"] += len(gain)
            stages[stage]["exploitability"] += float(share.sum())
            stages[stage]["frequency"] += float(frequency.sum())
            infosets += len(gain)
    check = [
        best_response_value(strategy, responder=seat, game=game) - expected_value(strategy, game=game)[seat]
        for seat in (0, 1)
    ]
    return {
        "exploitability": (gains[0] + gains[1]) / 2.0,
        "gain": gains,
        "check": {"best_response_minus_value": check},
        "infosets": infosets,
        "bins": bins,
        "stages": stages,
    }

def reach_main(argv: list[str] | None = None) -> None:
    """Bin a released strategy's exploitability by reach and write the JSON and its figure.

        uv run minidraw-exploit-by-reach --release tabular        # figures/rung3/exploit_by_reach.json
        uv run minidraw-exploit-by-reach --release deep-exact     # figures/rung4/exploit_by_reach_deep-exact.json
        uv run minidraw-exploit-by-reach --release deep-pi        # figures/rung4/exploit_by_reach_deep-pi.json
        uv run minidraw-exploit-by-reach --release tabular --by-line   # figures/rung3/exploit_by_line.json

    Steps:
      1. Fetch the release asset by digest (`range_export.RELEASES`) or take `--strategy`.
      2. `reach_profile` it: four walks of the whole game, about five minutes.
         With `--by-line`, `gains_by_row` and `line_profile` instead: two walks,
         the gains split by the 141 betting lines the targeting arms rank.
      3. Write `--out` (default by release and mode) and the bar figure beside it.
    `--replot FILE.json` redraws the figure beside an existing JSON without the walk.
    """
    from drawmaha_solver.minidrawmaha.answer.range_export import RELEASES

    parser = argparse.ArgumentParser(description="Where a strategy's exploitability lives, by how often each spot is reached")
    parser.add_argument("--release", choices=sorted(RELEASES), default="tabular")
    parser.add_argument("--strategy", type=Path, help="a frozen strategy .npz instead of the release")
    parser.add_argument("--out", type=Path, help="the JSON to write; the figure lands beside it")
    parser.add_argument("--replot", type=Path, help="redraw the figure beside this JSON and stop; no walk")
    parser.add_argument("--by-line", action="store_true", help="split by betting line instead of by reach")
    args = parser.parse_args(argv)
    draw = fig_by_line if args.by_line else fig_reach
    if args.replot is not None:
        draw(json.loads(args.replot.read_text()), args.replot.with_suffix(".png"))
        print(f"redrew {args.replot.with_suffix('.png').resolve()}")
        return
    release = RELEASES[args.release]
    if args.out is None:
        name = "exploit_by_line" if args.by_line else "exploit_by_reach"
        args.out = FIGURES / f"{name}.json" if args.release == "tabular" else RUNG4 / f"{name}_{args.release}.json"
    path = args.strategy or fetch_strategy(url=release.url, sha256=release.sha256)
    strategy = load_strategy(path)
    if args.by_line:
        print(f"splitting {args.release} by betting line...", flush=True)
        profile = line_profile(*gains_by_row(strategy))
    else:
        print(f"binning {args.release} by reach...", flush=True)
        profile = reach_profile(strategy)
    profile = {"release": args.release, "strategy": asdict(strategy.info) | {"sha256": sha256_of(path)}, **profile}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(profile, indent=2) + "\n")
    draw(profile, args.out.with_suffix(".png"))
    print(f"wrote {args.out.resolve()}")
    (print_by_line if args.by_line else print_reach)(profile)

def _reach_label(row: Mapping) -> str:
    if row["ceiling"] is None:
        return f"≥ 1 in {1 / row['floor']:,.0f} hands"
    if row["floor"] == 0.0:
        return f"< 1 in {1 / row['ceiling']:,.0f} hands"
    return f"1 in {1 / row['ceiling']:,.0f} to {1 / row['floor']:,.0f}"

def per_visit(row: Mapping) -> float:
    """What a spot in the bin leaks each time it is reached: its exploitability over its frequency, chips per visit."""
    return row["exploitability"] / row["frequency"] if row["frequency"] > 0 else 0.0

def fig_reach(profile: Mapping, out: Path) -> None:
    """Share of the exploitability and of the infosets per reach bin, with the leak per visit beside each row.

    The title reads the per-visit leak off the commonest and the rarest
    populated bins: how much worse a row gets as the sampler sees it less.
    """
    rows = [row for row in profile["bins"] if row["infosets"] and row["frequency"] > 0]
    total = profile["exploitability"]
    labels = [_reach_label(row) for row in rows]
    expl = [100 * row["exploitability"] / total for row in rows]
    count = [100 * row["infosets"] / profile["infosets"] for row in rows]
    leak = [100 * per_visit(row) for row in rows]  # chips per hundred visits
    fig, ax = new_axes(
        f"A spot reached {_reach_label(rows[-1]).lower()} leaks {leak[-1] / leak[0]:,.0f}× more per visit\n"
        f"than one reached {_reach_label(rows[0]).lower()}: {leak[-1]:.1f} against {leak[0]:.1f} chips per hundred visits",
        figsize=(8.6, 4.8),
    )
    y = np.arange(len(rows))
    ax.barh(y - 0.2, expl, height=0.38, color=CATEGORICAL[0], label="share of exploitability")
    ax.barh(y + 0.2, count, height=0.38, color=BASELINE, label="share of infosets")
    for yy, (e, c, k) in enumerate(zip(expl, count, leak)):
        ax.text(e + 0.6, yy - 0.2, f"{e:.1f}%", va="center", color=SECONDARY, fontsize=8)
        ax.text(c + 0.6, yy + 0.2, f"{c:.1f}%", va="center", color=MUTED, fontsize=8)
        ax.text(1.005, 1 - (yy + 0.5) / len(rows), f"{k:.1f} per 100 visits", transform=ax.transAxes,
                va="center", color=SECONDARY, fontsize=8)
    ax.set_yticks(y, labels)
    ax.invert_yaxis()
    ax.set_xlim(0, max(max(expl), max(count)) * 1.18)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=BASELINE, linewidth=0.5)
    ax.set_xlabel("percent · rows are how often the spot comes up when the strategy plays itself; "
                  "right: chips the spot leaks each time it is reached", color=MUTED, fontsize=9)
    legend(ax, loc="upper right")
    save(fig, out)

def print_reach(profile: Mapping) -> None:
    print(f"\n{profile['release']}: exploitability {profile['exploitability']:.6f} "
          f"(gains {profile['gain'][0]:.6f} + {profile['gain'][1]:.6f}) / 2; "
          f"check {profile['check']['best_response_minus_value']}")
    for row in profile["bins"]:
        if row["infosets"]:
            print(f"  {_reach_label(row):>34}  {row['infosets']:>9,} infosets  "
                  f"{100 * row['exploitability'] / profile['exploitability']:5.1f}% of exploitability  "
                  f"{100 * per_visit(row):7.2f} chips per 100 visits")

# ---------------------------------------------------------------------------
# The leak by betting line, in the trainer's groups
# ---------------------------------------------------------------------------

# How many of the leakiest lines the figure draws; the JSON keeps all 141.
TOP_LINES = 20

def gains_by_row(strategy: Mapping, *, game=None) -> tuple[np.ndarray, np.ndarray]:
    """Every table row's one-step gain and play frequency, both seats: two `gains_by_infoset` walks, on the table's rows.

    Each row carries its own seat's numbers (the seat that acts there), so
    the two seats' arrays add without overlap. The targeting refresher
    (`scripts/deepcfr/targeting_refresh.py`) hands exactly these two arrays
    to the trainer's `targeting.target_set`; the leak-by-line figure sums them
    by the same groups.
    """
    game = game or minidrawmaha_game(POT_LIMIT_26)
    gain, frequency = np.zeros(n_rows()), np.zeros(n_rows())
    for seat in (0, 1):
        g, f = scatter_by_row(gains_by_infoset(strategy, responder=seat, game=game), game, seat=seat)
        gain += g
        frequency += f
    return gain, frequency

def scatter_by_row(per_node: Mapping[int, tuple[np.ndarray, np.ndarray]], game, *, seat: int) -> tuple[np.ndarray, np.ndarray]:
    """`gains_by_infoset`'s per-node arrays laid onto the whole-game table's rows; zero on the other seat's rows.

    The grader keys its output by its own node index and lists a node's keys
    in `private_keys` order; the table lays a public point's keys out in the
    same order from the point's first row. So a node's array lands, whole, at
    the rows of the public point with the same signature — board cards out,
    draws and betting — which is how `PackedTable` names a point too.
    """
    offsets = row_offsets()
    point_of = {
        (point.board_cards, point.draws, point.betting): p
        for p, point in enumerate(public_decision_points(POT_LIMIT_26))
    }
    gain, frequency = np.zeros(n_rows()), np.zeros(n_rows())
    for node in game.decisions:
        if node.player != seat:
            continue
        draws, betting = node.public
        p = point_of[(node.level, draws, betting)]
        span = slice(offsets[p], offsets[p + 1])
        g, f = per_node[node.index]
        if len(g) != offsets[p + 1] - offsets[p] or len(f) != len(g):
            raise ValueError(
                f"node {node.index} reports {len(g):,} keys where public point {p} has "
                f"{offsets[p + 1] - offsets[p]:,} rows"
            )
        gain[span] = g
        frequency[span] = f
    return gain, frequency

def _betting(line: Sequence[Action]) -> str:
    """A betting line in letters: X check, B bet, C call, R raise, F fold; "open" before anyone acts."""
    out, owed = [], False
    for action in line:
        if action is Action.POT:
            out.append("R" if owed else "B")
            owed = True
        elif action is Action.CHECK_CALL:
            out.append("C" if owed else "X")
            owed = False
        else:
            out.append("F")
    return "-".join(out) if out else "open"

def _point_stage(point: PublicPoint) -> str:
    if point.board_cards == 2:
        return "round 2"
    return "draw" if point.is_draw_decision else "round 1"

def line_label(point: PublicPoint) -> str:
    """A public point as a reader names it: the stage's own betting, what came before, and who acts.

    "R1 X → P1" is P1 facing a check in round 1; "draw | R1 B-C, 1 drawn → P1"
    is P1 drawing after a bet and a call and P0's one-card draw; "R2 X-B | R1
    X-X, draws 0-1 → P0" is P0 facing a round-2 bet after a checked round 1,
    P0 standing pat and P1 drawing one.
    """
    first = _betting(point.betting[0])
    stage = _point_stage(point)
    if stage == "round 1":
        return f"R1 {first} → P{point.player}"
    if stage == "draw":
        drawn = f", {point.draws[0].count} drawn" if point.draws else ""
        return f"draw | R1 {first}{drawn} → P{point.player}"
    draws = "-".join(str(signal.count) for signal in point.draws)
    return f"R2 {_betting(point.betting[1])} | R1 {first}, draws {draws} → P{point.player}"

def line_profile(gain: np.ndarray, frequency: np.ndarray) -> dict:
    """The exploitability split by the 141 betting lines, each with its count of line × hand classes.

    A line is a public point, the trainer's `line` group; its classes are the
    `line_class` groups (inner × outer category) its rows fall in. A line's
    share of the exploitability is half its gains, as in `reach_profile`, so
    the lines sum to the graded number. `reached` counts rows with positive
    play frequency, the targeting score's denominator.
    """
    offsets = row_offsets()
    lines = []
    classes_total = 0
    for p, point in enumerate(public_decision_points(POT_LIMIT_26)):
        span = slice(offsets[p], offsets[p + 1])
        classes = int(np.unique(groups("line_class", point.player)[span]).size)
        classes_total += classes
        lines.append({
            "point": p,
            "seat": point.player,
            "stage": _point_stage(point),
            "line": line_label(point),
            "infosets": int(offsets[p + 1] - offsets[p]),
            "reached": int((frequency[span] > 0).sum()),
            "exploitability": float(gain[span].sum()) / 2.0,
            "frequency": float(frequency[span].sum()),
            "classes": classes,
        })
    return {
        "exploitability": float(gain.sum()) / 2.0,
        "gain": [float(gain[groups("line", seat) >= 0].sum()) for seat in (0, 1)],
        "infosets": n_rows(),
        "reached": int((frequency > 0).sum()),
        "groups": {"line": len(lines), "line_class": classes_total},
        "lines": lines,
    }

def _leakiest(profile: Mapping) -> list[Mapping]:
    return sorted(profile["lines"], key=lambda line: -line["exploitability"])[:TOP_LINES]

def fig_by_line(profile: Mapping, out: Path) -> None:
    """The leakiest lines' shares of the exploitability and of the reached infosets, one pair of bars a line.

    The title reads off the data how much of the whole the top lines hold and
    on how small a share of the rows: how much aim a betting line alone buys.
    """
    top = _leakiest(profile)
    total, reached = profile["exploitability"], profile["reached"]
    expl = [100 * line["exploitability"] / total for line in top]
    count = [100 * line["reached"] / reached for line in top]
    fig, ax = new_axes(
        f"The {len(top)} leakiest of {profile['groups']['line']} betting lines hold {sum(expl):.0f}% of the "
        f"exploitability on {sum(count):.1f}% of the reached infosets;\n"
        f"the leakiest, {top[0]['line']}, holds {expl[0]:.1f}% on {count[0]:.2f}%",
        figsize=(9.0, 7.6),
    )
    y = np.arange(len(top))
    ax.barh(y - 0.2, expl, height=0.38, color=CATEGORICAL[0], label="share of exploitability")
    ax.barh(y + 0.2, count, height=0.38, color=BASELINE, label="share of reached infosets")
    for yy, (e, c) in enumerate(zip(expl, count)):
        ax.text(e + 0.15, yy - 0.2, f"{e:.1f}%", va="center", color=SECONDARY, fontsize=7)
        ax.text(c + 0.15, yy + 0.2, f"{c:.1f}%" if c >= 0.1 else f"{c:.2f}%", va="center", color=MUTED, fontsize=7)
    ax.set_yticks(y, [line["line"] for line in top], fontsize=8)
    ax.invert_yaxis()
    ax.set_xlim(0, max(max(expl), max(count)) * 1.15)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=BASELINE, linewidth=0.5)
    ax.set_xlabel("percent · a line is a public point (betting and draws) with the seat to act; "
                  "X check, B bet, C call, R raise, F fold", color=MUTED, fontsize=9)
    legend(ax, loc="lower right")
    save(fig, out)

def print_by_line(profile: Mapping) -> None:
    print(f"\n{profile['release']}: exploitability {profile['exploitability']:.6f} over "
          f"{profile['groups']['line']} lines and {profile['groups']['line_class']:,} line × hand classes")
    for line in _leakiest(profile)[:10]:
        print(f"  {line['line']:>40}  {100 * line['exploitability'] / profile['exploitability']:5.1f}% "
              f"of exploitability  {line['reached']:>9,} reached infosets  {line['classes']:>3} classes")

# ---------------------------------------------------------------------------
# Rung 4: the price of the net at equal hands
# ---------------------------------------------------------------------------

def deep_main(argv: list[str] | None = None) -> None:
    """Draw the price figure and write rung 4's answer sheet from the two committed grade files.

    Steps:
      1. Read rung 4's grades (`--grades`), rung 3's (`--rung3`) and, if the
         file exists, the net-size sweep (`--sweep`).
      2. Build the sheet, which refuses a grades file of two runs, BEFORE
         anything is written: a refusal must leave the committed figure as
         it was, not a figure that disagrees with the sheet.
      3. Draw `price.png` into `--out`, write `answer_sheet.json` beside it,
         and print the price table.
    """
    parser = argparse.ArgumentParser(description="Rung-4 analysis: the price of the net at equal hands")
    parser.add_argument("--grades", type=Path, default=DEEP_GRADES)
    parser.add_argument("--rung3", type=Path, default=GRADES, help="rung 3's grades.json")
    parser.add_argument("--sweep", type=Path, default=RUNG4 / "sweep.json")
    parser.add_argument("--out", type=Path, default=RUNG4)
    args = parser.parse_args(argv)

    # Step 1: the inputs
    rung3 = json.loads(args.rung3.read_text())
    rung4 = json.loads(args.grades.read_text())
    sweep = json.loads(args.sweep.read_text()) if args.sweep.exists() else None

    # Step 2: the sheet, as the check
    sheet = deep_answer_sheet(rung3, rung4, sweep=sweep)

    # Step 3: the figure and the files
    fig_price(rung3, rung4, args.out / "price.png")
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "answer_sheet.json").write_text(json.dumps(sheet, indent=2) + "\n")
    print(f"wrote {(args.out / 'answer_sheet.json').resolve()}")
    print_deep_summary(sheet)

def deep_key(t: int, column: str) -> str:
    """The `grades.json` key of one graded object at grid mark t: `deep/<t>/<column>`.

    Five digits, the width of `train.mark_name`, so the keys sort in
    training order; an object outside `DEEP_COLUMNS` is refused by name.
    """
    if column not in DEEP_COLUMNS:
        raise ValueError(f"{column!r} is not one of rung 4's graded objects {DEEP_COLUMNS}")
    return f"{DEEP}/{int(t):05d}/{column}"

@dataclass(frozen=True, slots=True)
class _Mark:
    """One graded object of one grid mark, its key parsed and checked."""

    iteration: int
    column: str
    grade: Grade

def _marks(grades: Mapping[str, Grade]) -> Iterator[_Mark]:
    """Every entry of rung 4's file, refusing any key that is not `deep/<t>/<column>`."""
    for key, value in grades.items():
        parts = key.split("/")
        if len(parts) != 3 or parts[0] != DEEP or not parts[1].isdigit() or parts[2] not in DEEP_COLUMNS:
            raise ValueError(
                f"{key!r} is not a rung-4 key; expected {DEEP}/<iteration>/<{'|'.join(DEEP_COLUMNS)}>"
            )
        yield _Mark(iteration=int(parts[1]), column=parts[2], grade=value)

def deep_series(grades: Mapping[str, Grade], column: str) -> list[tuple[int, float]]:
    """(hands per seat, exploitability) for one graded object, in training order."""
    return sorted(
        (int(mark.grade["hands_per_seat"]), float(mark.grade["exploitability"]))
        for mark in _marks(grades)
        if mark.column == column
    )

def price_table(rung3: Mapping[str, Grade], rung4: Mapping[str, Grade]) -> list[dict]:
    """One row per grid mark: each object's grade, LCFR's at the same hands, and the ratios.

    Equal hands is the spec's comparison: a Deep CFR mark at t · K hands
    per seat is set against LCFR's linear average at the lockstep iteration
    that sampled as many, `hands / workers`. That division assumes what
    rung 3's lockstep is (`solver/lockstep.py`): every iteration, each of
    the W workers walks exactly one hand per seat, so a checkpoint at
    iteration n has sampled n · W hands per seat; `_workers` reads W off the
    grades and the figures' hand counts are built on it. Hands, not wall
    clock or compute, because a net iteration costs far more than a table
    update and the spec asks what the net gives up per hand seen. A mark
    with no LCFR grade at its hands is refused by name rather than matched
    to a neighbour.
    """
    workers = _workers(rung3)
    by_iteration: dict[int, dict[str, Grade]] = {}
    for mark in _marks(rung4):
        by_iteration.setdefault(mark.iteration, {})[mark.column] = mark.grade
    rows = []
    for t in sorted(by_iteration):
        objects = by_iteration[t]
        missing = [column for column in DEEP_COLUMNS if column not in objects]
        if missing:
            raise ValueError(f"mark {t} is graded without {missing}; every mark carries all of {DEEP_COLUMNS}")
        hands = {int(objects[column]["hands_per_seat"]) for column in DEEP_COLUMNS}
        if len(hands) != 1:
            raise ValueError(f"mark {t}'s objects disagree on hands per seat: {sorted(hands)}")
        hands = hands.pop()
        key = grade_key("lcfr", hands // workers, PRIMARY_AVERAGE)
        if hands % workers or key not in rung3:
            raise ValueError(
                f"rung 3 has no LCFR grade at {hands:,} hands per seat ({key}) to price mark {t} against"
            )
        lcfr = float(rung3[key]["exploitability"])
        graded = {column: float(objects[column]["exploitability"]) for column in DEEP_COLUMNS}
        rows.append({
            "iteration": t,
            "hands_per_seat": hands,
            "lcfr": lcfr,
            **graded,
            "price": {column: value / lcfr for column, value in graded.items()},
            "wall_clock_s": float(objects["exact"]["wall_clock_s"]),
        })
    return rows

def fig_price(rung3: Mapping[str, Grade], rung4: Mapping[str, Grade], out: Path) -> None:
    """Exploitability against hands for LCFR and the three Deep CFR objects, and below it the ratio.

    Both panels share the hands axis. The upper one is the race figure's
    frame — log–log, the uniform line dashed — with LCFR's linear average
    and the three objects; the lower one is each object's grade divided by
    LCFR's at the same hands, a line at 1 marking "as good as the table".
    The title reads the three ratios off the last mark. Refuses grades
    without the uniform reference line, as `fig_race` does.
    """
    if UNIFORM_RANDOM not in rung3:
        raise ValueError(f"no {UNIFORM_RANDOM!r} line to draw the price against")
    table = price_table(rung3, rung4)
    last = table[-1]
    title = (
        f"Deep CFR ÷ LCFR at {_in_millions(last['hands_per_seat'])} hands: "
        + ", ".join(
            f"{_SHORT[column]} {last['price'][column]:.2f}" for column in DEEP_COLUMNS
        )
    )
    fig, ax = new_axes(title, figsize=(8.5, 7.5))
    below = _panel_below(fig, ax)
    hands, lcfr = zip(*series(rung3, "lcfr"))
    ax.plot(hands, np.array(lcfr) * 100, color=RULES["lcfr"].colour, linewidth=1.8,
            marker="o", markersize=3.5, label="LCFR, linear average (rung 3)")
    for column, line in DEEP_LINES.items():
        hands, value = zip(*deep_series(rung4, column))
        ax.plot(hands, np.array(value) * 100, color=line.colour, linestyle=line.linestyle,
                linewidth=1.8, marker="o", markersize=3.5, label=line.label)
        below.plot([row["hands_per_seat"] for row in table], [row["price"][column] for row in table],
                   color=line.colour, linestyle=line.linestyle, linewidth=1.8, marker="o", markersize=3.5)
    ax.axhline(rung3[UNIFORM_RANDOM]["exploitability"] * 100, color=BASELINE,
               linewidth=1.2, linestyle="--", label="uniform random play")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_ylabel("exploitability (chips per 100 hands, ante 1)", color=MUTED, fontsize=9)
    ax.tick_params(labelbottom=False)
    legend(ax, loc="lower left")
    below.axhline(1.0, color=BASELINE, linewidth=1.2, linestyle="--")
    below.set_xscale("log")
    below.set_yscale("log")
    # A ratio reads as 0.2 or 3, not as 2 × 10⁻¹; minor ticks too, since a
    # log axis spanning under a decade is labelled by them.
    below.yaxis.set_major_formatter(FormatStrFormatter("%g"))
    below.yaxis.set_minor_formatter(FormatStrFormatter("%g"))
    below.set_xlabel("hands sampled per seat (equal for both solvers at each mark)", color=MUTED, fontsize=9)
    below.set_ylabel("Deep CFR ÷ LCFR", color=MUTED, fontsize=9)
    save(fig, out)

# The objects as the figure title names them.
_SHORT = {"exact": "exact average", "pi": "Π", "current": "current iterate"}

def _panel_below(fig, ax):
    """Shrink `ax` to the upper part of its figure and return a second axes beneath it, styled alike."""
    box = ax.get_position()
    gap = 0.04 * box.height
    ax.set_position([box.x0, box.y0 + 0.36 * box.height + gap, box.width, 0.64 * box.height - gap])
    below = fig.add_axes([box.x0, box.y0, box.width, 0.36 * box.height], sharex=ax)
    below.set_facecolor(ax.get_facecolor())
    below.grid(axis="y", color=GRID_COLOUR, linewidth=0.8)
    below.set_axisbelow(True)
    for side in ("top", "right"):
        below.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        below.spines[side].set_color(BASELINE)
    below.tick_params(colors=MUTED, labelsize=8.5)
    return below

def deep_answer_sheet(
    rung3: Mapping[str, Grade], rung4: Mapping[str, Grade], *, sweep: Mapping | None = None
) -> dict:
    """Every number rung 4's README quotes, as plain JSON.

    `marks` is the price table; `headline` its last row; `run` the config
    every graded entry carries (refused if they disagree); `sweep` the
    net-size sweep's sheet when there is one, else None.
    """
    table = price_table(rung3, rung4)
    configs = {json.dumps(mark.grade["config"], sort_keys=True) for mark in _marks(rung4)}
    if len(configs) != 1:
        raise ValueError(f"the graded marks come from {len(configs)} different runs; one file holds one run")
    return {
        "question": "exploitability of Deep CFR's average ÷ LCFR's linear average, at equal hands per seat",
        "headline": table[-1],
        "marks": table,
        "run": json.loads(configs.pop()),
        "uniform_random": rung3[UNIFORM_RANDOM]["exploitability"],
        "sweep": None if sweep is None else dict(sweep),
    }

def print_deep_summary(sheet: dict) -> None:
    """The price table, for the terminal."""
    run = sheet["run"]
    print(f"\nrung 4: Deep CFR, {run['width']} × {run['depth']}, K = {run['walks']:,} walks per seat "
          f"per iteration, seed {run['seed']}; LCFR from rung 3\n")
    print(f"  {'hands':>7} {'LCFR':>7} {'exact':>7} {'Π':>7} {'current':>8}   "
          f"{'exact÷':>7} {'Π÷':>7} {'curr÷':>7}   {'train h':>7}")
    for row in sheet["marks"]:
        price = row["price"]
        print(f"  {_in_millions(row['hands_per_seat']):>7} {row['lcfr']:7.3f} {row['exact']:7.3f} "
              f"{row['pi']:7.3f} {row['current']:8.3f}   {price['exact']:7.2f} {price['pi']:7.2f} "
              f"{price['current']:7.2f}   {row['wall_clock_s'] / 3600:7.2f}")
    if sheet["sweep"] is not None:
        print(f"\n  net-size sweep at {sheet['sweep']['iterations']} iterations: winner {sheet['sweep']['winner']}")

if __name__ == "__main__":
    main()
