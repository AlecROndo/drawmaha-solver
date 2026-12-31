"""Variance reduction: what a VR-MCCFR baseline removes from a sampled regret, by how it is keyed.

External-sampling MCCFR samples the chance cards and the opponent's actions,
so every regret it stores is unbiased and noisy. VR-MCCFR (Schmid et al.,
AAAI 2019) subtracts a baseline, a control variate, from each sampled return.
Mini-drawmaha is too large for a baseline per history, so the baseline is
kept per bucket, and the area argues four things in order:

- `baselines`: how much of a sampled regret's variance any baseline could
  remove, by stage of the hand, and how much of that each bucket key and
  each update rule leaves behind;
- `vr-mccfr`: what the best of those keys does to exploitability in the
  tabular solver over three paired seeds, at equal hands and at equal
  training time, with Leduc as the game where a per-history key fits;
- `vr-targets`: what the same baseline does to the sampled regrets Deep
  CFR's advantage network is fitted to, and to one refit on them;
- `vr-deep`: what it does to exploitability when Deep CFR is trained with it
  from the first iteration, over three paired seeds.

Every number is read from `figures/rung3/vr/` (the records of
`scripts/minidrawmaha/vr_ceiling.py`, `vr_analysis.py`, `vr_leduc.py` and
`scripts/deepcfr/vr_labels.py`) and `figures/rung4/vr/` (the Deep CFR runs'
grades, `scripts/deepcfr/targeting_experiment.py --tier net`), plus the refit
configuration from rung 4's ÷ √pot run.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from .papers import DEEP_CFR, VR_MCCFR
from .schema import Area, Axis, Experiment, Figure, Series, Stat, load

VR = "figures/rung3/vr/"
STAGES = ("round 1", "draw", "round 2")
# The frozen strategies the variance was measured under, by file-name tail, in hands order.
STRATEGIES = ("t10-100k-hands", "t200-2m-hands", "lcfr-20m-hands")
EARLY = STRATEGIES[0]

UPPER = {tail: f"{VR}ceiling-{tail}.json" for tail in STRATEGIES}
DECAY = {tail: f"{VR}schemes-{tail}.json" for tail in STRATEGIES}
MEAN = {tail: f"{VR}schemes-mean-{tail}.json" for tail in STRATEGIES}
EXACT_HAND = {tail: f"{VR}schemes-hero-{tail}.json" for tail in STRATEGIES}
WARMER = (f"{VR}schemes-mean-warm80000-{EARLY}.json", f"{VR}schemes-mean-warm200000-{EARLY}.json")
WARMER_SIGNED = f"{VR}schemes-mean-folded-warm80000-{EARLY}.json"

TABULAR = f"{VR}verdict-vr_class.json"
TABULAR_SIGNED = f"{VR}folded/verdict-vr_class.json"
LEDUC = f"{VR}leduc-lcfr-linear.json"
LEDUC_SIGNED = f"{VR}leduc-lcfr-linear-folded.json"

SEEDS = (0, 1, 2)
TARGETS = tuple(f"{VR}labels-s{seed}.json" for seed in SEEDS)
TARGETS_SIGNED = tuple(f"{VR}labels-folded-s{seed}.json" for seed in SEEDS)
REFIT_CONFIG = "figures/rung4/pot_0.5-256x4-s16000-lr5e-4.json"

# The Deep CFR runs trained with and without the baseline: one grade file per arm per seed.
DEEP = {
    arm: tuple(f"figures/rung4/vr/net-{arm}-s{seed}.json" for seed in SEEDS) for arm in ("none", "vr_class")
}

EXPLOITABILITY = Axis("exploitability, chips per hand (lower is better ↓)", "log", "lower")
HANDS = Axis("hands per seat", "log")
STAGE_AXIS = Axis("stage of the hand whose regret is sampled", "band")
LEFT_AXIS = Axis(
    "variance left below the information set, % of the plain walk's (lower is better ↓)", "linear", "lower"
)



# ------------------------------------------------------------------ small readers


def mean(values: Iterable[float]) -> float:
    """The arithmetic mean of a non-empty run of numbers."""
    values = list(values)
    return sum(values) / len(values)


def span(values: Iterable[float], unit: str = "%") -> str:
    """A set of numbers as the range a sentence prints: `[14.7, 15.9]` → '15–16%'.

    Both ends are rounded to whole numbers; a range whose ends round to the
    same number prints once.
    """
    values = list(values)
    low, high = f"{min(values):.0f}", f"{max(values):.0f}"
    return f"{low}{unit}" if low == high else f"{low}–{high}{unit}"


def hands(count: float) -> str:
    """A hand count as the map writes it: 100000 → '100k', 2000000 → '2M'."""
    return f"{count / 1_000_000:g}M" if count >= 1_000_000 else f"{count / 1_000:g}k"


def strategy_hands(record: dict) -> int:
    """How many hands per seat the frozen strategy of a variance record had trained for.

    In: a record whose `sigma` names a mark of the tabular run (iteration ×
    walks per seat) or a rung-3 Linear CFR checkpoint (iteration × hands per
    iteration). Out: the hand count the series labels print.
    """
    sigma = record["sigma"]
    if sigma["kind"] == "mark":
        return sigma["t"] * sigma["walks"]
    return sigma["iteration"] * sigma["workers"]


def walks_per_iteration() -> int:
    """Walks per seat per iteration of the tabular runs, read from the plain run's own record."""
    return load(MEAN[EARLY])["sigma"]["walks"]


def left(path: str, key: str) -> tuple[float, ...]:
    """Per stage, the below-information-set variance a keyed store leaves, as a percentage of the plain walk's.

    In: a re-walk record and the key's name in it (`row`, `class`, `both`,
    `hero`). Out: three percentages in `STAGES` order; 100 is no baseline,
    0 a perfect one.
    """
    by_stage = load(path)["by_stage"]
    return tuple(100 * by_stage[stage]["residual_share"][key] for stage in STAGES)


