"""The Sampling area: which information sets a sampled iteration updates, and how many per play-out.

Two experiments on mini-drawmaha add sampled play-outs to external-sampling
MCCFR after each iteration's traversals, importance-weighted so the expected
accumulated regret is plain sampling's. `targeted` spends them on single
information sets where the average strategy loses most to a best response;
`pcs` spends them on public states, where one play-out updates every hand
the player could hold (Johanson et al.'s public chance sampling). The area
argues one contrast: lowering the variance of the regret estimate at chosen
information sets changed nothing, and updating more information sets per
play-out cut exploitability by three quarters at equal hands, at a wall-time
cost that cancels it.

Every number is read here from the grade files
`scripts/deepcfr/targeting_experiment.py` wrote, one per run and keyed
`deep/<t>/<column>`, under `figures/rung4/targeting/` (six arms × three
seeds), `figures/rung4/pcs/` (plain sampling and PCS, three seeds each); from
the per-information-set variance measurements `targeting_variance.py` wrote
beside the first; and from the two comparison files `targeting_analysis.py`
wrote, which alone hold the readings at equal training time.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import replace
from statistics import fmean

from .papers import PUBLIC_CHANCE_SAMPLING
from .schema import ROOT, Area, Axis, Experiment, Figure, Series, Stat, load

TARGETING = "figures/rung4/targeting"
PCS = "figures/rung4/pcs"
TARGETING_SUMMARY = f"{TARGETING}/verdict-table.json"
PCS_SUMMARY = "figures/rung4/pcs-verdict/verdict-table.json"

ROUNDS = ("round 1", "draw", "round 2")
# The targeting arms as a reader meets them: the file's arm name → the group it ranks.
ARM_LABELS = {
    "random": "control",
    "infoset": "information set",
    "line": "betting line",
    "line_class": "line × hand class",
    "line_r2": "line, round 2 only",
}
PLAIN = "plain sampling"
EXPLOITABILITY = "exploitability, chips per hand (lower is better ↓)"

Run = list[dict]

# ---------------------------------------------------------------------------
# Reading the grade files
# ---------------------------------------------------------------------------


def _run_files(directory: str, arm: str) -> tuple[str, ...]:
    """The grade files of one arm, one per seed, in seed order.

    In: a results directory from the repo root and the arm's name in the
    file names (`table-<arm>-s<seed>.json`). Out: their paths from the repo
    root, which a figure lists under `sources` and `_arm` loads.
    """
    found = (ROOT / directory).glob(f"table-{arm}-s*.json")
    return tuple(sorted(path.relative_to(ROOT).as_posix() for path in found))


def _marks(rel: str) -> Run:
    """One run's graded marks in training order.

    In: a grade file's path. Out: its `deep/<t>/exact` entries, the exact
    best-response grade of the average strategy at each mark with the hands,
    the training seconds and the play-out counts beside it, sorted by hands.
    """
    exact = (entry for key, entry in load(rel).items() if key.endswith("/exact"))
    return sorted(exact, key=lambda entry: entry["hands_per_seat"])


def _arm(directory: str, arm: str) -> list[Run]:
    """Every seed's run of one arm: `_marks` of each of its grade files, in seed order."""
    return [_marks(rel) for rel in _run_files(directory, arm)]


def _files(directory: str, *arms: str) -> tuple[str, ...]:
    """The grade files of several arms, arm by arm: what a figure drawn from those arms lists under `sources`."""
    return tuple(rel for arm in arms for rel in _run_files(directory, arm))


def _final(runs: list[Run]) -> list[dict]:
    """Each seed's last graded mark, the 2M-hand grade every comparison is read at."""
    return [marks[-1] for marks in runs]


def _exploitability(runs: list[Run]) -> float:
    """The seeds' mean exploitability at the last mark, in chips per hand."""
    return fmean(entry["exploitability"] for entry in _final(runs))


def _seconds(runs: list[Run]) -> float:
    """The seeds' mean training seconds through the last mark: traversals, play-outs and their ranking."""
    return fmean(entry["wall_clock_s"] for entry in _final(runs))


