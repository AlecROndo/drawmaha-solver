"""The Deep CFR area of the research map: convergence against tabular LCFR, and which average to grade.

The area argues two things, each from committed grades of the exact
best-response walk. First, how Deep CFR converges beside tabular Linear CFR
on the same game at equal hands per seat: about a tenth of the table's
exploitability at 1M hands, a plateau from 10M, and the table below it at
20M; with each strategy's remaining exploitability split by betting round,
which is where the two solvers differ. Second, which of Deep CFR's three
strategies is the one to grade: the exact reach-weighted average of the
iterates, the average-strategy network Π, or the current iterate; and what
loss Π needs for its grade to follow the exact average's.

Files read, all under `figures/`:

- `rung4/pot_1-256x4-s16000-lr5e-4.json`: the run to 20M hands (regret
  targets ÷ pot), three graded strategies at five marks, with training time.
- `rung4/sweep_256x4-s16000-lr5e-4.json`: the same network on raw regret
  targets, six marks from 100k to 5M hands; the run whose strategy
  reservoirs the Π sweep refits.
- `rung3/grades.json`: tabular LCFR's linear average at the same hands.
- `rung3/exploit_by_reach.json`, `rung4/exploit_by_reach_deep-exact.json`:
  each strategy's exploitability summed per betting stage.
- `rung4/pi_sweep/results.json`, `rung4/pi_sweep/reach_weighted.json`: Π
  refit on fixed reservoirs under other losses, and each refit's error.
- every other `rung4/*.json` grade file and `rung4/sweep.json`, for the
  count of marks at which the exact average is below Π.

LCFR's grade file records no training time, so the two solvers are drawn
against hands only.
"""

from __future__ import annotations

import math
from itertools import pairwise

from .papers import DEEP_CFR, DISCOUNTED_CFR, SINGLE_DEEP_CFR
from .schema import ROOT, Area, Axis, Experiment, Figure, Series, Stat, load

FINAL_RUN = "figures/rung4/pot_1-256x4-s16000-lr5e-4.json"
RAW_RUN = "figures/rung4/sweep_256x4-s16000-lr5e-4.json"
SIZE_SWEEP = "figures/rung4/sweep.json"
LCFR_GRADES = "figures/rung3/grades.json"
LCFR_BY_STAGE = "figures/rung3/exploit_by_reach.json"
DEEP_BY_STAGE = "figures/rung4/exploit_by_reach_deep-exact.json"
PI_SWEEP = "figures/rung4/pi_sweep/results.json"
PI_REACH = "figures/rung4/pi_sweep/reach_weighted.json"

COLUMNS = ("exact", "pi", "current")
MILLION = 1_000_000

HANDS = Axis("hands per seat", "log")
EXPLOITABILITY_LOG = Axis("exploitability, chips per hand (lower is better ↓)", "log", "lower")
EXPLOITABILITY = Axis("exploitability, chips per hand (lower is better ↓)", "linear", "lower")



# ---------------------------------------------------------------------------
# Reading the grade files
# ---------------------------------------------------------------------------


def hands_label(hands: int) -> str:
    """A hand count as the text prints it: 1_000_000 → '1M', 200_000 → '200k'.

    In: hands per seat. Out: the short label used in every sentence and
    title, so a count is never typed beside the number it was read from.
    """
    if hands % MILLION == 0:
        return f"{hands // MILLION}M"
    if hands % 1_000 == 0:
        return f"{hands // 1_000}k"
    return f"{hands:,}"


def deep_marks(rel: str) -> dict[int, dict[str, dict]]:
    """One Deep CFR run's graded marks, keyed by hands per seat in rising order.

    In: a grade file whose keys read `deep/<t>/<column>`. Out:
    `{hands: {'exact' | 'pi' | 'current': record}}`, each record the exact
    grader's output for that strategy (`exploitability` in chips per hand,
    `wall_clock_s`, `config`). Every Deep CFR number on the map is read here.
    """
    marks: dict[int, dict[str, dict]] = {}
    for key, record in load(rel).items():
        _, _, column = key.split("/")
        marks.setdefault(record["hands_per_seat"], {})[column] = record
    return dict(sorted(marks.items()))


