"""Network capacity: whether the advantage network or its training sets Deep CFR's plateau.

Deep CFR's exact average strategy stops improving while tabular Linear CFR
keeps falling. The area argues the cause in two steps. `size-sweep` changes
the advantage network inside Deep CFR (width, depth, Adam steps per refit,
learning rate) and reads each arm's exact-average exploitability: width moves
the grade most, and no arm removes the plateau. `distill` takes Deep CFR out:
the same architecture is fitted by supervised learning to the tabular LCFR
average strategy and the copy is graded, so teacher against copy bounds what
the architecture cannot represent and copy against Deep CFR is what training
did not find.

Files read. A net is written depth × width in every label; the file names
spell width x depth.

- `figures/rung4/sweep.json`: the three-size sweep at 1M hands per seat.
- `figures/rung4/sweep_128x4.json`, `sweep_256x4.json`: the two later sizes.
- `figures/rung4/sweep_128x3-s8000.json`, `sweep_256x4-s8000.json`,
  `sweep_256x4-s16000.json`, `sweep_256x4-s16000-lr5e-4.json`: the refit arms.
- `figures/rung4/distill/results.json`: the teacher, every distilled copy and
  the Deep CFR run they are read against, with each net's parameter count.
- `tests/minidrawmaha/census.json`: the game's information-set count.

`figures/rung4/sweep_128x3_t200.json` (3 × 128 at 2M hands) is quoted in one
sentence and not drawn, and `figures/rung4/grades.json` (3 × 64 to 500k
hands) is not read: neither has a mark at the 1M hands the sizes are
compared at.
"""

from __future__ import annotations

from .papers import DEEP_CFR, DISCOUNTED_CFR
from .schema import Area, Axis, Experiment, Figure, Series, Stat, load

SWEEP = "figures/rung4/sweep.json"
SWEEP_128X4 = "figures/rung4/sweep_128x4.json"
SWEEP_256X4 = "figures/rung4/sweep_256x4.json"
SWEEP_128X3_S8000 = "figures/rung4/sweep_128x3-s8000.json"
SWEEP_128X3_T200 = "figures/rung4/sweep_128x3_t200.json"
SWEEP_256X4_S8000 = "figures/rung4/sweep_256x4-s8000.json"
SWEEP_256X4_S16000 = "figures/rung4/sweep_256x4-s16000.json"
SWEEP_256X4_S16000_HALF = "figures/rung4/sweep_256x4-s16000-lr5e-4.json"
DISTILL = "figures/rung4/distill/results.json"
CENSUS = "tests/minidrawmaha/census.json"

# The 4 × 256 refit arms in the order their tones are given: the spec's refit
# is the reference (1), the longest refit at the same rate the subject (2).
REFIT_256X4 = (
    (SWEEP_256X4, 1),
    (SWEEP_256X4_S8000, 3),
    (SWEEP_256X4_S16000, 2),
    (SWEEP_256X4_S16000_HALF, 4),
)

EXPLOITABILITY = "exploitability, chips per hand (lower is better ↓)"


# ---------------------------------------------------------------------------
# The area
# ---------------------------------------------------------------------------


def area() -> Area:
    """The Network capacity area: its question, its opening paragraph and its two experiments.

    Out: the `Area` the generator places on the map. The plateau and the
    teacher's grade in the question and the blurb are read from the
    distillation file, which records both references.
    """
    results = load(DISTILL)
    deep, teacher = results["deep_cfr"], results["teacher"]
    plateau = deep["exact"]["exploitability"]
    return Area(
        id="capacity",
        name="Network capacity",
        question=(
            f"Is Deep CFR's limit of about {plateau:.3f} chips per hand set by what the advantage network "
            "can represent, or by how it is trained?"
        ),
        blurb=(
            f"Deep CFR's exact average strategy stops improving near {plateau:.3f} chips per hand, measured to "
            f"{_hands(deep['hands_per_seat'])} hands per seat, while tabular Linear CFR reaches "
            f"{teacher['exploitability']:.3f} at {_hands(teacher['hands_per_seat'])}. Either the advantage network "
            "cannot represent a less exploitable strategy, or Deep CFR's training (sampled counterfactual regrets, "
            "a reservoir-sampled advantage memory, a from-scratch refit every iteration) does not find one. The "
            "first experiment varies the network's width, depth and refit budget inside Deep CFR. The second "
            "removes Deep CFR and fits the same architecture directly to a converged tabular strategy."
        ),
        experiments=(size_sweep(), distill()),
    )