def _hands_of(entry: dict) -> float:
    """A mark's x value on a hands axis: hands sampled per seat by the traversals."""
    return entry["hands_per_seat"]


def _minutes_of(entry: dict) -> float:
    """A mark's x value on a training-time axis: minutes of training through the mark."""
    return entry["wall_clock_s"] / 60


def _paired_gain(runs: list[Run], reference: list[Run]) -> tuple[float, int]:
    """How far an arm ends under its reference, seed against the same seed.

    In: two arms' runs in seed order. Out: the mean over seeds of
    (reference − arm) / reference at the last mark, and in how many seeds
    the arm is lower. Seeds share their traversals, so the pair is the unit.
    """
    pairs = [(a["exploitability"], b["exploitability"]) for a, b in zip(_final(runs), _final(reference), strict=True)]
    return fmean((b - a) / b for a, b in pairs), sum(a < b for a, b in pairs)


def _widest(*bands: tuple) -> float:
    """The largest spread between seeds over some bands: max of (high − low) / low over their `(x, low, high)` marks."""
    return max((high - low) / low for band in bands for _, low, high in band)


def _curve(runs: list[Run], x: Callable[[dict], float]) -> tuple[tuple, tuple]:
    """An arm's training curve as a line and its seed range.

    In: the seeds' runs and `x`, a mark entry → its x value (hands, or
    minutes of training). Out: `(x, mean exploitability)` per mark and
    `(x, lowest seed, highest seed)` per mark, x the seeds' mean there.
    """
    points, band = [], []
    for entries in zip(*runs, strict=True):
        at = fmean(x(entry) for entry in entries)
        values = [entry["exploitability"] for entry in entries]
        points.append((at, fmean(values)))
        band.append((at, min(values), max(values)))
    return tuple(points), tuple(band)


def _by_round(runs: list[Run]) -> dict[str, float]:
    """Exploitability at the last mark split by betting round, mean of the seeds.

    Out: round → chips per hand a best response gains at that round's
    information sets; the three sum to the arm's exploitability.
    """
    return {name: fmean(entry["leak"]["by_stage"][name] for entry in _final(runs)) for name in ROUNDS}


def _hands_to_reach(points: tuple, level: float) -> float:
    """The hands at which a falling curve reaches `level`, straight in log-log between marks.

    In: `(hands, exploitability)` per mark and a level the curve crosses.
    Out: the interpolated hand count, which sets the cost multiple at which
    a slower sampler breaks even with the one whose level this is.
    """
    for (h0, e0), (h1, e1) in zip(points, points[1:]):
        if e0 >= level >= e1:
            share = (math.log(e0) - math.log(level)) / (math.log(e0) - math.log(e1))
            return math.exp(math.log(h0) + share * (math.log(h1) - math.log(h0)))
    raise ValueError(f"research map: sampling: the curve never crosses {level}")


def _late_drop(points: tuple) -> float:
    """The share of its exploitability a curve sheds over its last interval, between the last two marks."""
    return 1 - points[-1][1] / points[-2][1]


def _require_same(what: str, here: float, there: float) -> None:
    """Refuse a comparison file that describes other runs than the grade files beside it."""
    if not math.isclose(here, there, rel_tol=1e-9):
        raise ValueError(f"research map: sampling: {what} reads {here} from the grade files and {there} from the comparison file")


# ---------------------------------------------------------------------------
# Printing a number
# ---------------------------------------------------------------------------


def _hands(n: float) -> str:
    """A hand count as the page prints it: 2000000 → '2M', 200000 → '200,000'."""
    return f"{n / 1e6:g}M" if n >= 1e6 else f"{n:,.0f}"


def _fold(x: float) -> str:
    """A ratio at two significant figures with its sign: 3.31 → '3.3×', 2733 → '2,700×'."""
    rounded = round(x, 1 - math.floor(math.log10(abs(x))))
    return f"{rounded:,.0f}×" if rounded >= 10 else f"{rounded:.1f}×"