def column(marks: dict[int, dict[str, dict]], name: str) -> dict[int, float]:
    """One graded strategy of a run as `{hands: exploitability}`, from `deep_marks`' records."""
    return {hands: by_column[name]["exploitability"] for hands, by_column in marks.items()}


def lcfr_marks() -> dict[int, float]:
    """Tabular LCFR's linear average as `{hands per seat: exploitability}`, rising.

    The file is keyed by lockstep iteration, and one iteration samples
    `workers` hands per seat, so hands = iteration × workers: the axis on
    which a table mark and a Deep CFR mark have seen the same hands.
    """
    marks = {
        int(key.split("/")[1]) * record["workers"]: record["exploitability"]
        for key, record in load(LCFR_GRADES).items()
        if key.startswith("lcfr/") and key.endswith("/linear")
    }
    return dict(sorted(marks.items()))


def points(curve: dict[int, float]) -> tuple[tuple[int, float], ...]:
    """A `{x: exploitability}` curve (x in hands per seat, or in Adam steps) as the `(x, y)` pairs a `Series` takes."""
    return tuple((hands, round(value, 6)) for hands, value in curve.items())


def crossing(deep: dict[int, float], table: dict[int, float]) -> tuple[int, int]:
    """The two consecutive shared marks between which the table passes the network.

    In: both curves by hands. Out: `(last hands with Deep CFR lower, first
    hands with the table lower)`. Raises if the curves do not cross once at
    the shared marks, because the experiment's result sentence says they do.
    """
    shared = sorted(set(deep) & set(table))
    pairs = [(a, b) for a, b in pairwise(shared) if deep[a] < table[a] and deep[b] > table[b]]
    if len(pairs) != 1:
        raise ValueError(f"deep_cfr: expected one crossing of LCFR and Deep CFR, found {pairs}")
    return pairs[0]


def by_stage(rel: str) -> tuple[dict[str, dict], float, int]:
    """One strategy's exploitability split by betting stage.

    In: an `exploit_by_reach` file. Out: `(stages, total, hands)`: per stage
    ('round 1', 'draw', 'round 2') the summed one-step best-response gain
    and the count of information sets; the strategy's exploitability, which
    the stages sum to; and the hands per seat it was trained on (Deep CFR's
    iteration × its run's traversals, the table's iteration × workers).
    """
    profile = load(rel)
    strategy = profile["strategy"]
    per_iteration = final_config(RAW_RUN)["walks"] if strategy["rule"] == "deep" else strategy["workers"]
    return profile["stages"], profile["exploitability"], strategy["iteration"] * per_iteration


def final_config(rel: str) -> dict:
    """A Deep CFR run's configuration, read from its first graded record.

    Out: the `DeepConfig` fields the run was trained under (`walks`,
    `width`, `depth`, `steps`, `lr`, `capacity`, `seed`, and `pot_power`
    where the run postdates that field). The sentences that describe a run
    quote these, so a regraded file cannot disagree with its description.
    """
    return next(iter(load(rel).values()))["config"]


def linear_runs() -> list[list[dict[str, float]]]:
    """Every graded mark of every Deep CFR run trained under linear weighting.

    Out: one list per run, each mark `{'hands', 'exact', 'pi', 'current'}`
    with the three exploitabilities. Reads every `figures/rung4/*.json`
    whose keys are `deep/<t>/<column>` (the per-sample DCFR and CFR+ runs
    are left out by their recorded `rule`) and the three sizes of the Modal
    sweep. It backs the claim that the exact average is below Π everywhere.
    """
    runs = []
    for path in sorted((ROOT / "figures" / "rung4").glob("*.json")):
        rel = path.relative_to(ROOT).as_posix()
        if not all(key.startswith("deep/") for key in load(rel)):
            continue
        if final_config(rel).get("rule", "linear") != "linear":
            continue
        marks = deep_marks(rel)
        runs.append([{"hands": hands} | {name: column(marks, name)[hands] for name in COLUMNS} for hands in marks])
    for size in load(SIZE_SWEEP)["sizes"].values():
        runs.append([{"hands": size["exact"]["hands_per_seat"]} | {name: size[name]["exploitability"] for name in COLUMNS}])
    return runs