# ---------------------------------------------------------------------------
# Experiment 1: width, depth and refit budget inside Deep CFR
# ---------------------------------------------------------------------------


def size_sweep() -> Experiment:
    """The size and refit sweep: five nets at 1M hands, then the refit budget at two of them.

    Out: the `size-sweep` experiment. Its sentences are built from the exact
    average's grade in each arm's file; the refit result sits inside this
    experiment because it is the same question asked of the optimiser.
    """
    sweep = load(SWEEP)
    hands = sweep["hands_per_seat"]
    arms = _size_arms()
    grade = {(_depth(arm), _width(arm)): arm["exploitability"] for arm in arms}
    base = arms[0]["config"]
    widths = _cuts(grade, doubled="width")
    depths = _cuts(grade, doubled="depth")

    refit = [(_exact(rel), tone) for rel, tone in REFIT_256X4]
    spec, double, quad, quad_half = (marks for marks, _ in refit)
    small_double = _exact(SWEEP_128X3_S8000)[hands]
    early = min(set(spec) & set(double) & set(quad_half))
    last = max(quad_half)
    mid = sorted(quad_half)[-2]
    quad_cuts = sorted(_cut(spec[hands], run[hands]) for run in (quad, quad_half))
    counts = _parameters()
    small_later = max(_exact(SWEEP_128X3_T200).values(), key=lambda record: record["hands_per_seat"])
    plateau = load(DISTILL)["deep_cfr"]["exact"]["exploitability"]
    counted = [arm for arm in arms if (_depth(arm), _width(arm)) in counts]

    return Experiment(
        id="size-sweep",
        follows=("convergence",),
        title="Width, depth and refit steps",
        method="Deep CFR advantage network: width, depth and refit budget",
        what=(
            "Deep CFR refits its advantage network from scratch every iteration on a reservoir-sampled memory of "
            f"sampled counterfactual regrets. The network is a ReLU MLP, written depth × width. The sweep trained "
            f"{len(arms)} sizes ({_listed([_net(arm) for arm in arms])}) with a {base['steps']:,}-step Adam refit "
            f"at learning rate {_lr(base['lr'])}. The refit budget was then varied at {_net(small_double)} "
            f"({_steps(small_double):,} steps) and at {_net(spec[hands])} ({_steps(double[hands]):,} and "
            f"{_steps(quad[hands]):,} steps, and {_steps(quad_half[hands]):,} steps at learning rate "
            f"{_lr(quad_half[hands]['config']['lr'])}). Every arm is seed {base['seed']} with "
            f"{base['walks']:,} external-sampling MCCFR traversals per seat per iteration, Linear CFR weighting of "
            "the regret samples and regret targets in raw chips. Each checkpoint is graded by the exact "
            "best-response exploitability of its average strategy, accumulated exactly over every information set "
            "with no average-strategy network."
        ),
        result=(
            f"At {_hands(hands)} hands per seat the exact average grades "
            f"{_listed([f'{arm["exploitability"]:.3f} at {_net(arm)}' for arm in arms])}. Doubling the width cuts "
            f"exploitability {_listed([f'{cut}% ({a} to {b})' for a, b, cut in widths])}. A fourth hidden layer "
            f"cuts {_listed([f'{cut}% at width {_width(_by_net(arms, a))}' for a, _, cut in depths])}. Doubling "
            f"the refit to {_steps(small_double):,} steps cuts {_cut(grade[3, 128], small_double['exploitability'])}% "
            f"at {_net(small_double)} and {_cut(spec[hands], double[hands])}% at {_net(spec[hands])}, where "
            f"{_steps(quad[hands]):,} steps reach {quad[hands]['exploitability']:.3f} "
            f"({quad_half[hands]['exploitability']:.3f} at learning rate {_lr(quad_half[hands]['config']['lr'])}). "
            f"The {_steps(quad_half[hands]):,}-step run at {_lr(quad_half[hands]['config']['lr'])} was continued "
            f"and flattens: {quad_half[hands]['exploitability']:.3f}, {quad_half[mid]['exploitability']:.3f} and "
            f"{quad_half[last]['exploitability']:.3f} at {_hands(hands)}, {_hands(mid)} and {_hands(last)} hands."
        ),
        status="SETTLED",
        headline="Width dominates; depth and refit budget are second-order",
        date="2026-10-27",
        seeds=1,
        stats=(
            Stat(f"{grade[4, 256]:.3f}", f"4 × 256 at {_hands(hands)} hands per seat, {base['steps']:,}-step refit"),
            Stat(f"−{_cut(grade[3, 64], grade[3, 128])}%", "from doubling the width, 3 × 64 to 3 × 128"),
            Stat(
                f"−{_cut(spec[hands], double[hands])}%",
                f"from doubling the refit to {_steps(double[hands]):,} steps at 4 × 256",
            ),
        ),
        why=(
            f"Width is the setting that moved the grade: each doubling cut {min(cut for _, _, cut in widths)} to "
            f"{max(cut for _, _, cut in widths)}%, against at most {max(cut for _, _, cut in depths)}% for a "
            f"fourth layer. {_listed([f'{_net(arm)} has {counts[_depth(arm), _width(arm)]:,}' for arm in counted])} "
            "parameters (counts recorded by the distillation run for the same architecture). The gain from a "
            f"doubled refit shrinks as the network widens, {_cut(grade[3, 128], small_double['exploitability'])}% "
            f"at {_net(small_double)} and {_cut(spec[hands], double[hands])}% at {_net(spec[hands])}, which is "
            "what an under-fit small network and a better-fit large one would produce; fit error itself was not "
            f"measured. Longer refits are worse early: at {_hands(early)} hands {_net(spec[hands])} grades "
            f"{spec[early]['exploitability']:.3f} with {_steps(spec[early]):,} steps and "
            f"{double[early]['exploitability']:.3f} with {_steps(double[early]):,}. The runs record this without "
            "a tested explanation.",
            f"No size or refit budget removed the plateau. From {_hands(hands)} to {_hands(last)} hands the "
            f"{_steps(quad_half[hands]):,}-step {_net(quad_half[hands])} run improved "
            f"{_cut(quad_half[hands], quad_half[last])}% on {last // hands} times the hands, and {_net(small_later)} "
            f"moved from {grade[3, 128]:.3f} to {small_later['exploitability']:.3f} between {_hands(hands)} and "
            f"{_hands(small_later['hands_per_seat'])}. Dividing each regret target by its pot lowers the "
            f"{_net(quad_half[hands])} plateau from {quad_half[last]['exploitability']:.3f} to {plateau:.3f} "
            "(Regret weighting), the level the distillation is read against. Every arm changes capacity and "
            "optimisation together under one training procedure, so the sweep cannot say whether the plateau "
            "needs a larger network or a different procedure; the distillation experiment separates the two. "
            f"Each arm is one seed. The two {_steps(quad[hands]):,}-step runs, which differ in learning rate, "
            f"are {abs(quad[hands]['exploitability'] - quad_half[hands]['exploitability']):.3f} apart at "
            f"{_hands(hands)} hands, the only available indication of how far two similar runs differ."
        ),
        figures=(
            Figure(
                title=(
                    f"Doubling the width cuts exploitability {min(cut for _, _, cut in widths)} to "
                    f"{max(cut for _, _, cut in widths)}% at {_hands(hands)} hands; a fourth layer cuts "
                    f"{min(cut for _, _, cut in depths)} to {max(cut for _, _, cut in depths)}%"
                ),
                kind="bars",
                x=Axis("hidden-layer width", scale="band"),
                y=Axis(EXPLOITABILITY, better="lower"),
                series=tuple(
                    Series(
                        name=f"{depth} hidden layers",
                        points=tuple(
                            (f"{_width(arm)} units", arm["exploitability"]) for arm in arms if _depth(arm) == depth
                        ),
                        tone=tone,
                    )
                    for depth, tone in ((3, 3), (4, 1))
                ),
                sources=(SWEEP, SWEEP_128X4, SWEEP_256X4),
                note=(
                    f"Exact average at {_hands(hands)} hands per seat, {base['steps']:,}-step refit at learning "
                    f"rate {_lr(base['lr'])}, seed {base['seed']}. No 3-layer network was trained at width 256."
                ),
            ),
            Figure(
                title=(
                    f"A {_steps(quad[hands]):,}-step refit cuts the {_net(quad[hands])} grade {quad_cuts[0]} to "
                    f"{quad_cuts[1]}% at {_hands(hands)} hands, and the run continued to {_hands(last)} flattens "
                    f"at {quad_half[last]['exploitability']:.3f}"
                ),
                kind="line",
                x=Axis("hands per seat", scale="log"),
                y=Axis(EXPLOITABILITY, scale="log", better="lower"),
                series=tuple(
                    Series(
                        name=f"{_steps(marks[hands]):,} steps, lr {_lr(marks[hands]['config']['lr'])}",
                        points=tuple((n, marks[n]["exploitability"]) for n in sorted(marks)),
                        tone=tone,
                    )
                    for marks, tone in refit
                ),
                sources=tuple(rel for rel, _ in REFIT_256X4),
                note=(
                    f"All four runs are {_net(quad[hands])}, seed {base['seed']}, exact average. Only the "
                    f"{_steps(quad_half[hands]):,}-step run at lr {_lr(quad_half[hands]['config']['lr'])} was "
                    f"graded past {_hands(max(quad))} hands."
                ),
            ),
        ),
        cites=(DEEP_CFR,),
    )