def _pct(x: float, digits: int = 0) -> str:
    """A share as a percentage: 0.774 → '77%'."""
    return f"{100 * x:.{digits}f}%"


# ---------------------------------------------------------------------------
# Exploitability-targeted sampling
# ---------------------------------------------------------------------------


def _variance(arm: str) -> dict:
    """The variance measurement of one targeting arm: `targeting_variance.py`'s record at the last mark of seed 0."""
    return load(f"{TARGETING}/variance-table-{arm}-s0.json")


def _reduction(record: dict) -> dict[str, float]:
    """How much quieter one range play-out is than the traversal samples it replaces, by betting round.

    In: an arm's variance record. Out: round → the inverse of the median of
    σ_b² ÷ (σ_w² ÷ (K · p)) over the measured information sets: σ_b² one
    play-out's variance, σ_w² one traversal sample's, K · p how many of
    those an iteration brings. Rounds the arm never targeted are left out.
    """
    measured = {name: record["by_stage"][name] for name in ROUNDS if record["by_stage"][name]["n"]}
    return {name: 1 / stage["median_ratio"] for name, stage in measured.items()}


def _largest_shift(rounds: dict[str, dict[str, float]], reference: str) -> float:
    """The largest relative change of any betting round's exploitability under any arm, against the reference arm."""
    base = rounds[reference]
    return max(abs(by_round[name] / base[name] - 1) for arm, by_round in rounds.items() if arm != reference for name in ROUNDS)