def slashed(values: Sequence[float]) -> str:
    """Three per-stage percentages as one phrase: '102 / 93 / 51%'."""
    return " / ".join(f"{value:.0f}" for value in values) + "%"


def bars(name: str, values: Sequence[float], tone: int) -> Series:
    """One group of bars over the three stages, in `STAGES` order."""
    return Series(name, tuple(zip(STAGES, values, strict=True)), tone)


def require(holds: bool, claim: str) -> None:
    """Refuse to build the area when a sentence written in words has stopped being true of the files.

    In: a condition computed from loaded values and the claim it backs. A
    comparison stated without a number ("lower in every seed") has no
    f-string to keep it honest, so it is checked here instead.
    """
    if not holds:
        raise ValueError(f"research map: variance: the files no longer say that {claim}")


# ------------------------------------------------------------------ baselines


def removable(tail: str) -> tuple[float, ...]:
    """Per stage, the percentage of a sampled regret's variance that sits below the information set.

    Var(r) less the variance across opponent hands of the conditional mean
    E[r | hand], over Var(r), pooled over the stage's measured information
    sets: the most any baseline at the sampled nodes could remove.
    """
    by_stage = load(UPPER[tail])["by_stage"]
    return tuple(100 * by_stage[stage]["share_removable"] for stage in STAGES)


def source_share(stage: str, source: str) -> list[float]:
    """One sampled source's share of a stage's variance, in percent, at each of the three strategies."""
    return [100 * load(UPPER[tail])["by_stage"][stage]["source_shares"][source] for tail in STRATEGIES]