def _size_arms() -> list[dict]:
    """The five size arms at the sweep's hand count, narrowest and shallowest first.

    Out: each arm's exact-average grade record (`exploitability`, `config`,
    `hands_per_seat`) at 1M hands per seat with the spec's refit: three from
    the sweep's own file and one each from the two later runs. They are the
    bars of the size figure.
    """
    sweep = load(SWEEP)
    arms = [size["exact"] for size in sweep["sizes"].values()]
    arms += [_exact(rel)[sweep["hands_per_seat"]] for rel in (SWEEP_128X4, SWEEP_256X4)]
    return sorted(arms, key=lambda arm: (_width(arm), _depth(arm)))


def _cuts(grade: dict[tuple[int, int], float], *, doubled: str) -> list[tuple[str, str, int]]:
    """Every pair of size arms that differ by one width doubling, or by one added layer.

    In: `grade`, exploitability by (depth, width), and which dimension
    changes ('width' or 'depth'). Out: `(from, to, percent)` per pair, net
    names as printed and the whole-percent fall in exploitability, in size
    order. These are the percentages the size figure's title and the result
    quote.
    """
    pairs = []
    for depth, width in sorted(grade, key=lambda size: (size[1], size[0])):
        other = (depth, 2 * width) if doubled == "width" else (depth + 1, width)
        if other in grade:
            pairs.append((_name(depth, width), _name(*other), _cut(grade[depth, width], grade[other])))
    return pairs