def targeted() -> Experiment:
    """The targeted-sampling experiment: variance fell at the targeted information sets and exploitability did not."""
    summary = load(TARGETING_SUMMARY)
    plain = _arm(TARGETING, "none")
    arms = {arm: _arm(TARGETING, arm) for arm in ARM_LABELS}
    seeds = len(plain)
    last = _final(plain)[0]
    hands = _hands(last["hands_per_seat"])
    spec = _final(arms["line"])[0]["config"]
    walks, budget, refresh = spec["walks"], spec["target"]["budget"], spec["target"]["refresh"]

    gains = {arm: _paired_gain(runs, plain) for arm, runs in arms.items()}
    best = max((arm for arm in arms if arm != "random"), key=lambda arm: gains[arm][0])
    best_gain, best_lower = gains[best]
    _require_same("the best arm's gain", best_gain, summary["arms"][best]["vs_none"]["mean_gain"])
    at_equal_time = summary["arms"][best]["equal_clock"]
    time_share = summary["arms"][best]["cost"]["share"]
    time_multiple = _seconds(arms[best]) / _seconds(plain)

    record = _variance("line")
    line_var, class_var, control_var = _reduction(record), _reduction(_variance("line_class")), _reduction(_variance("random"))
    best_var, round2_var = _reduction(_variance(best)), _reduction(_variance("line_r2"))
    rounds = {arm: _by_round(runs) for arm, runs in {"none": plain, **arms}.items()}
    shift = _largest_shift(rounds, "none")

    round2_sets = sum(line["infosets"] for line in last["leak"]["lines"] if line["stage"] == "round 2")
    all_sets = last["leak"]["infosets"]
    playouts = fmean(sum(entry["boost"]["rows"]["boosted"]) for entry in _final(arms["line"]))
    plain_total = _exploitability(plain)

    by_arm = Figure(
        title=f"Every targeting arm ends within {_pct(best_gain, 1)} of {PLAIN} at {hands} hands",
        kind="bars",
        x=Axis("what the extra play-outs are ranked by", "band"),
        y=Axis(EXPLOITABILITY, "linear", "lower"),
        series=(
            Series(f"{PLAIN}, same seeds", tuple((label, plain_total) for label in ARM_LABELS.values()), tone=1),
            Series("with extra play-outs", tuple((ARM_LABELS[arm], _exploitability(runs)) for arm, runs in arms.items()), tone=2),
        ),
        sources=_files(TARGETING, "none", *arms),
        note=f"Mean of {seeds} seeds at {hands} hands per seat. The control draws its information sets by arrival probability, with no ranking.",
    )
    variance = Figure(
        title=(
            f"At the targeted information sets the variance of the regret estimate fell {_fold(line_var['round 1'])} "
            f"in round 1, {_fold(line_var['draw'])} at the draw and {_fold(line_var['round 2'])} in round 2"
        ),
        kind="bars",
        x=Axis("betting round of the targeted information sets", "band"),
        y=Axis("variance of plain sampling's regret estimate ÷ the play-out's (higher is better ↑)", "log", "higher"),
        series=tuple(
            Series(ARM_LABELS[arm], tuple((name, reduction[name]) for name in ROUNDS), tone=tone)
            for arm, reduction, tone in (("line", line_var, 2), ("line_class", class_var, 3), ("random", control_var, 4))
        ),
        sources=tuple(f"{TARGETING}/variance-table-{arm}-s0.json" for arm in ("line", "line_class", "random")),
        note=(
            f"Inverse of the median of σ_b² ÷ (σ_w² ÷ K·p) at {hands} hands on one seed: σ_b² is the variance of one play-out "
            f"against the opponent's range, σ_w² of one traversal sample, K·p the traversal samples an iteration brings. "
            f"{record['playouts']} play-outs per information set. Logarithmic axis."
        ),
    )
    by_round = Figure(
        title=(
            f"Exploitability by betting round did not follow: round 2 holds {rounds['line']['round 2']:.3f} under "
            f"betting-line targeting and {rounds['none']['round 2']:.3f} under {PLAIN}"
        ),
        kind="bars",
        x=Axis("betting round", "band"),
        y=Axis(EXPLOITABILITY, "linear", "lower"),
        series=tuple(
            Series(label, tuple((name, rounds[arm][name]) for name in ROUNDS), tone=tone)
            for arm, label, tone in (
                ("none", PLAIN, 1),
                ("line", ARM_LABELS["line"], 2),
                ("line_class", ARM_LABELS["line_class"], 3),
                ("random", ARM_LABELS["random"], 4),
            )
        ),
        sources=_files(TARGETING, "none", "line", "line_class", "random"),
        note=(
            f"The average strategy's exploitability at {hands} hands, split by the betting round of the information sets "
            f"where a best response gains; mean of {seeds} seeds. A method's three bars sum to its total."
        ),
    )

    return Experiment(
        id="targeted",
        follows=("convergence",),
        title="Exploitability-targeted sampling",
        method="Importance-weighted range play-outs at high-exploitability information sets, added to external-sampling MCCFR",
        what=(
            f"After each iteration's external-sampling traversals (K = {walks:,} hands per seat), {budget} information sets "
            f"per seat each receive one extra sampled play-out against the opponent's whole range: the self-public chance "
            f"sampling of Johanson et al., applied at one information set. The sample is stored at weight K × the "
            f"information set's arrival probability and the traversals' own samples there at weight "
            f"{spec['target']['alpha']:g}, so the expected accumulated regret equals plain sampling's. Every {refresh} "
            f"iterations the targets are ranked again by the average strategy's one-step best-response gain times the "
            f"sampling noise per reached information set, over three groupings: single information sets, betting lines, "
            f"and betting line × hand class. A fourth arm keeps betting lines to round 2, and a control draws its "
            f"{budget} by arrival probability alone. Every arm shares {seeds} seeds and trains a Linear CFR table in place "
            f"of the advantage network, so only the sampling differs."
        ),
        result=(
            f"No arm lowered exploitability at {hands} hands by more than {_pct(best_gain, 1)}. The best, ranking single "
            f"information sets, ended at {_exploitability(arms[best]):.3f} against {PLAIN}'s {plain_total:.3f}, lower in "
            f"{best_lower} of {seeds} seeds; the control ended at {_exploitability(arms['random']):.3f}. At equal training "
            f"time the best arm reads {fmean(at_equal_time['readings'].values()):.2f} where {PLAIN} reads "
            f"{fmean(at_equal_time['b'].values()):.2f}: the play-outs and their ranking took {_pct(time_share)} of wall time, and "
            f"an iteration took {_fold(time_multiple)} as long. At the information sets the betting-line arm targeted, the "
            f"variance of the regret estimate fell {_fold(line_var['round 1'])} in round 1, {_fold(line_var['draw'])} at "
            f"the draw and {_fold(line_var['round 2'])} in round 2, and no betting round's exploitability moved by more than "
            f"{_pct(shift, 1)} under any arm."
        ),
        why=(
            (
                f"The extra play-out sums over the opponent's hidden hand, which carries nearly all of the variance of an "
                f"external-sampling regret sample, and its weight keeps the expected regret unchanged, so it can help only "
                f"by lowering variance. It did lower it. Under the best arm the variance fell {_fold(best_var['round 1'])} "
                f"in round 1 and {_fold(best_var['draw'])} at the draw; in round 2 it fell {_fold(round2_var['round 2'])} "
                f"under the round-2 arm and {_fold(control_var['round 2'])} under the unranked control, so the reduction "
                f"belongs to the play-out and does not depend on the ranking. Exploitability did not follow in any "
                f"betting round under any arm."
            ),
            (
                f"At {hands} hands, then, the variance of the regret estimate at the information sets ranked highest by "
                f"best-response gain and noise is not the binding constraint. The runs do not establish what is. The "
                f"play-outs reach at most {_pct(playouts / all_sets, 1)} of the game's {all_sets / 1e6:.2f}M information "
                f"sets over a run, and round 2 alone holds {_pct(rounds['none']['round 2'] / plain_total)} of {PLAIN}'s "
                f"exploitability across {round2_sets / 1e6:.2f}M of them; the public chance sampling experiment tests the "
                f"alternative, the number of information sets one play-out updates. The variance measurement is one seed, "
                f"{record['playouts']} play-outs on at most {record['per_stage']} information sets per betting round and "
                f"seat, and no arm was run with a fitted advantage network."
            ),
        ),
        status="NULL",
        headline="No effect at equal hands, higher exploitability at equal training time",
        date="2026-12-06",
        seeds=seeds,
        stats=(
            Stat(f"−{_pct(best_gain, 1)}", f"exploitability of the best arm against {PLAIN} at {hands} hands, mean of {seeds} paired seeds"),
            Stat(_pct(time_share), "of training time spent on the extra play-outs and their ranking"),
            Stat(_fold(line_var["round 2"]), "lower variance of the regret estimate at targeted round-2 information sets (median)"),
        ),
        figures=(by_arm, variance, by_round),
        cites=(replace(PUBLIC_CHANCE_SAMPLING, cited_in="src/drawmaha_solver/minidrawmaha/solver/boost_target.py"),),
    )


