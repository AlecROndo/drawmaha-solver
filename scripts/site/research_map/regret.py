"""The regret-weighting area of the research map: how a sampled regret is discounted, weighted and scaled.

The area argues four things, each from committed grades of the exact
best-response walk on mini-drawmaha:

1. In tabular external-sampling MCCFR, Linear CFR and vanilla CFR end three
   to four times below CFR+ and DCFR, and DCFR lands on CFR+ because its
   discount runs on the global iteration while a row is updated only when
   it is sampled.
2. Inside Deep CFR there is no cumulative regret to take a sign from, so
   DCFR and CFR+ can only act on each stored sample's own sign; that form
   is 17 to 18 times worse than linear weighting and worsens with training.
3. Dividing each regret target by pot^k before the advantage network's
   regression leaves regret matching's strategy unchanged and moves only
   the squared-error loss's weighting across information sets; k = 1/2 and
   k = 1 both lower the plateau.
4. RTCFR+'s reward transformation, run under external sampling, moves the
   current strategy by 2 to 4% at 1M hands on one seed, and the current
   strategy is already below the linear average without it.

Files read:

- `figures/rung3/grades.json`: the four tabular rules, eight checkpoints to
  20M hands per seat, keyed `<rule>/<iteration>/<averaging column>`, and
  `uniform_random`.
- `tests/minidrawmaha/census.json`: the game's information-set counts, ante
  and stack (the smallest pot is two antes, the largest two stacks).
- `figures/rung4/rule_dcfr-256x4.json`, `rule_cfrplus-256x4.json`: the two
  per-sample rule runs; `sweep_256x4.json`: their linearly weighted control;
  `rule_sign_flips.json`: regret mass kept and cells whose sign reversed.
- `figures/rung4/sweep_256x4-s16000-lr5e-4.json` (k = 0, the control),
  `pot_0.5-256x4-s16000-lr5e-4.json`, `pot_1-256x4-s16000-lr5e-4.json` and
  `sweep_256x4-s16000.json` (k = 0 at twice the learning rate).
- `figures/rung4/exploit_by_reach_deep-exact.json` and
  `figures/rung3/exploit_by_reach.json`: exploitability per betting stage
  of the k = 0 network at 5M hands and of the LCFR table at 20M.
- `figures/rung3/friction_mini.jsonl`: every reward-transformation arm, the
  current strategy and the linear average graded at each mark to 1M hands.

Two constants are typed because no result file records them: DCFR's α = 3/2
and its negative-regret factor 1/2 (β = 0), as `regret_rules.py` sets them.
"""

from __future__ import annotations

import math
from dataclasses import replace

from .papers import DEEP_CFR, DISCOUNTED_CFR, RTCFR
from .schema import Area, Axis, Experiment, Figure, Series, Stat, load, load_jsonl

TABULAR = "figures/rung3/grades.json"
CENSUS = "tests/minidrawmaha/census.json"
RULE_RUNS = {"dcfr": "figures/rung4/rule_dcfr-256x4.json", "cfr+": "figures/rung4/rule_cfrplus-256x4.json"}
RULE_CONTROL = "figures/rung4/sweep_256x4.json"
SIGN_FLIPS = "figures/rung4/rule_sign_flips.json"
POT_RAW = "figures/rung4/sweep_256x4-s16000-lr5e-4.json"
POT_SQRT = "figures/rung4/pot_0.5-256x4-s16000-lr5e-4.json"
POT_FULL = "figures/rung4/pot_1-256x4-s16000-lr5e-4.json"
POT_RAW_FAST = "figures/rung4/sweep_256x4-s16000.json"
DEEP_BY_STAGE = "figures/rung4/exploit_by_reach_deep-exact.json"
TABLE_BY_STAGE = "figures/rung3/exploit_by_reach.json"
TRANSFORM = "figures/rung3/friction_mini.jsonl"

# DCFR as `regret_rules.py` runs it: positive cumulative regret is multiplied
# by t^α / (t^α + 1) after iteration t, negative by 1/2 (β = 0).
DCFR_ALPHA = 1.5
DCFR_NEGATIVE_FACTOR = 0.5

MILLION = 1_000_000
Curve = list[tuple[int, float]]

HANDS = Axis("hands per seat", "log")
HANDS_BAND = Axis("hands per seat", "band")
EXPLOITABILITY_LOG = Axis("exploitability, chips per hand (lower is better ↓)", "log", "lower")
EXPLOITABILITY = Axis("exploitability, chips per hand (lower is better ↓)", "linear", "lower")



# ---------------------------------------------------------------------------
# Reading the files, and the few formats every sentence shares
# ---------------------------------------------------------------------------


def hands_label(hands: int) -> str:
    """A hand count as the text prints it: 1_000_000 → '1M', 250_000 → '250k'.

    In: hands per seat. Out: the short label used in sentences, titles and
    bar categories, so a count is never typed beside the number it came with.
    """
    if hands % MILLION == 0:
        return f"{hands // MILLION}M"
    if hands % 1_000 == 0:
        return f"{hands // 1_000}k"
    return f"{hands:,}"


def change(value: float, reference: float) -> float:
    """`value` relative to `reference`, in percent: −25.4 for a quarter lower, +7.2 for 7.2% higher."""
    return 100.0 * (value - reference) / reference


def signed(number: float, digits: int = 0) -> str:
    """A number with its sign as the page prints it: '+5', '−3.7' (a true minus, not a hyphen)."""
    text = f"{abs(number):.{digits}f}"
    return f"−{text}" if number < 0 else f"+{text}"


def tabular_curve(grades: dict, rule: str, column: str = "linear") -> Curve:
    """One tabular rule's graded checkpoints under one averaging column, in training order.

    In: the rung-3 grade file, a rule's key (`lcfr`, `vanilla`, `cfrplus`,
    `dcfr`) and an averaging column. Out: `(hands per seat, exploitability)`
    pairs, hands being the iteration times the traversals per seat the
    record names under `workers`.
    """
    curve = []
    for key, record in grades.items():
        parts = key.split("/")
        if len(parts) == 3 and parts[0] == rule and parts[2] == column:
            curve.append((int(parts[1]) * record["workers"], record["exploitability"]))
    return sorted(curve)