def baselines() -> Experiment:
    """How the baseline is keyed: the removable share by stage, and what each key and update rule leaves of it."""
    upper = {tail: removable(tail) for tail in STRATEGIES}
    at = {tail: hands(strategy_hands(load(UPPER[tail]))) for tail in STRATEGIES}
    early_stages = [share for shares in upper.values() for share in shares[:2]]
    last_stage = [shares[2] for shares in upper.values()]

    study = load(MEAN[EARLY])
    row, hand_class, both = (left(MEAN[EARLY], key) for key in ("row", "class", "both"))
    exact = left(EXACT_HAND[EARLY], "hero")
    decayed = left(DECAY[EARLY], "class")
    warmer = [(load(path)["warm_walks"], left(path, "class")) for path in WARMER]
    signed = left(WARMER_SIGNED, "class")
    inflation = [
        value / 100 for tail in STRATEGIES for key in ("class", "both") for value in left(DECAY[tail], key)[:2]
    ]
    later_keys = (("row", MEAN), ("class", MEAN), ("both", MEAN), ("hero", EXACT_HAND))
    later_least = min(
        value for tail in STRATEGIES[1:] for key, path in later_keys for value in left(path[tail], key)[:2]
    )
    later_class = [left(MEAN[tail], "class")[2] for tail in STRATEGIES[1:]]
    alpha = load(LEDUC)["alpha"]
    trained = [100 - cut for cut in variance_cut(TARGETS, "round 1")]
    trained_at = hands(load(TARGETS[0])["mark"] * walks_per_iteration())
    measured = load(UPPER[EARLY])
    require(
        all(max(source_share("round 2", source)) == 0 for source in ("board_card", "opponent_draws", "hero_draws")),
        "the opponent's action is the only node sampled below a round-2 information set",
    )

    by_key = Figure(
        title=(
            f"The hand-class key leaves {hand_class[2]:.0f}% of round 2's removable variance; "
            f"the exact-hand key leaves {exact[0]:.0f}% of round 1's"
        ),
        kind="bars",
        x=STAGE_AXIS,
        y=LEFT_AXIS,
        series=(
            bars("opponent information set", row, 1),
            bars("public node × hand class", hand_class, 2),
            bars("information set at decisions, class at chance", both, 3),
            bars("exact own hand", exact, 4),
        ),
        sources=(MEAN[EARLY], EXACT_HAND[EARLY]),
        note=(
            f"100% is the walk with no baseline. Frozen strategy at {at[EARLY]} hands, running-mean update, "
            f"{study['warm_walks']:,} warm-up walks per seat, {study['deals']} deals re-walked "
            f"{study['rewalks']} times."
        ),
    )
    bound = Figure(
        title=(
            f"{span(early_stages)} of a sampled regret's variance in round 1 and the draw is removable by a baseline; "
            f"in round 2, {span(last_stage)}"
        ),
        kind="bars",
        x=STAGE_AXIS,
        y=Axis("share of the sampled regret's variance sampled below the information set, %"),
        series=tuple(
            bars(f"strategy at {at[tail]} hands", upper[tail], tone)
            for tail, tone in zip(STRATEGIES, (1, 3, 4), strict=True)
        ),
        sources=tuple(UPPER.values()),
        note=(
            "Var(r) − Var over opponent hands of E[r | hand], as a share of Var(r): the upper bound for any "
            f"baseline. {measured['per_stage']} information sets per stage per seat drawn by arrival, "
            f"{measured['playouts']} play-outs each."
        ),
    )
    by_rule = Figure(
        title=(
            f"Hand-class key: the α = {alpha} decay leaves {decayed[0]:.0f}% of round 1's variance, "
            f"the running mean {warmer[-1][1][0]:.0f}% after {warmer[-1][0]:,} walks"
        ),
        kind="bars",
        x=STAGE_AXIS,
        y=LEFT_AXIS,
        series=(
            bars(f"decaying average, {study['warm_walks']:,} walks", decayed, 1),
            bars(f"running mean, {study['warm_walks']:,} walks", hand_class, 2),
            bars(f"running mean, {warmer[0][0]:,} walks", warmer[0][1], 3),
            bars(f"running mean, {warmer[1][0]:,} walks", warmer[1][1], 4),
        ),
        sources=(DECAY[EARLY], MEAN[EARLY], *WARMER),
        note=(
            "Same frozen strategy and deals as the first figure; walks are warm-up walks per seat. 100% is no baseline."
        ),
    )
    return Experiment(
        id="baselines",
        headline=(
            f"Keyed by hand class, {hand_class[2]:.0f}% of round 2's removable variance is left; "
            f"keyed by exact hand, {exact[0]:.0f}% of round 1's"
        ),
        follows=("targeted",),
        title="Baseline keying by bucket",
        method="VR-MCCFR control variates in external-sampling MCCFR: four bucket keys, two update rules",
        what=(
            "A VR-MCCFR baseline b replaces the return û sampled at a chance or opponent node with "
            "Σₒ qₒ·bₒ + (û − b_sampled), which is unbiased for any b fixed before the draw. Mini-drawmaha is too "
            "large for one b per history, so b is stored per bucket. Four keys were compared under frozen strategies "
            "of Linear CFR runs: the opponent's information set and action (decision nodes only); public node × each "
            "seat's hand class × outcome (every sampled node), a hand class being the category of the hole cards "
            "alone and with the board; the first at decisions with the second at chance nodes; and public node × the "
            "traverser's exact hole cards and discard × outcome. Each store was warmed on "
            f"{study['warm_walks']:,} walks per seat, then {study['deals']} deals were re-walked {study['rewalks']} "
            "times each with and without it. Both hands are fixed in a re-walk, so the variance of an information "
            "set's regret across re-walks is the part sampled below it."
        ),
        result=(
            f"Upper bound: by the law of total variance, {span(early_stages)} of a sampled regret's variance in "
            "round 1 and the draw is sampled below the traverser's information set, where a baseline acts, and "
            f"{span(last_stage)} in round 2 ("
            + ", ".join(f"{upper[tail][2]:.0f}% at {at[tail]} hands" for tail in STRATEGIES)
            + f"). Of that removable part, at the {at[EARLY]}-hand strategy with a running-mean update, the "
            f"opponent-information-set key leaves {slashed(row)} in round 1 / draw / round 2, the hand-class key "
            f"{slashed(hand_class)}, their combination {slashed(both)} and the exact-hand key {slashed(exact)}. "
            f"Warming the hand-class store on {warmer[0][0]:,} and {warmer[1][0]:,} walks brings it to "
            f"{slashed(warmer[0][1])} and {slashed(warmer[1][1])}. Under the exponentially decaying average of "
            f"Schmid et al. (α = {alpha}) the same key leaves {decayed[0]:.0f}% and {decayed[1]:.0f}% in round 1 and "
            f"the draw; across the three strategies the two keys that use hand classes read "
            f"{min(inflation):.1f}–{max(inflation):.1f}× the plain variance there. At the {at[STRATEGIES[1]]}- and "
            f"{at[STRATEGIES[2]]}-hand strategies, after the same {study['warm_walks']:,} walks, every key leaves at "
            f"least {later_least:.0f}% in round 1 and the draw, and the hand-class key leaves {later_class[0]:.0f}% "
            f"and {later_class[1]:.0f}% in round 2."
        ),
        why=(
            (
                "The key trades resolution against samples per bucket: a bucket's stored mean is itself an estimate and "
                "the correction adds its error back, so a key removes variance only where its buckets predict the return "
                "and are visited often enough. The exact-hand key resolves what a card does to the traverser's hand and "
                "has far more positions than the warm-up has samples, so it adds variance. The opponent-information-set "
                "key is exact about the opponent and keeps nothing at chance nodes; in round 1 the opponent's action "
                f"carries {span(source_share('round 1', 'opponent_actions'))} of the variance, against "
                f"{span(source_share('round 1', 'board_card'))} for the board card and "
                f"{span(source_share('round 1', 'hero_draws'))} for the traverser's replacement card (each sampled "
                "alone; they interact and do not sum to the removable share). In round 2 the opponent's action is the "
                "only node left to sample and the opponent's hidden hand holds the rest."
            ),
            (
                f"The α = {alpha} decay suits a per-history baseline, where successive samples at a position estimate "
                "one value. In a bucket pooling many hands, half of b is the last sample of an unrelated hand and "
                "subtracting it adds that sample's variance; the running mean averages it out and improves as the store "
                "fills. The hand-class key names no seat, so both seats' walks wrote opposite-sign values to a chance "
                "position and its mean was pulled toward zero; storing chips to seat 0 and negating for seat 1 moves "
                f"the {warmer[0][0]:,}-walk reading from {slashed(warmer[0][1])} to {slashed(signed)}. A store trained "
                f"for {trained_at} hands reads {span(trained)} of the plain run's variance in round 1. The "
                "frozen-strategy measurements use one seed's strategies."
            ),
        ),
        status="SETTLED",
        date="2026-12-20",
        figures=(by_key, bound, by_rule),
        cites=(VR_MCCFR,),
        stats=(
            Stat(span(early_stages), "of a sampled regret's variance is removable in round 1 and the draw"),
            Stat(span(last_stage), "is removable in round 2, where the opponent's hidden hand holds the rest"),
            Stat(
                f"{min(inflation):.1f}–{max(inflation):.1f}×",
                f"the plain variance under the α = {alpha} decay with hand-class buckets, round 1 and draw",
            ),
        ),
    )


# ------------------------------------------------------------------ vr-mccfr