# ---------------------------------------------------------------------------
# Public chance sampling
# ---------------------------------------------------------------------------


def _per_seed(runs: list[Run]) -> str:
    """Each seed's exploitability at the last mark, printed in seed order: '0.140, 0.141, 0.142'."""
    return ", ".join(f"{entry['exploitability']:.3f}" for entry in _final(runs))


def pcs() -> Experiment:
    """The public-chance-sampling experiment: far lower exploitability at equal hands, level at equal training time."""
    summary = load(PCS_SUMMARY)["arms"]["pcs"]
    plain, runs = _arm(PCS, "none"), _arm(PCS, "pcs")
    seeds = len(plain)
    last = _final(runs)[0]
    hands = _hands(last["hands_per_seat"])
    walks, budget = last["config"]["walks"], last["config"]["target"]["budget"]
    iterations = last["hands_per_seat"] / walks

    gain, lower = _paired_gain(runs, plain)
    _require_same("PCS's gain", gain, summary["vs_none"]["mean_gain"])
    plain_total, pcs_total = _exploitability(plain), _exploitability(runs)
    time_multiple = _seconds(runs) / _seconds(plain)
    equal_time = summary["equal_clock"]
    reading = fmean(equal_time["readings"].values())

    plain_hands, plain_hands_band = _curve(plain, _hands_of)
    pcs_hands, pcs_hands_band = _curve(runs, _hands_of)
    plain_time, plain_time_band = _curve(plain, _minutes_of)
    pcs_time, pcs_time_band = _curve(runs, _minutes_of)

    reached_at = _hands_to_reach(pcs_hands, plain_total)
    break_even = last["hands_per_seat"] / reached_at

    rounds_plain, rounds_pcs = _by_round(plain), _by_round(runs)
    cut = {name: 1 - rounds_pcs[name] / rounds_plain[name] for name in ROUNDS}
    added = fmean(sum(entry["boost"]["rows"]["boosted"]) for entry in _final(runs)) / iterations
    traversal = fmean(sum(entry["boost"]["rows"]["advantage"]) for entry in _final(plain)) / iterations

    grade_files = _files(PCS, "none", "pcs")
    over_hands = Figure(
        title=f"PCS ends at {pcs_total:.3f} against {PLAIN}'s {plain_total:.3f} at {hands} hands, {_pct(gain)} lower in {lower} of {seeds} seeds",
        kind="line",
        x=Axis("hands per seat", "log"),
        y=Axis(EXPLOITABILITY, "log", "lower"),
        series=(
            Series(PLAIN, plain_hands, tone=1, band=plain_hands_band),
            Series("public chance sampling", pcs_hands, tone=2, band=pcs_hands_band),
        ),
        sources=grade_files,
        note=(
            f"Mean of {seeds} seeds; the shaded range spans the seeds, which differ by at most "
            f"{_pct(_widest(plain_hands_band, pcs_hands_band))} at any mark. Hands count the traversals, which both "
            f"methods share; both axes are logarithmic."
        ),
    )
    over_time = Figure(
        title=(
            f"At equal training time the two are level: PCS reads {reading:.3f} against {plain_total:.3f} at the "
            f"{_seconds(plain) / 60:.0f} minutes {PLAIN} takes to reach {hands} hands"
        ),
        kind="line",
        x=Axis("training time, minutes", "log"),
        y=Axis(EXPLOITABILITY, "log", "lower"),
        series=(
            Series(PLAIN, plain_time, tone=1, band=plain_time_band),
            Series("public chance sampling", pcs_time, tone=2, band=pcs_time_band),
        ),
        sources=(*grade_files, PCS_SUMMARY),
        note=(
            f"The same {len(plain_time)} marks as over hands, each placed at the seeds' mean training time, play-outs included. "
            f"The reading at equal time interpolates log exploitability between a seed's two nearest marks."
        ),
    )
    by_round = Figure(
        title=(
            f"The reduction is in every betting round: {_pct(cut['round 1'])} in round 1, {_pct(cut['draw'])} at the draw, "
            f"{_pct(cut['round 2'])} in round 2"
        ),
        kind="bars",
        x=Axis("betting round", "band"),
        y=Axis(EXPLOITABILITY, "linear", "lower"),
        series=(
            Series(PLAIN, tuple((name, rounds_plain[name]) for name in ROUNDS), tone=1),
            Series("public chance sampling", tuple((name, rounds_pcs[name]) for name in ROUNDS), tone=2),
        ),
        sources=grade_files,
        note=(
            f"The average strategy's exploitability at {hands} hands, split by the betting round of the information sets "
            f"where a best response gains; mean of {seeds} seeds. A method's three bars sum to its total."
        ),
    )

    return Experiment(
        id="pcs",
        title="Public chance sampling",
        method="Public chance sampling (PCS) play-outs added to external-sampling MCCFR",
        what=(
            f"In public chance sampling one play-out at a public state samples the public randomness once (the second "
            f"board card, the opponent's replacement cards, the opponent's actions), carries the opponent's whole range, "
            f"and returns a regret sample for every hand the player could hold there. A public state here is a betting "
            f"line with the suit pattern of its board. Each iteration, after the K = {walks:,} external-sampling traversals "
            f"per seat, {budget} public states per seat are drawn in proportion to arrival probability. Every information "
            f"set at each is updated from the one shared play-out at weight K × its arrival probability, and the "
            f"traversals' own samples there are stored at weight {last['config']['target']['alpha']:g}, so the expected "
            f"accumulated regret equals plain sampling's. The reference is the same run without the play-outs: the same "
            f"{seeds} seeds, a Linear CFR table, {hands} hands per seat."
        ),
        result=(
            f"At {hands} hands PCS ends at {pcs_total:.3f} against {PLAIN}'s {plain_total:.3f}, {_pct(gain)} lower, in "
            f"{lower} of {seeds} seeds ({_per_seed(runs)} against {_per_seed(plain)}). A PCS iteration takes "
            f"{_fold(time_multiple)} the wall time of a plain one, so at the training time {PLAIN} needs for {hands} hands "
            f"PCS reads {reading:.3f}: {_pct(equal_time['mean_gain'])} lower on average and lower in "
            f"{equal_time['lower_pairs']} of {seeds} seeds. The two are level at equal training time."
        ),
        why=(
            (
                f"Johanson et al. order the chance-sampling variants along two steps: summing over the opponent's private "
                f"cards lowers the variance of each update, and carrying a vector of the player's own hands makes more "
                f"updates per play-out. The targeted experiment took the first step alone and exploitability did not move. "
                f"PCS takes both, and exploitability fell in every betting round. Each iteration it added "
                f"{added / 1e6:.2f}M regret samples to the traversals' {traversal / 1e6:.2f}M, one for every hand at the "
                f"drawn public states, where a traversal updates only the hand it was dealt. The samples within a public "
                f"state share one board card and one opponent line, so they are correlated, and each is unbiased. The "
                f"result indicates that at {hands} hands the table is limited by how many information sets receive an update."
            ),
            (
                f"The cost decides the equal-time result. PCS reaches {PLAIN}'s {hands}-hand exploitability after "
                f"{round(reached_at, -3):,.0f} hands, {_fold(break_even)} fewer, and one of its iterations costs "
                f"{_fold(time_multiple)} a plain one. "
                f"Not established: PCS's curve flattens sooner than {PLAIN}'s "
                f"({_pct(_late_drop(pcs_hands))} against {_pct(_late_drop(plain_hands))} lower from "
                f"{_hands(pcs_hands[-2][0])} to {hands} hands), so the break-even multiple should shrink with longer training, and "
                f"no run past {hands} hands measures it. The public states are drawn by arrival probability with no "
                f"ranking, and the play-outs supplement the external-sampling traversals; PCS as the only sampler was not run."
            ),
        ),
        status="WIN",
        headline="Lower exploitability at equal hands, level at equal training time",
        date="2026-12-20",
        seeds=seeds,
        follows=("targeted",),
        stats=(
            Stat(f"−{_pct(gain)}", f"exploitability against {PLAIN} at {hands} hands, {pcs_total:.3f} against {plain_total:.3f}, {seeds} seeds"),
            Stat(_fold(time_multiple), "wall time of a PCS iteration relative to a plain one"),
            Stat(_fold(break_even), f"fewer hands to reach {PLAIN}'s {hands}-hand exploitability, the break-even cost multiple"),
        ),
        figures=(over_hands, over_time, by_round),
        cites=(PUBLIC_CHANCE_SAMPLING,),
    )


# ---------------------------------------------------------------------------
# The area
# ---------------------------------------------------------------------------


def area() -> Area:
    """The Sampling area as the map draws it: the targeted null first, then the method that answers it."""
    return Area(
        id="sampling",
        name="Sampling",
        question="Which information sets should a sampled iteration update, and how many per play-out?",
        blurb=(
            "External-sampling MCCFR updates the information sets that one dealt hand passes through. Both experiments "
            "here add sampled play-outs against the opponent's whole range after each iteration's traversals, weighted "
            "so that the expected accumulated regret is unchanged, and differ in where the play-outs go: to the single "
            "information sets where the average strategy loses most to a best response, or to public states, where one "
            "play-out updates every hand the player could hold. They run on mini-drawmaha with a Linear CFR table in "
            "place of the advantage network and are graded by exact best response to the average strategy."
        ),
        experiments=(targeted(), pcs()),
    )