def sweep_hands(raw: dict[int, dict[str, dict]]) -> int:
    """The hands per seat of the reservoir the Π sweep's unsuffixed arms refit.

    The sweep file quotes the exact average's grade at its mark under
    `_reference`; the mark is the one of the raw-target run whose exact
    grade rounds to that number. Raises if none or several do.
    """
    quoted = load(PI_SWEEP)["_reference"]["exact"]["exploitability"]
    found = [hands for hands, value in column(raw, "exact").items() if round(value, 4) == quoted]
    if len(found) != 1:
        raise ValueError(f"deep_cfr: the Π sweep's reference grade {quoted} matches marks {found}")
    return found[0]


def refit_marks(raw: dict[int, dict[str, dict]], arm: str) -> dict[int, float]:
    """One Π refit recipe graded on the reservoir of each mark it was run at.

    In: the raw-target run's marks and an arm name of the sweep
    (`ce-softmax-64k-cos`). Out: `{hands: exploitability}` from the arm at
    the sweep's own mark and its `@t<iteration>` copies at earlier marks,
    an iteration being `walks` hands per seat.
    """
    sweep = load(PI_SWEEP)
    walks = final_config(RAW_RUN)["walks"]
    marks = {sweep_hands(raw): sweep[arm]["exploitability"]}
    for key, record in sweep.items():
        if key.startswith(f"{arm}@t"):
            marks[int(key.split("@t")[1]) * walks] = record["exploitability"]
    return dict(sorted(marks.items()))


# ---------------------------------------------------------------------------
# The two experiments
# ---------------------------------------------------------------------------