def _parameters() -> dict[tuple[int, int], int]:
    """Parameter counts by (depth, width), as the distillation run recorded them for the same `Net`."""
    return {(arm["depth"], arm["width"]): arm["parameters"] for arm in load(DISTILL)["arms"].values()}


# ---------------------------------------------------------------------------
# Experiment 2: the LCFR table distilled into the same architecture
# ---------------------------------------------------------------------------


def distill() -> Experiment:
    """The distillation experiment: copies of the LCFR table by size, by fit length and by row sampling.

    Out: the `distill` experiment. The representational share of a copy is
    its distance above the teacher over Deep CFR's distance above the
    teacher, all three graded by the same exact best response.
    """
    results = load(DISTILL)
    teacher, deep, arms = results["teacher"], results["deep_cfr"], results["arms"]
    t, d = teacher["exploitability"], deep["exact"]["exploitability"]
    head = arms["4x256"]
    sizes = sorted((arm for name, arm in arms.items() if "-" not in name), key=lambda arm: arm["parameters"])
    fits = sorted(
        (arm for arm in arms.values() if _same(arm, head, but="steps")),
        key=lambda arm: arm["steps"],
    )
    uniform = next(arm for arm in arms.values() if not arm["weighted"])
    partial = sorted(
        (arm for arm in arms.values() if arm["train_fraction"] < 1),
        key=lambda arm: -arm["train_fraction"],
    )
    half = partial[0]
    wide = next(arm for arm in sizes if arm["parameters"] > head["parameters"])
    widest = sizes[-1]
    share = {arm["steps"]: round(100 * (arm["exploitability"] - t) / (d - t)) for arm in fits}
    longest = fits[-1]
    infosets = load(CENSUS)["infosets"]["total"]
    flat = (sizes[0]["parameters"], widest["parameters"])
    span = (fits[0]["steps"], longest["steps"])

    return Experiment(
        id="distill",
        title="Distilling the LCFR table",
        method="Supervised distillation of the tabular Linear CFR average strategy into the advantage-network architecture",
        what=(
            f"The teacher is the average strategy of tabular Linear CFR after {teacher['iteration']:,} iterations "
            f"({_hands(teacher['hands_per_seat'])} hands per seat). The advantage-network architecture is fitted to "
            f"it by supervised learning over all {infosets:,} information sets: cross-entropy between the teacher's "
            "action distribution and a softmax over the network's legal-action outputs, with minibatch rows "
            "sampled in proportion to the acting player's own reach probability under the teacher times the "
            f"number of deals the row stands for. The fit was run at {len(sizes)} sizes from {_net_of(sizes[0])} "
            f"to {_net_of(widest)}, each with {head['steps']:,} Adam steps of {head['batch']:,} rows on a cosine "
            f"schedule from {_lr(head['lr'])}. At {_net_of(head)} the fit was repeated with "
            f"{_listed([f'{arm["steps"]:,}' for arm in fits if arm is not head])} steps, with uniform row "
            f"sampling, and on a random {_listed([f'{arm["train_fraction"]:.0%}' for arm in partial])} of the "
            "rows. Every copy is frozen and graded by exact best response over the whole game."
        ),
        result=(
            f"The teacher grades {t:.4f}. Its {_net_of(head)} copy grades {head['exploitability']:.4f} after "
            f"{head['steps']:,} steps and {longest['exploitability']:.4f} after {longest['steps']:,}, against "
            f"{d:.4f} for Deep CFR's exact average with the same network (pot-normalised regret targets, "
            f"{_hands(deep['hands_per_seat'])} hands per seat). Representation therefore accounts for at most "
            f"{share[longest['steps']]}% of the gap between "
            f"Deep CFR and the table, and training for at least {100 - share[longest['steps']]}%. The "
            f"{_net_of(wide)} copy grades {wide['exploitability']:.4f}, within {wide['exploitability'] - t:.4f} of "
            f"the teacher, and the {_net_of(widest)} copy {widest['exploitability']:.4f}."
        ),
        status="SETTLED",
        headline=f"Representation accounts for at most {share[longest['steps']]}% of the gap to the table",
        date="2026-11-05",
        seeds=1,
        follows=("size-sweep",),
        stats=(
            Stat(f"{t:.4f}", f"LCFR teacher, {_hands(teacher['hands_per_seat'])} hands per seat"),
            Stat(f"{longest['exploitability']:.4f}", f"its {_net_of(head)} copy, {longest['steps']:,} steps"),
            Stat(f"{d:.4f}", f"Deep CFR exact average, {_net_of(head)}, {_hands(deep['hands_per_seat'])} hands per seat"),
        ),
        why=(
            "Deep CFR's plateau confounds the function class with the procedure that trains it. Distillation "
            "removes the procedure: a strategy the copy attains is one the architecture represents, so the copy's "
            "exploitability is an upper bound on the lowest the architecture can represent, and the teacher-to-copy "
            "gap is an upper bound on the representational part. The bound is loose in two known ways. Cross-entropy "
            "matches the teacher's probabilities and does not minimise exploitability, and the "
            f"{_net_of(head)} grade was still falling with fit length ({share[head['steps']]}% of the gap at "
            f"{head['steps']:,} steps, {share[longest['steps']]}% at {longest['steps']:,}). "
            "The shares read three grades on one axis and are "
            "not a decomposition of causes, since exploitability is not additive in a strategy's errors, and the "
            "two objects differ in kind: the copy is one network's softmax policy, while Deep CFR's graded average "
            "is accumulated exactly over the regret-matched outputs of every iteration's network.",
            f"Two ablations at {_net_of(head)} say where the fit's accuracy matters. Sampling rows uniformly "
            f"instead of by reach raises the copy's exploitability from {head['exploitability']:.4f} to "
            f"{uniform['exploitability']:.4f} ({uniform['exploitability'] / head['exploitability']:.1f}×): a best "
            "response gains at an information set in proportion to how often play arrives there, so the fit's "
            f"accuracy has to follow reach. A copy fitted to a random {half['train_fraction']:.0%} of the information sets "
            f"grades {half['exploitability']:.4f}, with reach-weighted error {half['rw_error_seen']:.4f} on the "
            f"rows it was fitted to and {half['rw_error_unseen']:.4f} on the rest, so with this feature encoding the "
            "network memorises the table and does not generalise across information sets. Whether the features, "
            "the architecture or the teacher's irregularity at rarely visited rows causes that was not separated. "
            "Every fit is one seed."
        ),
        figures=(
            Figure(
                title=(
                    f"The {_net_of(head)} copy of the table grades {head['exploitability']:.4f}, between the "
                    f"teacher's {t:.4f} and Deep CFR's {d:.4f}; at {_net_of(wide)} the copy grades "
                    f"{wide['exploitability']:.4f}"
                ),
                kind="line",
                x=Axis("advantage-network parameters", scale="log"),
                y=Axis(EXPLOITABILITY, scale="log", better="lower"),
                series=(
                    Series(
                        name=f"distilled copy, {head['steps']:,} steps",
                        points=tuple((arm["parameters"], arm["exploitability"]) for arm in sizes),
                        tone=2,
                    ),
                    Series(name="LCFR table (teacher)", points=tuple((x, t) for x in flat), tone=1),
                    Series(
                        name=f"Deep CFR exact average, {_net_of(head)}",
                        points=tuple((x, d) for x in flat),
                        tone=3,
                    ),
                ),
                sources=(DISTILL,),
                note=(
                    f"Copies left to right: {_listed([_net_of(arm) for arm in sizes])} "
                    f"({sizes[0]['parameters']:,} to {widest['parameters']:,} parameters). Deep CFR was trained to "
                    f"{_hands(deep['hands_per_seat'])} hands per seat only at {_net_of(head)} "
                    f"({head['parameters']:,} parameters); its level and the teacher's are drawn across for "
                    "reference."
                ),
            ),
            Figure(
                title=(
                    f"Longer fits lower the {_net_of(head)} copy from {fits[0]['exploitability']:.4f} to "
                    f"{longest['exploitability']:.4f}, and the representational share of the gap from "
                    f"{share[fits[0]['steps']]}% to {share[longest['steps']]}%"
                ),
                kind="line",
                x=Axis("Adam steps in the distillation fit", scale="log"),
                y=Axis(EXPLOITABILITY, better="lower"),
                series=(
                    Series(
                        name=f"distilled {_net_of(head)} copy",
                        points=tuple((arm["steps"], arm["exploitability"]) for arm in fits),
                        tone=2,
                    ),
                    Series(name="LCFR table (teacher)", points=tuple((x, t) for x in span), tone=1),
                    Series(
                        name=f"Deep CFR exact average, {_net_of(head)}",
                        points=tuple((x, d) for x in span),
                        tone=3,
                    ),
                ),
                sources=(DISTILL,),
                note=(
                    "Each point is a separate fit with its own cosine schedule, not a checkpoint of one fit. The "
                    "share is the copy's distance above the teacher over Deep CFR's distance above the teacher."
                ),
            ),
            Figure(
                title=(
                    f"Uniform row sampling raises the {_net_of(head)} copy's exploitability "
                    f"{uniform['exploitability'] / head['exploitability']:.1f}×; fitting a random "
                    f"{half['train_fraction']:.0%} of the information sets raises it "
                    f"{half['exploitability'] / head['exploitability']:.1f}×"
                ),
                kind="bars",
                x=Axis("rows the copy was fitted to, and how they were sampled", scale="band"),
                y=Axis(EXPLOITABILITY, better="lower"),
                series=(
                    Series(
                        name=f"distilled {_net_of(head)} copy, {head['steps']:,} steps",
                        points=(
                            ("all rows, by reach", head["exploitability"]),
                            ("all rows, uniform", uniform["exploitability"]),
                            *(
                                (f"{arm['train_fraction']:.0%} of rows, by reach", arm["exploitability"])
                                for arm in partial
                            ),
                        ),
                        tone=2,
                    ),
                ),
                sources=(DISTILL,),
                note="Every copy is graded on the whole game, including the rows a partial fit never saw.",
            ),
        ),
        cites=(DEEP_CFR, DISCOUNTED_CFR),
    )