def gain_series(path: str, name: str, tone: int) -> Series:
    """The baselined run's gain over plain sampling at every mark, as a line with its seed range.

    In: a comparison record (`by_mark[t].gains` per seed, a fraction of the
    plain run's exploitability). Out: the seed mean in percent against hands
    per seat, with the lowest and highest seed as the band.
    """
    record, walks = load(path), walks_per_iteration()
    marks = [(t * walks, record["by_mark"][str(t)]) for t in record["marks"]]
    return Series(
        name,
        tuple((x, 100 * mark["mean_gain"]) for x, mark in marks),
        tone,
        tuple((x, 100 * min(mark["gains"].values()), 100 * max(mark["gains"].values())) for x, mark in marks),
    )


def curve(path: str, side: str, name: str, tone: int) -> Series:
    """One run's exploitability at every mark: the mean of three seeds, with their range as the band.

    `side` is 'a' for the baselined run and 'b' for plain sampling, the
    comparison record's own names.
    """
    record, walks = load(path), walks_per_iteration()
    marks = [(t * walks, list(record["by_mark"][str(t)][side].values())) for t in record["marks"]]
    return Series(
        name,
        tuple((x, mean(values)) for x, values in marks),
        tone,
        tuple((x, min(values), max(values)) for x, values in marks),
    )


def lower_from(record: dict) -> int:
    """The first mark from which the baselined run is lower than the plain one in every seed at every later mark."""
    marks = record["marks"]
    lower = {t: record["by_mark"][str(t)]["lower_in_every_pair"] for t in marks}
    return next(t for i, t in enumerate(marks) if all(lower[u] for u in marks[i:]))


def leduc_gains(path: str) -> dict[int, list[float]]:
    """Leduc: at each mark, each seed's gain of the baselined walk over the plain one.

    In: a Leduc record (`arms.plain` and `arms.vr`, seed → mark →
    exploitability). Out: mark → one gain per seed, in percent of the plain
    walk's exploitability, the same definition as the tabular comparison's.
    """
    record = load(path)
    plain, baselined = record["arms"]["plain"], record["arms"]["vr"]

    def gain(seed: str, t: int) -> float:
        reference = plain[seed][str(t)]["exploitability"]
        return 100 * (reference - baselined[seed][str(t)]["exploitability"]) / reference

    return {t: [gain(seed, t) for seed in plain] for t in record["marks"]}


def leduc_curve(arm: str, name: str, tone: int) -> Series:
    """One Leduc arm's exploitability at every mark: the mean of its seeds, with their range as the band."""
    record = load(LEDUC_SIGNED)
    seeds = record["arms"][arm].values()
    marks = [(t, [by_mark[str(t)]["exploitability"] for by_mark in seeds]) for t in record["marks"]]
    return Series(
        name,
        tuple((t, mean(values)) for t, values in marks),
        tone,
        tuple((t, min(values), max(values)) for t, values in marks),
    )