def convergence() -> Experiment:
    """Deep CFR's exact average against tabular LCFR at equal hands, and where each is still exploitable.

    Out: the experiment with two figures: the two solvers' exploitability by
    hands per seat (with the raw-target run of the same network for the
    marks below 1M hands), and each strategy's exploitability by betting
    stage. Every number is read from the grade files named at the top.
    """
    final, raw, table = deep_marks(FINAL_RUN), deep_marks(RAW_RUN), lcfr_marks()
    deep, deep_raw = column(final, "exact"), column(raw, "exact")
    config = final_config(FINAL_RUN)
    if config["pot_power"] != 1 or final_config(RAW_RUN).get("pot_power", 0) != 0:
        raise ValueError("deep_cfr: the run descriptions say targets ÷ pot and raw targets; the configs disagree")

    first, last = min(deep), max(deep)
    before, after = crossing(deep, table)
    lead = table[first] / deep[first]
    hours = {hands: final[hands]["exact"]["wall_clock_s"] / 3600 for hands in final}
    slope = math.log(table[last] / table[first]) / math.log(last / first)
    slope_text = f"{slope:.2f}".replace("-", "−")

    table_stages, table_total, table_hands = by_stage(LCFR_BY_STAGE)
    net_stages, net_total, net_hands = by_stage(DEEP_BY_STAGE)
    if round(net_total, 6) != round(deep_raw[net_hands], 6):
        raise ValueError("deep_cfr: the decomposed Deep CFR strategy is not the raw-target run's exact average")
    stages = list(table_stages)
    table_late = table_stages["round 2"]["exploitability"] / table_total
    net_early = 1 - net_stages["round 2"]["exploitability"] / net_total
    infosets = sum(stage["infosets"] for stage in table_stages.values())
    ratio = {name: net_stages[name]["exploitability"] / table_stages[name]["exploitability"] for name in stages}

    curves = Figure(
        title=(
            f"Deep CFR is {lead:.1f}× less exploitable than tabular LCFR at {hands_label(first)} hands, "
            f"plateaus at {deep[last]:.3f}, and LCFR passes it between {hands_label(before)} and {hands_label(after)}"
        ),
        kind="line",
        x=HANDS,
        y=EXPLOITABILITY_LOG,
        series=(
            Series("Tabular LCFR", points(table), tone=1),
            Series("Deep CFR, targets ÷ pot", points(deep), tone=2),
            Series("Deep CFR, raw targets", points(deep_raw), tone=3),
        ),
        sources=(LCFR_GRADES, FINAL_RUN, RAW_RUN),
        note="Both axes are logarithmic. One seed per line; every point is a grade by the exact best-response walk.",
    )
    stage_bars = Figure(
        title=(
            f"{table_late:.0%} of LCFR's remaining exploitability is in round 2; "
            f"{net_early:.0%} of Deep CFR's is in round 1 and the draw"
        ),
        kind="bars",
        x=Axis("betting stage", "band"),
        y=EXPLOITABILITY,
        series=(
            Series(
                f"Tabular LCFR at {hands_label(table_hands)} hands",
                tuple((name, round(table_stages[name]["exploitability"], 6)) for name in stages),
                tone=1,
            ),
            Series(
                f"Deep CFR exact average, raw regret targets, at {hands_label(net_hands)} hands",
                tuple((name, round(net_stages[name]["exploitability"], 6)) for name in stages),
                tone=3,
            ),
        ),
        sources=(LCFR_BY_STAGE, DEEP_BY_STAGE),
        note=(
            "Each bar sums the one-step best-response gain over the information sets of that stage; "
            f"a strategy's three bars sum to its exploitability ({table_total:.3f} and {net_total:.3f})."
        ),
    )

    return Experiment(
        id="convergence",
        title="Deep CFR vs tabular LCFR",
        method="Deep CFR (advantage networks on external-sampling traversals) against tabular Linear CFR (external-sampling MCCFR)",
        what=(
            f"Both solvers train on the same game from seed {config['seed']} and are graded by the exact best-response "
            f"walk at equal hands per seat. Deep CFR runs K = {config['walks']:,} external-sampling traversals per seat "
            f"per iteration and refits each seat's advantage network from scratch ({config['depth']} hidden layers of "
            f"{config['width']} units, {config['steps']:,} Adam steps at learning rate {config['lr']:g}, samples weighted "
            f"linearly by iteration) on a {config['capacity'] // MILLION}M-row reservoir, with each regret target divided "
            "by the pot at its information set. Its graded strategy is the exact reach-weighted average of the iterates. "
            "Linear CFR keeps one regret row per information set and is graded on its linearly weighted average "
            "strategy. A second Deep CFR run, the same network on raw regret targets, supplies the marks below "
            f"{hands_label(first)} hands."
        ),
        result=(
            f"At {hands_label(first)} hands per seat Deep CFR's exploitability is {deep[first]:.3f} chips per hand against "
            f"LCFR's {table[first]:.3f}, {lead:.1f} times lower. It then stops improving: {deep[before]:.4f} at "
            f"{hands_label(before)} hands and {deep[after]:.4f} at {hands_label(after)}. LCFR keeps falling, from "
            f"{table[before]:.3f} at {hands_label(before)} to {table[after]:.3f} at {hands_label(after)}, and passes "
            f"Deep CFR between those two marks. One seed each."
        ),
        why=(
            (
                "Splitting each strategy's exploitability by betting stage shows where each solver is still wrong. "
                f"LCFR at {hands_label(table_hands)} hands has {table_late:.0%} of its {table_total:.3f} in round 2, "
                f"which holds {table_stages['round 2']['infosets']:,} of the {infosets:,} information sets: external "
                "sampling visits most of those rows rarely, and a row with no visits plays uniform. Deep CFR's exact "
                f"average (the raw-target run at {hands_label(net_hands)} hands, the checkpoint the decomposition was "
                f"run on) has {net_early:.0%} of its {net_total:.3f} in round 1 and the draw, {ratio['round 1']:.1f} and "
                f"{ratio['draw']:.1f} times LCFR's totals there, while its round-2 total is "
                f"{net_stages['round 2']['exploitability']:.3f} against LCFR's "
                f"{table_stages['round 2']['exploitability']:.3f}. This is consistent with the network generalising "
                "across rarely sampled round-2 information sets, which gives the early lead, and carrying "
                "function-approximation error at the frequently reached ones, where a table row with many samples is "
                "more accurate than a regression."
            ),
            (
                f"The plateau is measured on one seed and one network size. The second {hands_label(after - before)} "
                f"hands took {hours[after] - hours[before]:.0f} of the run's {hours[after]:.0f} hours of training and "
                f"did not lower the grade ({deep[before]:.4f} to {deep[after]:.4f}). From {hands_label(first)} to "
                f"{hands_label(last)} hands LCFR's exploitability fell {table[first] / table[last]:.1f}-fold, a log-log "
                f"slope of {slope_text}. The plateau's level depends on the configuration: the same network on raw "
                f"regret targets is at {deep_raw[max(deep_raw)]:.3f} at {hands_label(max(deep_raw))} hands, against "
                f"{deep[max(deep_raw)]:.3f} here."
            ),
        ),
        status="SETTLED",
        headline=f"Deep CFR lower to {hands_label(before)} hands, tabular LCFR lower at {hands_label(after)}",
        date="2026-11-02",
        figures=(curves, stage_bars),
        cites=(DEEP_CFR, DISCOUNTED_CFR),
        stats=(
            Stat(f"{lead:.1f}×", f"lower exploitability than tabular LCFR at {hands_label(first)} hands"),
            Stat(f"{deep[last]:.3f}", f"Deep CFR's plateau, {hands_label(before)} to {hands_label(after)} hands"),
            Stat(f"{table[last]:.3f}", f"tabular LCFR at {hands_label(last)} hands"),
        ),
        follows=("root",),
        seeds=1,
    )