def _same(arm: dict, head: dict, *, but: str) -> bool:
    """Whether a distillation arm is the headline fit with only `but` allowed to differ.

    In: two arm records from the results file and one config field name.
    Out: True when width, depth, row weighting and training fraction match,
    which picks the fit-length arms out of the ablations.
    """
    fields = {"width", "depth", "weighted", "train_fraction", "steps"} - {but}
    return all(arm[field] == head[field] for field in fields)


# ---------------------------------------------------------------------------
# Reading a grade file
# ---------------------------------------------------------------------------


def _exact(rel: str) -> dict[int, dict]:
    """A run's exact-average grade records by hands per seat.

    In: a grade file keyed `deep/<t>/<exact|pi|current>`. Out: the `exact`
    records keyed by their own `hands_per_seat`, so a mark is looked up by
    the hands it was trained on and never by a typed iteration.
    """
    return {record["hands_per_seat"]: record for key, record in load(rel).items() if key.endswith("/exact")}


def _width(record: dict) -> int:
    """Hidden-layer width of the net a grade record was trained with."""
    return record["config"]["width"]


def _depth(record: dict) -> int:
    """Number of hidden layers of the net a grade record was trained with."""
    return record["config"]["depth"]


def _steps(record: dict) -> int:
    """Adam steps per refit in the run a grade record belongs to."""
    return record["config"]["steps"]