def vr_mccfr() -> Experiment:
    """The class-keyed running-mean baseline in tabular external-sampling Linear CFR, three paired seeds."""
    record, signed, walks = load(TABULAR), load(TABULAR_SIGNED), walks_per_iteration()
    gain = {t: 100 * record["by_mark"][str(t)]["mean_gain"] for t in record["marks"]}
    signed_gain = {t: 100 * signed["by_mark"][str(t)]["mean_gain"] for t in signed["marks"]}
    peak, last, primary = max(gain, key=gain.get), record["marks"][-1], record["primary"]["t"]
    first = lower_from(record)
    seeds = len(record["primary"]["seeds"])
    level = {t: {side: mean(record["by_mark"][str(t)][side].values()) for side in "ab"} for t in (primary, last)}
    equal_time = record["equal_clock"]
    slower = 1 / equal_time["scale"]

    leduc, leduc_before = leduc_gains(LEDUC_SIGNED), leduc_gains(LEDUC)
    leduc_marks = load(LEDUC_SIGNED)["marks"]
    leduc_from = next(t for i, t in enumerate(leduc_marks) if all(min(leduc[u]) > 0 for u in leduc_marks[i:]))
    leduc_span = span(mean(leduc[t]) for t in leduc_marks if t >= leduc_from)
    leduc_before_best = max(mean(leduc_before[t]) for t in leduc_marks if t >= leduc_from)

    plain_curve = curve(TABULAR, "b", "external-sampling LCFR", 1)
    baselined_curve = curve(TABULAR, "a", "with the class-keyed baseline", 2)
    seed_spread = max(100 * (high - low) / low for run in (plain_curve, baselined_curve) for _, low, high in run.band)

    curves = Figure(
        title=(
            f"The class-keyed baseline lowers exploitability {gain[primary]:.0f}% at {hands(primary * walks)} hands "
            f"and {gain[last]:.0f}% at {hands(last * walks)}"
        ),
        kind="line",
        x=HANDS,
        y=EXPLOITABILITY,
        series=(plain_curve, baselined_curve),
        sources=(TABULAR, MEAN[EARLY]),
        note=(
            f"Mean of {seeds} paired seeds; the shaded range spans the seeds, which differ by at most "
            f"{seed_spread:.1f}% at any mark. Exact best response to the average strategy."
        ),
    )
    gains = Figure(
        title=(
            f"The gain peaks at {gain[peak]:.0f}% near {hands(peak * walks)} hands and falls to {gain[last]:.0f}% "
            f"at {hands(last * walks)}"
        ),
        kind="line",
        x=HANDS,
        y=Axis("reduction in exploitability against plain sampling, % (higher is better ↑)", "linear", "higher"),
        series=(
            gain_series(TABULAR, "class-keyed baseline", 2),
            gain_series(TABULAR_SIGNED, "same, sign-corrected chance positions", 3),
        ),
        sources=(TABULAR, TABULAR_SIGNED, MEAN[EARLY]),
        note=f"Mean of {seeds} paired seeds at equal hands; the band is their range.",
    )
    control = Figure(
        title=f"Leduc, a baseline per history: the same walk gains {leduc_span} from {leduc_from:,} hands on",
        kind="line",
        x=HANDS,
        y=EXPLOITABILITY,
        series=(
            leduc_curve("plain", "external-sampling LCFR", 1),
            leduc_curve("vr", "with a per-history baseline", 2),
        ),
        sources=(LEDUC_SIGNED,),
        note=(
            f"Leduc poker, one walk per seat per iteration, decaying average with α = {load(LEDUC_SIGNED)['alpha']}; "
            f"mean of {len(load(LEDUC_SIGNED)['arms']['vr'])} seeds, the band is their range."
        ),
    )
    return Experiment(
        id="vr-mccfr",
        title="VR-MCCFR, tabular",
        method="VR-MCCFR with a class-keyed running-mean baseline in external-sampling Linear CFR",
        what=(
            f"External-sampling MCCFR with Linear CFR weighting on the full mini-drawmaha table, {walks:,} walks per "
            "seat per iteration, with and without the baseline keyed by public node × each seat's hand class × "
            "outcome. The store is a running mean, updated between iterations so every walk of an iteration reads "
            f"the same b. The {seeds} seeds are paired: the baseline reads the random stream and does not consume it, "
            "so both runs are dealt the same hands. The average strategy is graded by exact best response at "
            f"{len(record['marks'])} marks to {hands(last * walks)} hands per seat."
        ),
        result=(
            f"At equal hands the baselined run is lower in every seed from {hands(first * walks)} hands on: "
            + ", ".join(f"{gain[t]:.1f}% at {hands(t * walks)}" for t in record["marks"] if t >= first)
            + f". At {hands(primary * walks)} hands that is {level[primary]['a']:.3f} against "
            f"{level[primary]['b']:.3f} chips per hand, at {hands(last * walks)} hands {level[last]['a']:.3f} against "
            f"{level[last]['b']:.3f}. A baselined iteration takes {slower:.2f}× the time of a plain one. In the "
            f"training time plain sampling needs for {hands(primary * walks)} hands the baselined run completes "
            f"{equal_time['t_equal'] * walks:,.0f} hands, where its interpolated exploitability is "
            f"{-100 * equal_time['mean_gain']:.1f}% higher, in "
            f"{seeds - equal_time['lower_pairs']} of {seeds} seeds."
        ),
        why=(
            (
                "With an empty store b = 0 and the walk is plain MCCFR, so the first iteration's gain is exactly "
                f"{gain[record['marks'][0]]:.0f}; the gain then grows as the running means fill. In this solver "
                "exploitability follows the number of sampled hands, so a per-sample variance cut of share s is worth "
                "at most the plain curve read at hands / (1 − s). The repository records the fade after "
                f"{hands(peak * walks)} hands without isolating its cause; the removable share in round 2 falling as "
                "the strategy trains (Baseline keying by bucket) is consistent with it. In the tabular solver the walk "
                f"is the whole iteration, so a {slower:.2f}× cost per iteration cancels the gain; in Deep CFR the "
                "network refit dominates an iteration, which is the setting the next two experiments look at."
            ),
            (
                "Leduc is small enough for the baseline per history that Schmid et al. use. There the same walk gains "
                f"{leduc_span} from {leduc_from:,} hands on, every seed lower at each of those marks, against "
                f"{span(gain[t] for t in record['marks'] if t >= first)} with hand-class buckets here. The two games "
                "differ, so this locates the gap without proving the bucket key is its cause. The sign correction at "
                "chance positions shared by both seats matters with a per-history key (before it the Leduc gain was at "
                f"most {leduc_before_best:.0f}%) and little with hand classes: {signed_gain[primary]:.1f}% against "
                f"{gain[primary]:.1f}% at {hands(primary * walks)} hands, {signed_gain[last]:.1f}% against "
                f"{gain[last]:.1f}% at {hands(last * walks)}."
            ),
        ),
        status="WIN",
        headline="Lower exploitability at equal hands, no gain at equal training time",
        date="2026-12-21",
        figures=(curves, gains, control),
        cites=(VR_MCCFR,),
        stats=(
            Stat(
                f"−{gain[primary]:.0f}%",
                f"exploitability at {hands(primary * walks)} hands per seat, {seeds} seeds",
            ),
            Stat(f"−{gain[peak]:.0f}%", f"at {hands(peak * walks)} hands, the largest gain"),
            Stat(f"{slower:.2f}×", "time per iteration against plain sampling"),
        ),
        follows=("baselines",),
        seeds=seeds,
    )


# ------------------------------------------------------------------ vr-targets


def target_variance(path: str, run: str, stage: str) -> float:
    """The variance of a stored regret sampled at one stage, chips², under one run's strategy at the mark.

    `run` is 'none' (plain sampling) or 'vr' (the baselined run with its
    trained store). The pooled re-walk variance of fixed deals, both hands
    held, so it is the noise a regret target carries from below the
    information set.
    """
    return load(path)["noise"][run][stage]["mean_spread"]


def relative_variance(paths: Sequence[str], run: str, stage: str) -> float:
    """The seed mean of one run's target variance at a stage, in percent of the plain run's (plain reads 100)."""
    return mean(100 * target_variance(path, run, stage) / target_variance(path, "none", stage) for path in paths)


def variance_cut(paths: Sequence[str], stage: str) -> list[float]:
    """Per seed, how much lower the baselined run's target variance is at a stage, in percent of the plain run's."""
    return [100 * (1 - target_variance(path, "vr", stage) / target_variance(path, "none", stage)) for path in paths]


def refit(path: str, run: str, share: float) -> float:
    """The exploitability of the strategy one network refit produces from `share` of a run's advantage memory."""
    return next(entry["exploitability"] for entry in load(path)["refits"][run] if entry["share"] == share)


def refit_gain(paths: Sequence[str], share: float) -> list[float]:
    """Per seed, how much lower the refit on the baselined memory grades than the refit on the plain one, in percent."""
    return [100 * (1 - refit(path, "vr", share) / refit(path, "none", share)) for path in paths]