def averages() -> Experiment:
    """Which of Deep CFR's three strategies to grade, and what loss Π needs.

    Out: the experiment with three figures: the exact average, Π and the
    current iterate of the run to 20M hands; Π refit on one fixed reservoir
    by loss and step count; and the cross-entropy refit at three marks
    beside the exact average and the Π the run trained.
    """
    final, raw = deep_marks(FINAL_RUN), deep_marks(RAW_RUN)
    exact, pi, current = (column(final, name) for name in COLUMNS)
    last = max(final)
    config = final_config(FINAL_RUN)

    runs = linear_runs()
    graded = [mark for run in runs for mark in run]
    if any(mark["exact"] >= mark["pi"] for mark in graded):
        raise ValueError("deep_cfr: the result says the exact average is below Π at every linear mark; a file disagrees")
    current_lower = [mark["hands"] for mark in graded if mark["current"] < mark["exact"]]

    sweep, reach = load(PI_SWEEP), load(PI_REACH)
    at = sweep_hands(raw)
    raw_exact, raw_pi = column(raw, "exact"), column(raw, "pi")
    before_at = max(hands for hands in raw if hands < at)
    gap = raw_pi[at] - raw_exact[at]

    def closed(arm: str) -> float:
        """The share of Π's gap to the exact average, at the sweep's mark, that refit `arm` removes."""
        return (raw_pi[at] - sweep[arm]["exploitability"]) / gap

    control, ce_short = sweep["mse-linear-16k"], sweep["ce-softmax-16k"]
    mse_long, ce_long = sweep["mse-linear-64k-cos"], sweep["ce-softmax-64k-cos"]
    wide = sweep["ce-softmax-1024x4-64k-cos"]

    def by_steps(loss: str, head: str) -> dict[int, float]:
        """One loss at the sweep's mark as `{Adam steps: exploitability}`, at the run's own network size."""
        size = (config["width"], config["depth"])
        arms = [
            record
            for key, record in sweep.items()
            if key != "_reference" and "@" not in key and (record["arm"]["loss"], record["arm"]["head"]) == (loss, head)
        ]
        curve = {r["arm"]["steps"]: r["exploitability"] for r in arms if (r["arm"]["width"], r["arm"]["depth"]) == size}
        return dict(sorted(curve.items()))

    mse_by_steps, ce_by_steps = by_steps("mse", "linear"), by_steps("ce", "softmax")
    step_range = (min(*mse_by_steps, *ce_by_steps), max(*mse_by_steps, *ce_by_steps))
    ce_by_mark = refit_marks(raw, "ce-softmax-64k-cos")
    worst = max(abs(ce_by_mark[hands] - raw_exact[hands]) for hands in ce_by_mark)
    rw_before, rw_after = reach["mse-linear-16k"]["rw_mad"], reach["ce-softmax-64k-cos"]["rw_mad"]

    three = Figure(
        title=(
            f"At {hands_label(last)} hands the exact average grades {exact[last]:.3f}, Π {pi[last]:.3f} "
            f"(+{pi[last] / exact[last] - 1:.0%}) and the current iterate {current[last]:.3f}"
        ),
        kind="line",
        x=HANDS,
        y=EXPLOITABILITY_LOG,
        series=(
            Series("Exact reach-weighted average", points(exact), tone=2),
            Series("Average-strategy network Π", points(pi), tone=1),
            Series("Current iterate", points(current), tone=4),
        ),
        sources=(FINAL_RUN,),
        note="The three strategies of one run (regret targets ÷ pot), graded at the same marks. Both axes are logarithmic.",
    )
    losses = Figure(
        title=(
            f"On a fixed reservoir, Π fit by cross-entropy grades {ce_long['exploitability']:.3f} at "
            f"{ce_long['arm']['steps']:,} steps against {mse_long['exploitability']:.3f} for squared error; "
            f"the exact average is {raw_exact[at]:.3f}"
        ),
        kind="line",
        x=Axis("Adam steps in the Π refit", "log"),
        y=EXPLOITABILITY,
        series=(
            Series("Exact reach-weighted average", points(dict.fromkeys(step_range, raw_exact[at])), tone=2),
            Series("Π, squared error (the run's loss)", points(mse_by_steps), tone=1),
            Series("Π, cross-entropy on a softmax output", points(ce_by_steps), tone=3),
        ),
        sources=(PI_SWEEP, RAW_RUN),
        note=(
            f"Π refit on the strategy reservoir of the raw-target run at {hands_label(at)} hands. The "
            f"{control['arm']['steps']:,}-step refits use a constant learning rate of {control['arm']['lr']:g}, as the run "
            f"did; longer refits use cosine decay from {ce_long['arm']['lr']:g}. The exact average is one grade, drawn level."
        ),
    )
    across = Figure(
        title=(
            f"Refit by cross-entropy, Π stays within {worst:.4f} of the exact average from {hands_label(min(ce_by_mark))} "
            f"to {hands_label(max(ce_by_mark))} hands; the squared-error Π ends at {raw_pi[at]:.3f}"
        ),
        kind="line",
        x=HANDS,
        y=EXPLOITABILITY,
        series=(
            Series("Exact reach-weighted average", points({hands: raw_exact[hands] for hands in ce_by_mark}), tone=2),
            Series(
                f"Π as trained: squared error, {control['arm']['steps']:,} steps",
                points({hands: raw_pi[hands] for hands in ce_by_mark}),
                tone=1,
            ),
            Series(f"Π refit: cross-entropy, {ce_long['arm']['steps']:,} steps", points(ce_by_mark), tone=3),
        ),
        sources=(PI_SWEEP, RAW_RUN),
        note="The raw-target run. Each refit uses the strategy reservoir stored at that mark; one seed.",
    )

    return Experiment(
        id="averages",
        headline=f"Exact average below Π at all {len(graded)} graded marks",
        title="Exact average vs Π network",
        method=(
            "Deep CFR's output strategy: the exact reach-weighted average (Single Deep CFR), "
            "the average-strategy network Π, and the current iterate"
        ),
        what=(
            "Every mark of every Deep CFR run is graded three ways. The exact average accumulates "
            "t · π_t(I) · σ_t(I, a) at every information set as training runs, π_t(I) being the player's own reach "
            "under iterate t. It is the linearly weighted average strategy that Single Deep CFR computes from its "
            "stored advantage networks, held here in a table because the game can be enumerated. Π is Deep CFR's "
            "average-strategy network: a fresh network fit by t-weighted squared error to a "
            f"{config['capacity'] // MILLION}M-row reservoir of strategy samples taken at the opponent's information "
            "sets during traversal. The current iterate is regret matching on the latest advantage networks. A "
            "separate sweep holds one run's strategy reservoir fixed and refits Π under other losses, each refit "
            "graded by the exact best-response walk."
        ),
        result=(
            f"The exact average is below Π at all {len(graded)} graded marks of the {len(runs)} runs trained with linear "
            f"weighting. In the run to {hands_label(last)} hands it ends at {exact[last]:.3f} chips per hand against Π's "
            f"{pi[last]:.3f} and the current iterate's {current[last]:.3f}. The current iterate is below the exact "
            f"average at {len(current_lower)} marks, all at {hands_label(max(current_lower))} hands or fewer. With the "
            f"reservoir at {hands_label(at)} hands held fixed, Π fit by cross-entropy on a softmax output grades "
            f"{ce_long['exploitability']:.3f} against {mse_long['exploitability']:.3f} for squared error at the same "
            f"{ce_long['arm']['steps']:,} steps. Refit on the reservoirs at {', '.join(map(hands_label, ce_by_mark))} hands "
            f"it stays within {worst:.4f} of the exact average, where the Π the run trained went from "
            f"{raw_pi[before_at]:.3f} at {hands_label(before_at)} hands to {raw_pi[at]:.3f} at {hands_label(at)}."
        ),
        why=(
            (
                "Π adds two errors to the exact average: the reservoir's sampling of the strategy samples and the "
                "regression's fit. The sweep fixes the reservoir, so it measures the fit. At the run's own recipe "
                f"({control['arm']['steps']:,} steps, constant learning rate) cross-entropy removes {closed('ce-softmax-16k'):.0%} "
                f"of Π's gap to the exact average ({ce_short['exploitability']:.3f} against {control['exploitability']:.3f}); "
                f"at {ce_long['arm']['steps']:,} steps with cosine decay it removes {closed('ce-softmax-64k-cos'):.0%}, "
                f"against {closed('mse-linear-64k-cos'):.0%} for squared error on that schedule, and a "
                f"{wide['arm']['width']:,}-unit cross-entropy refit grades {wide['exploitability']:.4f}, level with the "
                f"exact average's {raw_exact[at]:.4f}. Squared error charges a miss by its absolute size and "
                "cross-entropy by its ratio to the target, and a best response exploits errors at low-probability "
                "actions. The mean absolute error to the exact average over all action probabilities is nearly the "
                f"same for the two fits ({control['mean_abs_diff_vs_exact']:.3f} and {ce_long['mean_abs_diff_vs_exact']:.3f}); "
                f"weighted by the player's own reach it falls {1 - rw_after / rw_before:.0%}, from {rw_before:.3f} to "
                f"{rw_after:.3f}."
            ),
            (
                "The cross-entropy Π has been graded only as a refit of one run's stored reservoirs (raw regret "
                "targets, one seed). The training runs still fit Π by squared error, and in the run to "
                f"{hands_label(last)} hands that Π does not follow the exact average past {hands_label(at)} hands: "
                + ", ".join(f"{pi[hands]:.3f}" for hands in pi if hands >= at)
                + " against "
                + ", ".join(f"{exact[hands]:.3f}" for hands in exact if hands >= at)
                + " at "
                + ", ".join(hands_label(hands) for hands in exact if hands >= at)
                + ". The exact average as computed here needs a table over every information set. In a game too large "
                "to enumerate, Single Deep CFR obtains the same average from the stored advantage networks, and Π is "
                "the form that needs one network."
            ),
        ),
        status="WIN",
        date="2026-11-02",
        figures=(three, losses, across),
        cites=(DEEP_CFR, SINGLE_DEEP_CFR),
        stats=(
            Stat(f"{exact[last]:.3f}", f"exact average at {hands_label(last)} hands"),
            Stat(f"{pi[last]:.3f}", "average-strategy network Π, same mark"),
            Stat(f"{current[last]:.3f}", "current iterate, same mark"),
        ),
        follows=("convergence",),
        seeds=1,
    )


def area() -> Area:
    """The Deep CFR area: its two experiments in the order they are argued."""
    config = final_config(FINAL_RUN)
    infosets = load(LCFR_BY_STAGE)["infosets"]
    return Area(
        id="deepcfr",
        name="Deep CFR",
        question="Convergence against tabular Linear CFR, and which average strategy to grade",
        blurb=(
            "Deep CFR replaces the regret table of external-sampling MCCFR with advantage networks, refit every "
            "iteration on reservoir-sampled counterfactual regrets. Mini-drawmaha has "
            f"{infosets:,} information sets, few enough for tabular Linear CFR to store and for an exact best-response "
            "walk to grade any strategy, so the network's exploitability is measured against the table's at equal "
            f"hands per seat. Every run here uses seed {config['seed']} and K = {config['walks']:,} traversals per seat "
            "per iteration."
        ),
        experiments=(convergence(), averages()),
    )