def deep_curve(rel: str, column: str = "exact") -> Curve:
    """One Deep CFR run's graded marks for one strategy, in training order.

    In: a grade file keyed `deep/<t>/<column>` and the column (`exact`, the
    exact reach-weighted average of the iterates, unless told otherwise).
    Out: `(hands per seat, exploitability)` pairs.
    """
    records = (record for key, record in load(rel).items() if key.endswith(f"/{column}"))
    return sorted((record["hands_per_seat"], record["exploitability"]) for record in records)


def run_config(rel: str) -> dict:
    """The training configuration a Deep CFR grade file records (the same in every record of a run)."""
    return next(iter(load(rel).values()))["config"]


def slope(curve: Curve, factor: int = 10) -> float:
    """The log-log slope of a curve over its last `factor`-fold increase in hands.

    In: `(hands, exploitability)` pairs whose marks include the last one's
    hands divided by `factor`. Out: the exponent p in exploitability ∝
    hands^p over that span (−1 is a halving per doubling, −0.5 the
    square-root rate).
    """
    points = dict(curve)
    last = curve[-1][0]
    return math.log(points[last] / points[last // factor]) / math.log(factor)


# ---------------------------------------------------------------------------
# 1. The four rules in the tabular solver
# ---------------------------------------------------------------------------


def rules_tabular() -> Experiment:
    """Vanilla CFR, Linear CFR, CFR+ and DCFR in tabular external-sampling MCCFR to 20M hands per seat.

    Reads the linear-average grade of each rule at every checkpoint, the
    other averaging columns at the last one, and the game's size. The
    argument: Linear CFR is lowest, CFR+ and DCFR end about four times
    higher on a slower rate, and DCFR equals CFR+ because of when a sampled
    row is discounted.
    """
    grades = load(TABULAR)
    census = load(CENSUS)
    curve = {rule: tabular_curve(grades, rule) for rule in ("lcfr", "vanilla", "cfrplus", "dcfr")}
    end = {rule: points[-1][1] for rule, points in curve.items()}
    last = curve["lcfr"][-1][0]
    at_end = hands_label(last)
    traversals = next(record["workers"] for key, record in grades.items() if key.startswith("lcfr/"))
    iterations = last // traversals
    infosets = census["infosets"]["total"]

    uniform = {rule: tabular_curve(grades, rule, "uniform")[-1][1] for rule in ("vanilla", "cfrplus")}
    quadratic = tabular_curve(grades, "dcfr", "quadratic")[-1][1]
    ratio = end["cfrplus"] / end["lcfr"]
    low, high = end["cfrplus"] / end["vanilla"], end["dcfr"] / end["lcfr"]
    gaps = [(hands, abs(change(d, p))) for (hands, d), (_, p) in zip(curve["dcfr"], curve["cfrplus"], strict=True)]
    widest = max(gap for _, gap in gaps)
    marks = len(gaps)
    rate = {rule: slope(curve[rule]) for rule in ("lcfr", "vanilla", "cfrplus")}

    # Where DCFR's two discounts stop mattering: the idle stretch after which
    # a halved float64 is exactly zero, and the iteration from which the
    # positive factor is within 1% of 1.
    gone = next(g for g in range(1, 5_000) if DCFR_NEGATIVE_FACTOR**g == 0.0)
    settled = next(t for t in range(1, 5_000) if t**DCFR_ALPHA / (t**DCFR_ALPHA + 1) >= 0.99)

    curves = Figure(
        title=(
            f"Linear CFR reaches {end['lcfr']:.3f} chips per hand at {at_end} hands; "
            f"CFR+ and DCFR end {ratio:.1f}× higher"
        ),
        kind="line",
        x=HANDS,
        y=EXPLOITABILITY_LOG,
        series=(
            Series("Linear CFR", tuple(curve["lcfr"]), tone=2),
            Series("vanilla CFR", tuple(curve["vanilla"]), tone=1),
            Series("CFR+", tuple(curve["cfrplus"]), tone=3),
            Series("DCFR", tuple(curve["dcfr"]), tone=4),
        ),
        sources=(TABULAR,),
        note=(
            "Linearly weighted average strategy of each rule, graded by exact best response; one seed. The CFR+ and "
            "DCFR lines coincide."
        ),
    )
    collapse = Figure(
        title=f"DCFR's exploitability is within {widest:.1f}% of CFR+'s at all {marks} checkpoints",
        kind="bars",
        x=HANDS_BAND,
        y=Axis("|DCFR − CFR+| ÷ CFR+, percent"),
        series=(Series("DCFR against CFR+", tuple((hands_label(h), gap) for h, gap in gaps), tone=1),),
        sources=(TABULAR,),
        note="Absolute difference of the two linear-average grades at equal hands, as a share of CFR+'s.",
    )
    averages = Figure(
        title=(
            f"At {at_end} hands DCFR's own t² average grades {quadratic:.3f}, "
            f"still {quadratic / end['lcfr']:.1f}× Linear CFR's {end['lcfr']:.3f}"
        ),
        kind="bars",
        x=Axis("regret update, averaging weight", "band"),
        y=EXPLOITABILITY,
        series=(
            Series(
                f"average strategy at {at_end} hands",
                (
                    ("Linear CFR, t", end["lcfr"]),
                    ("vanilla CFR, t", end["vanilla"]),
                    ("vanilla CFR, uniform", uniform["vanilla"]),
                    ("DCFR, t²", quadratic),
                    ("CFR+, t", end["cfrplus"]),
                    ("DCFR, t", end["dcfr"]),
                    ("CFR+, uniform", uniform["cfrplus"]),
                ),
                tone=1,
            ),
        ),
        sources=(TABULAR,),
        note="Every averaging weight graded at the last checkpoint: iteration t weighted by 1 (uniform), t or t².",
    )
    return Experiment(
        id="rules-tabular",
        title="CFR, LCFR, CFR+ and DCFR",
        method="Vanilla CFR, Linear CFR, CFR+ and DCFR(3/2, 0) regret updates in tabular external-sampling MCCFR",
        what=(
            f"Four regret updates were run in one tabular external-sampling MCCFR solver on mini-drawmaha "
            f"({infosets:,} information sets): vanilla CFR (R ← R + r), Linear CFR (R ← R + t·r), CFR+ "
            f"(regret matching+, R ← max(R + r, 0)) and DCFR with α = 3/2, β = 0 "
            f"(after iteration t, positive cumulative regret is multiplied by t^α/(t^α + 1) and negative by 1/2). "
            f"Each ran {iterations:,} iterations of {traversals} traversals per seat, {at_end} hands per seat, on one "
            f"seed. The linearly weighted average strategy was graded by exact best response at {marks} checkpoints."
        ),
        result=(
            f"At {at_end} hands Linear CFR's average strategy is exploitable for {end['lcfr']:.3f} chips per hand and "
            f"vanilla CFR's for {end['vanilla']:.3f}; CFR+ is at {end['cfrplus']:.3f} and DCFR at {end['dcfr']:.3f}, "
            f"{low:.1f} to {high:.1f}× the two rules that keep negative cumulative regret. The gap widens with "
            f"training: over the last tenfold increase in hands, exploitability falls as "
            f"hands^{signed(rate['lcfr'], 2)} for Linear CFR, hands^{signed(rate['vanilla'], 2)} for vanilla CFR and "
            f"hands^{signed(rate['cfrplus'], 2)} for CFR+. DCFR stays within {widest:.1f}% of CFR+ at all {marks} "
            f"checkpoints. The averaging weight does not explain the order: DCFR's own t² average grades "
            f"{quadratic:.3f}, and a uniform average is worse than the linear one for vanilla CFR "
            f"({uniform['vanilla']:.3f}) and for CFR+ ({uniform['cfrplus']:.3f})."
        ),
        why=(
            f"DCFR's discount is indexed by the solver's global iteration, and external sampling updates an "
            f"information set only on the iterations whose sampled hands reach it: one iteration draws {traversals} "
            f"hands per seat among {infosets:,} information sets. An information set idle for g iterations has its "
            f"negative cumulative regret multiplied by 2^−g, which is exactly zero in float64 from g = {gone:,}, the "
            f"state regret matching+ reaches by clipping. The positive factor t^α/(t^α + 1) exceeds 0.99 from "
            f"iteration {settled}, {settled * traversals} hands per seat into training, before most information sets "
            f"have received a first sample. With rare visits DCFR(α, β) therefore behaves as its limit α → ∞, "
            f"β → −∞, which Brown and Sandholm identify with CFR+, and both runs were graded on the same linear "
            f"average. Linear CFR's weight t applies to both signs and has no time scale, so idle iterations change "
            f"nothing.",
            f"Why clipping negative regret costs a factor of {ratio:.0f} under sampling was not isolated. The "
            f"hypothesis in the repository's notes, untested, is that a clipped total discards the evidence that an "
            f"action is bad, so a single noisy positive sample returns it to the strategy. One seed per rule: Linear "
            f"CFR's margin over vanilla CFR ({end['lcfr']:.3f} against {end['vanilla']:.3f}) is not established.",
        ),
        status="SETTLED",
        headline=f"Linear CFR lowest; CFR+ and DCFR {ratio:.0f}× higher",
        date="2026-10-07",
        figures=(curves, collapse, averages),
        cites=(DISCOUNTED_CFR,),
        stats=(
            Stat(f"{end['lcfr']:.3f}", f"Linear CFR at {at_end} hands, chips per hand"),
            Stat(f"{ratio:.1f}×", f"CFR+ relative to Linear CFR at {at_end} hands"),
            Stat(f"{widest:.1f}%", f"largest gap between DCFR and CFR+ over {marks} checkpoints"),
        ),
        seeds=1,
    )


# ---------------------------------------------------------------------------
# 2. The same rules inside Deep CFR, per sample
# ---------------------------------------------------------------------------


def sign_counts(flips: dict, rule: str, hands_of: dict[int, int]) -> dict[int, dict]:
    """One per-sample rule's sign-reversal record at each mark, the two seats side by side.

    In: `rule_sign_flips.json`, the rule as the file names it (`dcfr`,
    `cfr+`), and each mark's hands per seat by iteration. Out: `{hands:
    {'flipped': share of the cells negative under linear weights whose
    rescaled sum is positive, both seats' cells pooled, in percent;
    'negative': each seat's share of negative regret mass kept, percent;
    'positive': likewise for positive mass}}`.
    """
    by_mark: dict[int, list[dict]] = {}
    for key, record in sorted(flips.items()):
        if record["rule"] == rule:
            by_mark.setdefault(int(key.split("/")[1]), []).append(record)
    return {
        hands_of[t]: {
            "flipped": 100.0 * sum(r["flipped_cells"] for r in seats) / sum(r["bad_cells"] for r in seats),
            "negative": [100.0 * r["negative_kept"] for r in seats],
            "positive": [100.0 * r["positive_kept"] for r in seats],
        }
        for t, seats in sorted(by_mark.items())
    }


def rules_deep() -> Experiment:
    """DCFR and CFR+ as per-sample weights on Deep CFR's regret targets, against linear weighting.

    Reads the two rule runs, their linear control and the sign-reversal
    counts. The argument: with no cumulative regret, a sign-dependent
    discount acts on each sample's own sign, which removes the negative
    samples of bad actions and leaves their positive ones.
    """
    control = deep_curve(RULE_CONTROL)
    runs = {rule: deep_curve(rel) for rule, rel in RULE_RUNS.items()}
    config = run_config(RULE_RUNS["dcfr"])
    random_play = load(TABULAR)["uniform_random"]["exploitability"]
    last = runs["dcfr"][-1][0]
    first = runs["dcfr"][0][0]
    linear_last = dict(control)[last]
    worse = {rule: points[-1][1] / linear_last for rule, points in runs.items()}

    hands_of = {r["hands_per_seat"] // config["walks"]: r["hands_per_seat"] for r in load(RULE_RUNS["dcfr"]).values()}
    counts = {rule: sign_counts(load(SIGN_FLIPS), rule, hands_of) for rule in RULE_RUNS}
    end = {rule: counts[rule][last] for rule in RULE_RUNS}
    last_t = last // config["walks"]
    first_t = first // config["walks"]
    seat_gap = max(
        abs(mark["negative"][0] - mark["negative"][1]) for rule in RULE_RUNS for mark in counts[rule].values()
    )
    every_mark = sorted({hands for curve in (control, *runs.values()) for hands, _ in curve})

    curves = Figure(
        title=(
            f"Per-sample DCFR and CFR+ are {worse['dcfr']:.0f}× and {worse['cfr+']:.0f}× more exploitable than "
            f"linear weighting at {hands_label(last)} hands, and rising"
        ),
        kind="line",
        x=HANDS,
        y=EXPLOITABILITY_LOG,
        series=(
            Series("linear weighting (t in the loss)", tuple(control), tone=1),
            Series("DCFR, per sample", tuple(runs["dcfr"]), tone=2),
            Series("CFR+, per sample", tuple(runs["cfr+"]), tone=3),
            Series("uniform random play", tuple((hands, random_play) for hands in every_mark), tone=4),
        ),
        sources=(*RULE_RUNS.values(), RULE_CONTROL, TABULAR),
        note=(
            f"Exact average strategy of a {config['depth']} × {config['width']} advantage network, "
            f"{config['steps']:,} Adam steps per refit; one seed per line."
        ),
    )
    reversed_cells = Figure(
        title=(
            f"By iteration {last_t}, {end['dcfr']['flipped']:.0f}% (DCFR) and {end['cfr+']['flipped']:.0f}% (CFR+) "
            f"of the negative-regret cells are fitted as positive"
        ),
        kind="line",
        x=HANDS,
        y=Axis("negative-regret cells with a positive rescaled sum, percent (lower is better ↓)", "linear", "lower"),
        series=(
            Series("DCFR, per sample", tuple((h, mark["flipped"]) for h, mark in counts["dcfr"].items()), tone=2),
            Series("CFR+, per sample", tuple((h, mark["flipped"]) for h, mark in counts["cfr+"].items()), tone=3),
        ),
        sources=(SIGN_FLIPS,),
        note=(
            "A cell is one (information set, action) pair of the advantage memory whose linearly weighted regret "
            "sum is negative; both seats' cells pooled."
        ),
    )
    mass = Figure(
        title=(
            f"The per-sample weights keep {end['dcfr']['negative'][0]:.1f}% (DCFR) and "
            f"{end['cfr+']['negative'][0]:.1f}% (CFR+) of the negative regret mass by iteration {last_t}"
        ),
        kind="line",
        x=HANDS,
        y=Axis("negative regret mass kept after rescaling, percent", "log"),
        series=(
            Series("DCFR, per sample", tuple((h, mark["negative"][0]) for h, mark in counts["dcfr"].items()), tone=2),
            Series("CFR+, per sample", tuple((h, mark["negative"][0]) for h, mark in counts["cfr+"].items()), tone=3),
        ),
        sources=(SIGN_FLIPS,),
        note=(
            f"Seat 0's advantage memory; seat 1's shares are within {seat_gap:.1f} percentage points. Positive mass "
            f"kept at iteration {last_t}: {min(end['dcfr']['positive']):.0f}% under DCFR, "
            f"{min(end['cfr+']['positive']):.0f}% under CFR+."
        ),
    )
    return Experiment(
        id="rules-deep",
        headline=(
            f"Per-sample DCFR and CFR+ {worse['dcfr']:.0f}× and {worse['cfr+']:.0f}× higher than linear weighting at "
            f"{hands_label(last)} hands"
        ),
        title="DCFR and CFR+ in Deep CFR",
        method="Per-sample DCFR and CFR+ weights on Deep CFR's advantage-network regret targets",
        what=(
            f"Deep CFR keeps no cumulative regret: each iteration the advantage network is refit from scratch to the "
            f"regret samples in a reservoir, and regret matching reads the network's outputs. DCFR and CFR+ were "
            f"therefore applied per sample. At iteration T a stored sample from iteration s is multiplied by the "
            f"weight the rule would have given it, selected by that sample's own sign: for DCFR (α = 3/2, β = 0) a "
            f"positive sample by ∏ k^α/(k^α + 1) over k = s … T − 1 and a negative one by 2^−(T − s); for CFR+, "
            f"the limit DCFR(∞, −∞), positive samples keep weight 1 and negative ones count only at s = T. The two "
            f"runs and their linearly weighted control (weight t in the loss) share a {config['depth']} × "
            f"{config['width']} network, {config['steps']:,} Adam steps per refit, {config['walks']:,} traversals "
            f"per seat per iteration and seed {config['seed']}."
        ),
        result=(
            f"At {hands_label(last)} hands per seat the exact average strategy is exploitable for {linear_last:.3f} "
            f"chips per hand under linear weighting, {runs['dcfr'][-1][1]:.3f} under per-sample DCFR and "
            f"{runs['cfr+'][-1][1]:.3f} under per-sample CFR+: {worse['dcfr']:.0f}× and {worse['cfr+']:.0f}× worse. "
            f"Both worsen with training (DCFR: {' → '.join(f'{value:.2f}' for _, value in runs['dcfr'])} at "
            f"{', '.join(hands_label(hands) for hands, _ in runs['dcfr'])} hands) toward uniform random play at "
            f"{random_play:.2f}. By iteration {last_t} the DCFR weights keep at most "
            f"{max(end['dcfr']['negative']):.1f}% of a seat's negative regret mass and at least "
            f"{min(end['dcfr']['positive']):.0f}% of its positive mass (CFR+: {max(end['cfr+']['negative']):.1f}% and "
            f"{min(end['cfr+']['positive']):.0f}%), and {end['dcfr']['flipped']:.0f}% of the (information set, "
            f"action) cells whose linearly weighted regret is negative have a positive rescaled sum, up from "
            f"{counts['dcfr'][first]['flipped']:.0f}% at iteration {first_t}."
        ),
        why=(
            "Tabular DCFR and CFR+ test the sign of a cumulative regret. Deep CFR stores none, so the per-sample "
            "form tests each sample's sign, and a sample's sign is not its cell's: an action whose expected regret "
            "is negative still draws positive samples on favourable deals. Discounting its negative samples and "
            "keeping its positive ones biases the fitted mean upward, and regret matching plays every action whose "
            "fitted regret is positive. The share of sign-reversed cells grows with each iteration, as the "
            "exploitability does. Linear weighting has no such bias because the weight t ignores the sample's sign, "
            "which makes it exactly a sample weight in the regression.",
            "The result is about the per-sample approximation. A faithful DCFR or CFR+ needs a cumulative regret to "
            "test, which Deep CFR would have to learn or store per cell. No ablation isolates the sign reversals as "
            "the only cause of the rising exploitability, and each arm is one seed.",
        ),
        status="NEGATIVE",
        date="2026-10-25",
        figures=(curves, reversed_cells, mass),
        cites=(replace(DISCOUNTED_CFR, cited_in="src/drawmaha_solver/deepcfr/train.py"), DEEP_CFR),
        stats=(
            Stat(f"{worse['dcfr']:.0f}×", f"per-sample DCFR against linear weighting at {hands_label(last)} hands"),
            Stat(
                f"{max(end['dcfr']['negative']):.1f}%",
                f"negative regret mass DCFR's weights keep at iteration {last_t}",
            ),
            Stat(f"{end['dcfr']['flipped']:.0f}%", f"negative-regret cells fitted as positive at iteration {last_t}"),
        ),
        follows=("rules-tabular",),
        seeds=1,
    )


# ---------------------------------------------------------------------------
# 3. Regret targets divided by pot^k
# ---------------------------------------------------------------------------


def stage_chips(graded: dict, stages: tuple[str, ...]) -> float:
    """The part of a graded strategy's exploitability that the best response gains at the named stages.

    In: a parsed exploitability-by-reach file and stage names (`round 1`,
    `draw`, `round 2`). Out: those stages' summed exploitability in chips
    per hand; the three stages together sum to the strategy's total.
    """
    return sum(graded["stages"][stage]["exploitability"] for stage in stages)


def pot_targets() -> Experiment:
    """Regret targets divided by pot^k before the advantage regression: k = 0, 1/2 and 1.

    Reads the three runs that differ only in k, a fourth at k = 0 and twice
    the learning rate, the game's ante and stack, and the k = 0 network's
    exploitability by stage. The argument: the divisor is constant within
    an information set, so regret matching is unchanged and only the
    squared-error loss's weighting across pot sizes moves.
    """
    raw, root, full, fast = (deep_curve(rel) for rel in (POT_RAW, POT_SQRT, POT_FULL, POT_RAW_FAST))
    config = run_config(POT_FULL)
    fast_config = run_config(POT_RAW_FAST)
    census = load(CENSUS)
    raw_at, root_at, full_at, fast_at = dict(raw), dict(root), dict(full), dict(fast)

    shared = sorted(set(raw_at) & set(root_at) & set(full_at))
    one, two = shared[0], shared[-1]
    early = min(set(raw_at) & set(root_at))
    raw_end = raw[-1][0]
    plateau_from, plateau_to = full[-2][0], full[-1][0]
    cut = {name: change(at[two], raw_at[two]) for name, at in (("root", root_at), ("full", full_at), ("fast", fast_at))}
    cut_one = {name: change(at[one], raw_at[one]) for name, at in (("root", root_at), ("full", full_at))}
    raw_flattening = change(raw_at[raw_end], raw_at[two])

    smallest, largest = 2 * census["configuration"]["ante"], 2 * census["configuration"]["stack"]
    spread = largest / smallest
    early_sets = census["infosets"]["by_stage"]["round_one"] + census["infosets"]["by_stage"]["draw"]
    early_stages = ("round 1", "draw")
    staged, table = load(DEEP_BY_STAGE), load(TABLE_BY_STAGE)
    net_total, table_total = staged["exploitability"], table["exploitability"]
    net_early_chips, table_early_chips = stage_chips(staged, early_stages), stage_chips(table, early_stages)
    staged_hands = staged["strategy"]["iteration"] * config["walks"]
    table_hands = table["strategy"]["iteration"] * table["strategy"]["workers"]


    def to_two(curve: Curve) -> tuple[tuple[int, float], ...]:
        return tuple(point for point in curve if point[0] <= two)

    exponents = Figure(
        title=(
            f"Dividing regret targets by √pot or pot cuts exploitability {-cut['root']:.0f}% and "
            f"{-cut['full']:.0f}% at {hands_label(two)} hands"
        ),
        kind="line",
        x=HANDS,
        y=EXPLOITABILITY_LOG,
        series=(
            Series("k = 0, raw chips", to_two(raw), tone=1),
            Series("k = 1, ÷ pot", to_two(full), tone=2),
            Series(f"k = 0 at learning rate {fast_config['lr']:g}", to_two(fast), tone=3),
            Series("k = 1/2, ÷ √pot", to_two(root), tone=4),
        ),
        sources=(POT_RAW, POT_SQRT, POT_FULL, POT_RAW_FAST),
        note=(
            f"Exact average strategy; one seed per line; learning rate {config['lr']:g} unless named. The k = 1 run "
            f"has no graded mark before {hands_label(one)} hands."
        ),
    )
    plateaus = Figure(
        title=(
            f"With ÷ pot the plateau is {full_at[plateau_to]:.3f} from {hands_label(plateau_from)} hands; raw targets "
            f"end at {raw_at[raw_end]:.3f} at {hands_label(raw_end)}"
        ),
        kind="line",
        x=HANDS,
        y=EXPLOITABILITY,
        series=(
            Series("k = 0, raw chips", tuple(point for point in raw if point[0] >= one), tone=1),
            Series("k = 1, ÷ pot", tuple(point for point in full if point[0] >= one), tone=2),
        ),
        sources=(POT_RAW, POT_FULL),
        note=(
            f"The two runs continued past {hands_label(two)} hands, on a linear exploitability axis. The k = 0 run "
            f"was stopped at {hands_label(raw_end)} hands and the k = 1/2 run at {hands_label(two)}."
        ),
    )
    return Experiment(
        id="pot-targets",
        follows=("size-sweep",),
        title="Pot-normalised regret targets",
        method="Deep CFR advantage regression on regret targets divided by pot^k, k ∈ {0, 1/2, 1}",
        what=(
            f"Deep CFR's advantage network regresses sampled counterfactual regrets under a squared-error loss "
            f"weighted by the iteration t. Before each refit every regret sample was divided by pot^k, the pot being "
            f"the chips in the middle at the decision the sample was drawn at: k = 0 (raw chips), k = 1/2 (√pot) and "
            f"k = 1 (pot). The network's outputs go to regret matching without being multiplied back. Three runs "
            f"differ only in k: a {config['depth']} × {config['width']} network, {config['steps']:,} Adam steps per "
            f"refit at learning rate {config['lr']:g}, gradient norm clipped at {config['clip']:g}, "
            f"{config['walks']:,} traversals per seat per iteration, seed {config['seed']}. A fourth run, k = 0 at "
            f"learning rate {fast_config['lr']:g}, shows how far a different fit setting moves the same grade."
        ),
        result=(
            f"At {hands_label(two)} hands per seat the exact average strategy is exploitable for {raw_at[two]:.3f} "
            f"chips per hand on raw targets, {root_at[two]:.3f} with ÷ √pot and {full_at[two]:.3f} with ÷ pot: "
            f"{-cut['root']:.0f}% and {-cut['full']:.0f}% lower. At {hands_label(one)} hands the reductions are "
            f"{-cut_one['root']:.0f}% and {-cut_one['full']:.0f}%, and at {hands_label(early)} hands the order is "
            f"reversed (k = 1/2: {root_at[early]:.3f}, k = 0: {raw_at[early]:.3f}). The two divisors are not "
            f"separated: √pot is lower by {-change(root_at[one], full_at[one]):.0f}% at {hands_label(one)} hands and "
            f"pot by {-change(full_at[two], root_at[two]):.0f}% at {hands_label(two)}. Run on to "
            f"{hands_label(plateau_to)} hands, k = 1 stops improving at {full_at[plateau_to]:.3f} "
            f"({full_at[plateau_from]:.4f} at {hands_label(plateau_from)}, {full_at[plateau_to]:.4f} at "
            f"{hands_label(plateau_to)}). The k = 0 run was stopped at {hands_label(raw_end)} hands at "
            f"{raw_at[raw_end]:.3f}, {-raw_flattening:.0f}% below its {hands_label(two)} grade, where k = 1 is at "
            f"{full_at[raw_end]:.3f}, {-change(full_at[raw_end], raw_at[raw_end]):.0f}% lower. Doubling the learning "
            f"rate on raw targets gives {fast_at[two]:.3f} at {hands_label(two)} hands, {-cut['fast']:.0f}% below the "
            f"control."
        ),
        why=(
            f"The divisor does not change the algorithm. The pot at a decision is fixed by the betting history, "
            f"which is part of the information set, so every sample at an information set I is divided by one "
            f"positive constant and the regression target becomes E[r | I] / pot(I)^k. Regret matching normalises "
            f"the positive part of a row (argmax when none is positive), so the scaled regrets give the same "
            f"strategy as the raw ones. What changes is where the squared-error loss spends the network's capacity. "
            f"A regret is a difference of chip payoffs and grows with the pot, so a relative error ε at I costs "
            f"about (ε · pot(I))² per sample and raw targets weight I by visit frequency × pot²: the {largest}-chip "
            f"all-in pot counts {spread**2:.0f}× the {smallest}-chip ante pot at equal frequency. Dividing by pot^k "
            f"leaves pot^(2 − 2k): {spread:.0f}× at k = 1/2, a weight proportional to the chips an error there "
            f"costs (a heuristic), and equal weight on relative error at every pot size at k = 1.",
            f"One committed measurement is consistent with this: on raw targets at {hands_label(staged_hands)} "
            f"hands, round 1 and the draw ({early_sets:,} of the {census['infosets']['total']:,} information sets, "
            f"the decisions a hand makes at its smallest pots) account for {net_early_chips:.3f} of the network's "
            f"{net_total:.3f} chips per hand, against {table_early_chips:.3f} of the LCFR table's {table_total:.3f} "
            f"at {hands_label(table_hands)} hands, while round 2 is nearly level "
            f"({net_total - net_early_chips:.3f} against {table_total - table_early_chips:.3f}). The same "
            f"decomposition of a pot-normalised run is not in the repository. Also not established: that regret "
            f"magnitude scales with the pot is the code's premise, unmeasured; each arm is one seed; and the "
            f"gradient-norm clip is not invariant to target scale while Adam's step is, so dividing targets by up to "
            f"{largest} changes how often the clip binds. A raw-target run with a looser clip would separate the two "
            f"effects and has not been run, and neither divisor has been run at learning rate "
            f"{fast_config['lr']:g}.",
        ),
        status="WIN",
        headline=f"{-cut['root']:.0f} to {-cut['full']:.0f}% lower at {hands_label(two)} hands, one seed per arm",
        date="2026-11-02",
        figures=(exponents, plateaus),
        cites=(DEEP_CFR,),
        stats=(
            Stat(f"{signed(cut['root'])}%", f"k = 1/2 against raw targets at {hands_label(two)} hands"),
            Stat(f"{signed(cut['full'])}%", f"k = 1 against raw targets at {hands_label(two)} hands"),
            Stat(
                f"{full_at[plateau_to]:.3f}",
                f"k = 1 at {hands_label(plateau_to)} hands; raw targets end at {raw_at[raw_end]:.3f} at "
                f"{hands_label(raw_end)}",
            ),
        ),
        seeds=1,
    )


# ---------------------------------------------------------------------------
# 4. RTCFR+'s reward transformation under sampling
# ---------------------------------------------------------------------------


def transform_arms(records: list[dict]) -> dict[tuple[str, int, float], dict[int, dict]]:
    """The reward-transformation file as arms: `{(rule, traversals, μ): {hands per seat: record}}`.

    In: the JSON-lines records, one per graded mark. Out: each arm's marks
    by hands, a record holding `current` and `average`, the exact
    exploitability of the current strategy and of the linear average.
    """
    arms: dict[tuple[str, int, float], dict[int, dict]] = {}
    for record in records:
        arms.setdefault((record["rule"], record["workers"], record["mu"]), {})[record["hands_per_seat"]] = record
    return arms


def spans(arms: dict[tuple[str, int, float], dict[int, dict]]) -> str:
    """How far each μ was run, as a phrase: 'μ = 0 and 10 to 1M hands, μ = 1 and 100 to 500k, μ = 0.1 to 50k'.

    In: the arms. Out: the strengths grouped by the furthest hands per seat
    any arm of that strength reached, longest first.
    """
    furthest: dict[float, int] = {}
    for (_, _, mu), marks in arms.items():
        furthest[mu] = max(furthest.get(mu, 0), max(marks))
    groups = []
    for hands in sorted(set(furthest.values()), reverse=True):
        strengths = " and ".join(f"{mu:g}" for mu in sorted(furthest) if furthest[mu] == hands)
        groups.append(f"μ = {strengths} to {hands_label(hands)}" + (" hands" if not groups else ""))
    return ", ".join(groups)


def rtcfr() -> Experiment:
    """RTCFR+'s reward transformation in tabular external-sampling MCCFR, at five strengths μ, to 1M hands per seat.

    Reads every arm's current strategy and linear average at each mark. The
    argument: at μ = 10 the current strategy ends 2 to 4% below its control
    after starting above it, large μ only adds bias, and the current
    strategy was already below the linear average without the transformation.
    """
    records = load_jsonl(TRANSFORM)
    arms = transform_arms(records)
    names = {"cfr+": "CFR+", "lcfr": "Linear CFR"}
    pairs = sorted({(rule, traversals) for rule, traversals, _ in arms})
    small = min(traversals for _, traversals in pairs)
    batch = max(traversals for _, traversals in pairs)
    resets = sorted({record["reset_hands"] for record in records})
    last = max(record["hands_per_seat"] for record in records)
    first = min(record["hands_per_seat"] for record in records)
    # The two strengths the argument turns on: the largest run to the last
    # mark, and the largest run at all.
    strong = max(mu for (_, _, mu), marks in arms.items() if last in marks)
    heavy = max(mu for _, _, mu in arms)
    heavy_at = max(arms[("cfr+", small, heavy)])
    weak = sorted({mu for _, _, mu in arms if 0 < mu < strong})
    tabular_end = hands_label(tabular_curve(load(TABULAR), "lcfr")[-1][0])
    if not all(record["current"] < record["average"] for record in records):
        raise ValueError("research map: rtcfr: a graded mark has the current strategy above the linear average")

    def ratio(pair: tuple[str, int], mu: float, column: str = "current") -> Curve:
        """One arm's exploitability over its μ = 0 control's at each mark both were graded at."""
        control, arm = arms[(*pair, 0.0)], arms[(*pair, mu)]
        return [(hands, arm[hands][column] / control[hands][column]) for hands in sorted(arm) if hands in control]

    def shift(pair: tuple[str, int], mu: float, hands: int, column: str = "current") -> float:
        """The same ratio at one mark, as a percent change from the control."""
        return 100.0 * (dict(ratio(pair, mu, column))[hands] - 1)

    def marks_of(key: tuple[str, int, float], column: str) -> tuple[tuple[int, float], ...]:
        """One arm's graded marks for one strategy, as chart points."""
        return tuple((hands, record[column]) for hands, record in sorted(arms[key].items()))

    def pair_name(pair: tuple[str, int]) -> str:
        return f"{names[pair[0]]}, {pair[1]} traversals per iteration"

    def moved(pair: tuple[str, int]) -> str:
        """The current strategy's last grade without and with the transformation: '1.074 → 1.043'."""
        return f"{arms[(*pair, 0.0)][last]['current']:.3f} → {arms[(*pair, strong)][last]['current']:.3f}"

    late = [shift(pair, strong, last) for pair in pairs]
    early = [shift(pair, strong, first) for pair in pairs]
    plus_average = max(abs(shift(pair, strong, last, "average")) for pair in pairs if pair[0] == "cfr+")
    linear_average = shift(("lcfr", small), strong, last, "average")
    weak_shift = max(
        abs(100.0 * (value - 1)) for pair in pairs for mu in weak if (*pair, mu) in arms for _, value in ratio(pair, mu)
    )
    heavy_shift = {rule: shift((rule, small), heavy, heavy_at) for rule in names}
    at_last = {key: arm[last] for key, arm in arms.items() if last in arm}
    below = {key: change(record["current"], record["average"]) for key, record in at_last.items()}
    plus_control, plus_strong = ("cfr+", small, 0.0), ("cfr+", small, strong)
    strengths = sorted(mu for rule, n, mu in arms if (rule, n) == ("cfr+", small) and heavy_at in arms[(rule, n, mu)])

    relative = Figure(
        title=(
            f"At μ = {strong:g} the current strategy is {min(early):.0f} to {max(early):.0f}% more exploitable than "
            f"its control at {hands_label(first)} hands and {-max(late):.1f} to {-min(late):.1f}% less at "
            f"{hands_label(last)}"
        ),
        kind="line",
        x=HANDS,
        y=Axis("current strategy's exploitability ÷ its μ = 0 control (lower is better ↓)", "linear", "lower"),
        series=(
            Series("μ = 0 control", tuple((hands, 1.0) for hands, _ in ratio(pairs[0], strong)), tone=1),
            Series(f"CFR+, {small} traversals", tuple(ratio(("cfr+", small), strong)), tone=2),
            Series(f"Linear CFR, {small} traversals", tuple(ratio(("lcfr", small), strong)), tone=3),
            Series(f"CFR+, {batch} traversals", tuple(ratio(("cfr+", batch), strong)), tone=4),
        ),
        sources=(TRANSFORM,),
        note=(
            f"Each line is one μ = {strong:g} run divided by the μ = 0 run of the same regret update and the same "
            f"traversals per seat per iteration; one seed each."
        ),
    )
    iterates = Figure(
        title=(
            f"CFR+'s current strategy is below its linear average at every mark: {-below[plus_control]:.0f}% "
            f"lower at {hands_label(last)} hands without the transformation, {-below[plus_strong]:.0f}% with "
            f"μ = {strong:g}"
        ),
        kind="line",
        x=HANDS,
        y=EXPLOITABILITY_LOG,
        series=(
            Series("current strategy, μ = 0", marks_of(plus_control, "current"), tone=1),
            Series(f"current strategy, μ = {strong:g}", marks_of(plus_strong, "current"), tone=2),
            Series("linear average, μ = 0", marks_of(plus_control, "average"), tone=3),
            Series(f"linear average, μ = {strong:g}", marks_of(plus_strong, "average"), tone=4),
        ),
        sources=(TRANSFORM,),
        note=(
            f"CFR+ with {small} traversals per seat per iteration; both strategies of each run graded by exact best "
            f"response."
        ),
    )
    by_strength = Figure(
        title=(
            f"μ = {heavy:g} raises the current strategy's exploitability {heavy_shift['cfr+']:.0f}% under CFR+ and "
            f"{heavy_shift['lcfr']:.0f}% under Linear CFR at {hands_label(heavy_at)} hands"
        ),
        kind="bars",
        x=Axis("transformation strength μ", "band"),
        y=EXPLOITABILITY,
        series=tuple(
            Series(
                names[rule],
                tuple((f"μ = {mu:g}", arms[(rule, small, mu)][heavy_at]["current"]) for mu in strengths),
                tone=tone,
            )
            for rule, tone in (("cfr+", 2), ("lcfr", 3))
        ),
        sources=(TRANSFORM,),
        note=f"Current strategy at {hands_label(heavy_at)} hands per seat, {small} traversals per seat per iteration.",
    )
    return Experiment(
        id="rtcfr",
        title="RTCFR+ reward transformation",
        method=(
            "RTCFR+ reward transformation (Meng et al. 2023, Eq. 7–8) in tabular external-sampling MCCFR, "
            "over CFR+ and Linear CFR regret updates"
        ),
        what=(
            f"RTCFR+ adds μ·(x − r) to each player's loss, where x(I, a) is the player's own reach probability of "
            f"the sequence (I, a) and r the same under a reference strategy. The perturbed game has a unique "
            f"equilibrium to which CFR+'s current strategy converges, and resetting the reference to the current "
            f"strategy moves that equilibrium toward a Nash equilibrium of the original game. Here the term (named "
            f"friction in the code) is subtracted from the traverser's action values inside tabular "
            f"external-sampling MCCFR, the reference starts uniform and is reset every "
            f"{' or '.join(f'{hands:,}' for hands in resets)} hands per seat, and cumulative regret is kept across "
            f"resets. Runs: {spans(arms)}, over CFR+ and Linear CFR with {small} traversals per seat per iteration "
            f"and CFR+ with {batch}. The current strategy and the linearly weighted average were both graded by "
            f"exact best response; one seed per run."
        ),
        result=(
            f"At {hands_label(last)} hands the current strategy at μ = {strong:g} is {-max(late):.1f} to "
            f"{-min(late):.1f}% less exploitable than its μ = 0 control in all {len(pairs)} pairs of runs ("
            + "; ".join(f"{pair_name(pair)}: {moved(pair)}" for pair in pairs)
            + f"), after being {min(early):.0f} to {max(early):.0f}% more exploitable at {hands_label(first)} hands. "
            f"The linear average moves by at most {plus_average:.1f}% for CFR+ and is "
            f"{linear_average:.0f}% worse for Linear CFR. μ = {heavy:g} raises the current strategy's "
            f"exploitability by {heavy_shift['cfr+']:.0f}% (CFR+) and {heavy_shift['lcfr']:.0f}% (Linear CFR) at "
            f"{hands_label(heavy_at)} hands, and μ = {' and '.join(f'{mu:g}' for mu in weak)} stay within "
            f"{weak_shift:.1f}% of the control wherever they were graded. Without the transformation the current "
            f"strategy is already less exploitable than the linear average at every graded mark, by "
            f"{-below[plus_control]:.0f}% (CFR+) and {-below[('lcfr', small, 0.0)]:.0f}% (Linear CFR) at "
            f"{hands_label(last)} hands; the same order holds at all {len(records)} graded marks of every run."
        ),
        why=(
            f"The transformation exists to make the current strategy converge where unperturbed CFR guarantees it "
            f"only for the average. Its price is bias: each perturbed equilibrium is pulled toward the reference, "
            f"which starts uniform, and the bias dominates early and at large μ (μ = {heavy:g} throughout, μ = "
            f"{strong:g} at {hands_label(first)} hands). In these runs there was little for it to repair, since the "
            f"unperturbed current strategy is below its own linear average at every mark. One departure from the "
            f"paper bears on μ: under external sampling the payoff accumulated at an information set I carries the "
            f"opponent and chance reach π_−i(I) in expectation, and the term is added undivided on each visit, so "
            f"its effective strength at I is μ·π_−i(I) where the paper applies μ at every information set.",
            f"A difference of {-max(late):.0f} to {-min(late):.0f}% rests on one seed per run, and no committed "
            f"replicate measures seed variance for this solver, so the sign of the effect is not established. The "
            f"runs also stop at {hands_label(last)} hands, where the tabular comparison of regret updates ran to "
            f"{tabular_end}; the regime the method is designed for, a current strategy that no longer improves on "
            f"the average, does not occur within {hands_label(last)} hands.",
        ),
        status="NULL",
        headline=(
            f"Current strategy {-max(late):.0f} to {-min(late):.0f}% lower at {hands_label(last)} hands, one seed; "
            f"linear average no better"
        ),
        date="2026-11-09",
        figures=(relative, iterates, by_strength),
        cites=(RTCFR,),
        stats=(
            Stat(
                f"{signed(min(late), 1)} to {signed(max(late), 1)}%",
                f"current strategy at μ = {strong:g} against its control, {hands_label(last)} hands",
            ),
            Stat(f"{signed(min(early))} to {signed(max(early))}%", f"the same at {hands_label(first)} hands"),
            Stat(
                f"{signed(below[plus_control])}%",
                f"CFR+'s current strategy against its linear average at {hands_label(last)} hands, μ = 0",
            ),
        ),
        follows=("rules-tabular",),
        seeds=1,
    )


# ---------------------------------------------------------------------------
# The area
# ---------------------------------------------------------------------------


def area() -> Area:
    """The regret-weighting area: its four experiments in the order they are argued.

    The blurb's numbers are recomputed here from the same files the
    experiments read: the cost of a sign-dependent rule with a table and
    with a network, and the gain from pot-normalised targets.
    """
    grades = load(TABULAR)
    end = {rule: tabular_curve(grades, rule)[-1] for rule in ("lcfr", "cfrplus")}
    tabular_cost = end["cfrplus"][1] / end["lcfr"][1]
    rule_end = deep_curve(RULE_RUNS["dcfr"])[-1]
    control = dict(deep_curve(RULE_CONTROL))[rule_end[0]]
    deep_costs = sorted(deep_curve(rel)[-1][1] / control for rel in RULE_RUNS.values())
    two = deep_curve(POT_SQRT)[-1][0]
    raw_two = dict(deep_curve(POT_RAW))[two]
    pot_cuts = sorted(-change(dict(deep_curve(rel))[two], raw_two) for rel in (POT_SQRT, POT_FULL))
    return Area(
        id="regret",
        name="Regret weighting",
        question="How sampled regrets are discounted across iterations and scaled across information sets",
        blurb=(
            f"These experiments change one thing each about a sampled counterfactual regret: its weight across "
            f"iterations (vanilla CFR, Linear CFR, CFR+, DCFR), its scale before a network regresses it (division by "
            f"pot^k), and the payoff it is computed from (RTCFR+). Linear weighting, which depends neither on a "
            f"regret's sign nor on how often an information set is sampled, was the lowest rule in both solvers: the "
            f"sign-dependent rules ended {tabular_cost:.0f}× higher in the table at {hands_label(end['lcfr'][0])} "
            f"hands and {deep_costs[0]:.0f} to {deep_costs[-1]:.0f}× higher in Deep CFR at "
            f"{hands_label(rule_end[0])}. Dividing regret targets by a power of the pot is the change in this area "
            f"that lowered Deep CFR's exploitability, by {pot_cuts[0]:.0f} to {pot_cuts[-1]:.0f}% at "
            f"{hands_label(two)} hands."
        ),
        experiments=(rules_tabular(), rules_deep(), pot_targets(), rtcfr()),
    )