def vr_targets() -> Experiment:
    """The class-keyed baseline on the regret targets an advantage network is fitted to, and one refit on them."""
    walks = walks_per_iteration()
    mark = load(TARGETS[0])["mark"]
    shares = [entry["share"] for entry in load(TARGETS[0])["refits"]["none"]]
    full, part = max(shares), min(shares)
    config = next(iter(load(REFIT_CONFIG).values()))["config"]
    if config["pot_power"] != 0.5:
        raise ValueError(f"{REFIT_CONFIG} is not the ÷ √pot configuration the refit used")
    rows = mean(sum(next(e["rows"] for e in load(path)["refits"]["none"] if e["share"] == full)) for path in TARGETS)
    tabular_gain = 100 * load(TABULAR)["by_mark"][str(mark)]["mean_gain"]

    cut = {stage: variance_cut(TARGETS, stage) for stage in STAGES}
    cut_signed = {stage: variance_cut(TARGETS_SIGNED, stage) for stage in STAGES}
    gain = {share: refit_gain(TARGETS, share) for share in (full, part)}
    gain_signed = {share: refit_gain(TARGETS_SIGNED, share) for share in (full, part)}
    # Which files, and which run inside them, each bar group reads: the sign-corrected
    # store is the `vr` run of its own files.
    memories = {"none": (TARGETS, "none"), "vr": (TARGETS, "vr"), "signed": (TARGETS_SIGNED, "vr")}
    graded = {
        (name, share): [refit(path, run, share) for path in paths]
        for name, (paths, run) in memories.items()
        for share in (full, part)
    }
    seeds = len(TARGETS)
    part_name = f"{part:.0%} of the rows"
    require(
        all(g > 0 for gains in (gain, gain_signed) for share in (full, part) for g in gains[share]),
        "the refit on a baselined memory grades lower in every seed at both sizes, with either store",
    )
    require(
        all(small > whole for small, whole in zip(gain[part], gain[full], strict=True)),
        "the refit gain is larger on the smaller memory in every seed",
    )
    require(
        all(after > before for after, before in zip(cut_signed["round 1"], cut["round 1"], strict=True)),
        "the sign correction lowers round 1's target variance further in every seed",
    )

    variance = Figure(
        title=(
            f"Under the trained store a regret target's variance is {span(cut['round 1'])} lower in round 1 and "
            f"{span(cut['draw'])} lower in the draw"
        ),
        kind="bars",
        x=STAGE_AXIS,
        y=Axis("regret-target variance, % of the plain run's (lower is better ↓)", "linear", "lower"),
        series=(
            bars("plain sampling", [relative_variance(TARGETS, "none", stage) for stage in STAGES], 1),
            bars("class-keyed baseline", [relative_variance(TARGETS, "vr", stage) for stage in STAGES], 2),
            bars(
                "same, sign-corrected chance positions",
                [relative_variance(TARGETS_SIGNED, "vr", stage) for stage in STAGES],
                3,
            ),
        ),
        sources=(*TARGETS, *TARGETS_SIGNED),
        note=(
            f"Mean of {seeds} seeds at {hands(mark * walks)} hands; fixed deals re-walked under each run's own "
            "strategy, the baselined runs with their trained stores."
        ),
    )
    refits = Figure(
        title=(
            f"One refit on the baselined run's targets grades {span(gain[full])} lower, and {span(gain[part])} "
            f"lower on {part_name}"
        ),
        kind="bars",
        x=Axis("share of the advantage memory the network is fitted to", "band"),
        y=Axis("exploitability, chips per hand (lower is better ↓)", "linear", "lower"),
        series=tuple(
            Series(
                name,
                (("full memory", mean(graded[(run, full)])), (part_name, mean(graded[(run, part)]))),
                tone,
            )
            for run, name, tone in (
                ("none", "plain sampling", 1),
                ("vr", "class-keyed baseline", 2),
                ("signed", "same, sign-corrected chance positions", 3),
            )
        ),
        sources=(*TARGETS, *TARGETS_SIGNED),
        note=(
            f"Mean of {seeds} seeds, one refit each; exact best response to the regret-matched strategy of the "
            "fitted network."
        ),
    )
    return Experiment(
        id="vr-targets",
        title="Baselined regret targets",
        method="VR-MCCFR baseline on the sampled regrets Deep CFR's advantage network is fitted to",
        what=(
            "Deep CFR fits its advantage network to the sampled regrets its walks store, so a baseline reaches the "
            f"network through the variance of those targets. At {hands(mark * walks)} hands of the plain and the "
            f"baselined tabular runs ({seeds} seeds each), two things were measured. First, the variance of a "
            "stored regret by stage, re-walking fixed deals under each run's strategy and, for the baselined run, "
            f"its trained store. Second, one refit of the advantage network of the Deep CFR runs ({config['depth']} × "
            f"{config['width']}, {config['steps']:,} Adam steps, targets ÷ √pot) on each run's advantage memory "
            f"(about {rows / 1_000_000:.1f}M stored regret vectors in the plain run), and on a uniform "
            f"{part:.0%} of it, with the regret-matched strategy graded by exact best response."
        ),
        result=(
            f"Target variance under the trained store is {span(cut['round 1'])} lower in round 1, "
            f"{span(cut['draw'])} in the draw and {span(cut['round 2'])} in round 2 across seeds. The refit on the "
            f"baselined run's memory grades {span(gain[full])} lower ({min(graded[('vr', full)]):.2f}–"
            f"{max(graded[('vr', full)]):.2f} against {min(graded[('none', full)]):.2f}–"
            f"{max(graded[('none', full)]):.2f} chips per hand) and {span(gain[part])} lower on {part_name}, lower "
            f"in every seed at both sizes. With the sign-corrected store the variance is "
            f"{span(cut_signed['round 1'])} / {span(cut_signed['draw'])} / {span(cut_signed['round 2'])} lower by "
            f"stage and the refit {span(gain_signed[full])} lower on the full memory and {span(gain_signed[part])} "
            f"on {part_name}."
        ),
        why=(
            (
                "A squared-error fit converges to the conditional mean of its targets, so target variance is pure "
                "estimation noise: with a fixed number of stored samples per information set, a lower-variance target "
                "gives a closer fit, and the fewer the samples the more it matters. The larger gain on "
                f"{part_name} in every seed has that shape. The round-2 reading rests on few re-walk visits per "
                "information set and varies most across seeds."
            ),
            (
                "What is not established: the two memories come from different runs. At this mark the baselined run's "
                f"own average strategy is already {tabular_gain:.0f}% less exploitable, so the refit compares targets "
                "that are both lower in variance and sampled under a different sequence of strategies. A refit on one "
                "run's samples with and without the correction was not run, so the result is one refit per seed on "
                "tabular-run memories. Deep CFR trained with the baseline from the first iteration (the next "
                "experiment) does not show the gain. The sign correction lowers the target variance further in "
                "round 1 and does not change the refit's direction."
            ),
        ),
        status="WIN",
        headline=(
            f"Target variance {span(cut['round 1'])} lower in round 1; one refit {span(gain[full])} better, "
            "strategies not held fixed"
        ),
        date="2026-12-21",
        figures=(variance, refits),
        cites=(VR_MCCFR, DEEP_CFR),
        stats=(
            Stat(span(cut["round 1"]), "lower regret-target variance in round 1 under the trained store"),
            Stat(span(gain[full]), "lower exploitability from one refit on the full memory"),
            Stat(span(gain[part]), f"lower from one refit on {part_name}"),
        ),
        follows=("vr-mccfr",),
        seeds=seeds,
    )