def _by_net(arms: list[dict], name: str) -> dict:
    """The size arm whose printed name (`3 × 64`) is `name`."""
    return next(arm for arm in arms if _net(arm) == name)


# ---------------------------------------------------------------------------
# Printing
# ---------------------------------------------------------------------------


def _name(depth: int, width: int) -> str:
    """A net's printed name, depth × width: 3 hidden layers of 64 units is `3 × 64`."""
    return f"{depth} × {width}"


def _net(record: dict) -> str:
    """The printed name of the net a Deep CFR grade record was trained with."""
    return _name(_depth(record), _width(record))


def _net_of(arm: dict) -> str:
    """The printed name of a distillation arm's net, whose size sits at the record's top level."""
    return _name(arm["depth"], arm["width"])


def _cut(before: float | dict, after: float | dict) -> int:
    """The whole-percent fall from one exploitability to another; grade records are read for theirs."""
    a, b = (x["exploitability"] if isinstance(x, dict) else x for x in (before, after))
    return round(100 * (1 - b / a))


def _hands(n: int) -> str:
    """A hand count as the map prints it: 200000 is `200k`, 1000000 is `1M`."""
    return f"{n // 1_000_000}M" if n >= 1_000_000 else f"{n // 1_000}k"


def _lr(rate: float) -> str:
    """A learning rate in the form the runs are named by: 0.001 is `1e-3`, 0.0005 is `5e-4`."""
    mantissa, exponent = f"{rate:.0e}".split("e")
    return f"{mantissa}e{int(exponent)}"


def _listed(items: list[str]) -> str:
    """Items joined as prose: `a`, `a and b`, `a, b and c`."""
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} and {items[-1]}"