# ------------------------------------------------------------------ vr-deep


def deep_grades(arm: str, column: str) -> dict[int, list[float]]:
    """One arm's exploitability in the Deep CFR runs: hands per seat → one grade per seed, in `SEEDS` order.

    `arm` is 'none' (plain sampling) or 'vr_class' (the baselined walk);
    `column` is what was graded: 'exact' (the average over every iteration's
    network), 'pi' (one network fitted to that average) or 'current'. Every
    curve, gain and sentence of `vr_deep` is read through here.
    """
    by_seed = []
    for path in DEEP[arm]:
        entries = [entry for key, entry in load(path).items() if key.endswith(f"/{column}")]
        by_seed.append({entry["hands_per_seat"]: entry["exploitability"] for entry in entries})
    return {count: [grades[count] for grades in by_seed] for count in sorted(by_seed[0])}


def deep_gains(column: str) -> dict[int, list[float]]:
    """Per hand count, each seed's reduction in exploitability with the baseline, in percent of the plain run's.

    Positive is better with the baseline. Paired by seed, the same
    definition as the tabular comparison's `gains`.
    """
    plain, baselined = deep_grades("none", column), deep_grades("vr_class", column)
    return {
        count: [100 * (1 - after / before) for before, after in zip(plain[count], baselined[count], strict=True)]
        for count in plain
    }


def seed_line(by_hands: dict[int, list[float]], name: str, tone: int) -> Series:
    """Seed values by hand count as one line: their mean, with the lowest and highest seed as the band."""
    return Series(
        name,
        tuple((count, mean(values)) for count, values in by_hands.items()),
        tone,
        tuple((count, min(values), max(values)) for count, values in by_hands.items()),
    )


def vr_deep() -> Experiment:
    """Deep CFR trained with the class-keyed baseline from the first iteration, against plain Deep CFR, three seeds."""
    plain, baselined = deep_grades("none", "exact"), deep_grades("vr_class", "exact")
    gain, fitted = deep_gains("exact"), deep_gains("pi")
    marks = list(gain)
    last, middle = marks[-1], marks[-2]
    config = next(iter(load(DEEP["vr_class"][0]).values()))["config"]
    walks, seeds = config["walks"], len(SEEDS)
    if config["pot_power"] != 0.5 or config["baseline"] != "class" or config["baseline_alpha"] is not None:
        raise ValueError(f"{DEEP['vr_class'][0]} is not the ÷ √pot run with the class-keyed running mean")

    signed = load(TABULAR_SIGNED)
    tabular = {
        count: [100 * g for g in signed["by_mark"][str(count // walks_per_iteration())]["gains"].values()]
        for count in marks
    }
    pairs = ", ".join(
        f"{after:.4f} against {before:.4f}" for after, before in zip(baselined[last], plain[last], strict=True)
    )
    lower = sum(g > 0 for g in gain[last])
    spread = 100 * (max(plain[last]) - min(plain[last])) / min(plain[last])
    objects = (("average of every network", "exact"), ("one network fitted to it (Π)", "pi"))
    require(max(abs(g) for count in marks for g in gain[count]) < 3, "no seed differs by 3% or more at any mark")
    require(mean(gain[marks[0]]) < 0 and mean(gain[middle]) < 0, "the mean is slightly worse at the first two marks")
    require(min(fitted[last]) > 0 > mean(fitted[middle]), "Π is lower in every seed at the last mark, higher before it")

    curves = Figure(
        title=f"Deep CFR reaches {mean(plain[last]):.3f} at {hands(last)} hands with the baseline and without it",
        kind="line",
        x=HANDS,
        y=EXPLOITABILITY,
        series=(seed_line(plain, "Deep CFR", 1), seed_line(baselined, "with the class-keyed baseline", 2)),
        sources=(*DEEP["none"], *DEEP["vr_class"]),
        note=f"Mean of {seeds} paired seeds, the band is their range. Exact best response to the average strategy.",
    )
    gains = Figure(
        title=(
            f"At {hands(last)} hands the same baseline gains {mean(tabular[last]):.0f}% in the table and "
            f"{mean(gain[last]):.1f}% in Deep CFR"
        ),
        kind="line",
        x=HANDS,
        y=Axis("reduction in exploitability against plain sampling, % (higher is better ↑)", "linear", "higher"),
        series=(seed_line(tabular, "tabular LCFR", 1), seed_line(gain, "Deep CFR", 2)),
        sources=(*DEEP["none"], *DEEP["vr_class"], TABULAR_SIGNED, MEAN[EARLY]),
        note=f"Mean of {seeds} paired seeds at equal hands, the band is their range.",
    )
    by_object = Figure(
        title=(
            f"At {hands(last)} hands the network fitted to the average grades {mean(fitted[last]):.0f}% lower, "
            f"the average itself {mean(gain[last]):.1f}%"
        ),
        kind="bars",
        x=Axis("the strategy graded", "band"),
        y=Axis("exploitability, chips per hand (lower is better ↓)", "linear", "lower"),
        series=tuple(
            Series(name, tuple((label, mean(deep_grades(arm, column)[last])) for label, column in objects), tone)
            for arm, name, tone in (("none", "Deep CFR", 1), ("vr_class", "with the class-keyed baseline", 2))
        ),
        sources=(*DEEP["none"], *DEEP["vr_class"]),
        note=f"Mean of {seeds} seeds. At {hands(middle)} hands the fitted network is worse with the baseline.",
    )
    return Experiment(
        id="vr-deep",
        title="VR-MCCFR in Deep CFR",
        method="Deep CFR trained on VR-MCCFR samples, with the class-keyed running-mean baseline",
        what=(
            f"Deep CFR on mini-drawmaha, trained from the first iteration to {hands(last)} hands per seat with and "
            f"without the baseline that won in the tabular solver: public node × each seat's hand class × outcome, a "
            f"running mean, sign-corrected. The network ({config['depth']} × {config['width']}, "
            f"{config['steps']:,} Adam steps per refit, targets ÷ √pot, {walks:,} walks per seat per iteration) is "
            f"the same in both, and still sees the exact hand: the hand classes key only the baseline. Each of the "
            f"{seeds} seeds is run both ways, and the average strategy is graded by exact best response at "
            f"{', '.join(hands(count) for count in marks[:-1])} and {hands(last)} hands."
        ),
        result=(
            f"No gain. At {hands(last)} hands the baselined runs grade {pairs} chips per hand, "
            f"{mean(gain[last]):.1f}% lower on average and lower in {lower} of {seeds} seeds. At "
            f"{hands(marks[0])} and {hands(middle)} hands they are {-mean(gain[marks[0]]):.1f}% and "
            f"{-mean(gain[middle]):.1f}% higher. The tabular solver gained {mean(tabular[last]):.0f}% from the same "
            f"baseline at {hands(last)} hands."
        ),
        why=(
            (
                "A likely reason, not isolated here: at these hand counts sampling noise is not what limits Deep "
                "CFR. A table row learns only from its own visits, so a quieter sample helps it directly. The "
                "advantage network fits one function to all the stored regrets, which averages much of their noise. "
                "What is left is then mostly approximation and optimization error, which a baseline does not touch. "
                "The previous experiment points the same way: its refit gained less on the full memory than on a "
                "part of it. The hand-class key also "
                "removes only part of the variance (Baseline keying by bucket)."
            ),
            (
                f"The three plain runs lie within {spread:.1f}% of each other at {hands(last)} hands, so a gain of the "
                "tabular size would show. One reading differs: the single network Π fitted to the average is "
                + ", ".join(f"{g:.1f}%" for g in fitted[last])
                + f" lower with the baseline at {hands(last)} hands ({mean(fitted[last]):.1f}% on average), but {-mean(fitted[middle]):.1f}% higher on "
                f"average at {hands(middle)}. That fit adds an error of its own, so this does not settle whether Π "
                "gains. Not tested: a finer key, more hands, or a game with more bet sizes."
            ),
        ),
        status="NULL",
        headline="The tabular gain does not carry over: level with plain Deep CFR at equal hands",
        date="2026-12-31",
        figures=(curves, gains, by_object),
        cites=(VR_MCCFR, DEEP_CFR),
        stats=(
            Stat(
                f"−{mean(gain[last]):.1f}%", f"exploitability at {hands(last)} hands per seat, {seeds} seeds"
            ),
            Stat(f"{lower} of {seeds}", "seeds lower with the baseline"),
            Stat(f"−{mean(tabular[last]):.0f}%", "the same baseline in the tabular solver, same hands"),
        ),
        follows=("vr-mccfr", "vr-targets"),
        seeds=seeds,
    )


# ------------------------------------------------------------------ the area


def area() -> Area:
    """The variance-reduction area: the bucket keys, the tabular result, the regret targets, the Deep CFR runs."""
    return Area(
        id="variance",
        name="Variance reduction",
        question="How much sampling variance a baseline can remove, by how it is keyed, and what that buys",
        blurb=(
            "External-sampling MCCFR samples the chance cards and the opponent's actions, so every regret it stores "
            "is unbiased and noisy. VR-MCCFR (Schmid et al. 2019) subtracts a baseline, a control variate, from "
            "each sampled return. Mini-drawmaha is too large for a baseline per history, so the baseline is stored "
            "per bucket. These experiments measure how much variance each bucket key removes at each stage of the "
            "hand, what the best key does to exploitability in the tabular solver, what it does to the regret targets "
            "Deep CFR's advantage network is fitted to, and whether Deep CFR trained with it does better."
        ),
        experiments=(baselines(), vr_mccfr(), vr_targets(), vr_deep()),
    )
