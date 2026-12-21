# Pre-registration: the targeted-sampling race on rung 4

**Status: draft of 2026-12-01, awaiting Alec's OK on the arms, the metrics and the win rule.
No graded run has started.** Amendments go under "Amendments" at the end, dated; nothing above
that line is edited once a run has started. The design this tests is the targeted-sampling
plan's (PRs #89, #91, #93, #94); the launcher, the grading and the verdict are
`scripts/deepcfr/targeting_experiment.py`, `targeting_variance.py` and `targeting_analysis.py`.

## The question: does aiming the boost at the leaks beat plain sampling, and how finely must it aim?

Rung 4's Deep CFR learns each infoset's regret from the samples the walks bank there, one noisy
draw per visit, most of the noise the opponent's hidden hand. The boost (#94) adds, at B chosen
infosets per seat per iteration, one extra sample with that hand summed out — a play-out against
the opponent's whole range — at the weight the walk's own samples would have carried, and turns
those samples off. Every targeted infoset is learned at the same expected weight and the same
expected regret; what changes is the variance, and only where one range-summed play-out's
variance is under a walk sample's over the visits, σ_b² < σ_w² / (K · p). The race measures
whether that lowers the exact average's exploitability faster, and whether the aim must name
infosets (which full Drawmaha cannot) or may name betting lines or line × hand class (which it can).

## The arms: one baseline, one control, three aims, and an optional fourth aim

Every boosted arm is `TargetSpec(granularity=<arm>, alpha=0.0)` with the defaults settled on
2026-11-09: B = 500 rows per seat per iteration, R = 25 iterations between refreshes, the leak
measured on the frozen exact average, draws inside the pool ∝ the walk's arrival, noise cap 20,
pool 20 × B reached rows. A boosted row is one play-out under `Sampling()`, the walk's own
sampling below the row against the whole opponent range.

| arm | aim | what it shows |
|---|---|---|
| `none` | no `TargetSpec`: today's run bit for bit | the baseline |
| `random` | B rows a seat drawn ∝ arrival from the whole seat | the control: boosted rows with no aim |
| `infoset` | the B best rows by leak × noise | the most concentration possible; cannot carry to full Drawmaha |
| `line` | the leakiest of the 141 public points, pooled to 20 × B reached rows | a grain full Drawmaha can name |
| `line_class` | the same over the 3,870 line × hand-class groups | the finer nameable grain |
| `line_r2` | `line` with `round_two_only=True` | **optional, for Alec**: round-1 lines leak most per row and cost ~100× more to boost (#93); this asks whether the budget is better spent in round 2 |

The default matrix is the first five. `line_r2` is built and not run unless Alec adds it.

## The tiers: a table screen, then the network final

| | tier `table` | tier `net` |
|---|---|---|
| learner | `TableLearner`: LCFR's running bank over the memory (new in this PR; equal to the oracle learner while nothing is evicted) | `NetLearner`, the `pot_0.5-256x4-s16000-lr5e-4` arm: 4 × 256, 16,000 Adam steps, lr 5e-4, regret targets ÷ √pot, device mps |
| K | 10,000 walks per seat per iteration | 10,000 |
| capacity | 50M rows a memory | 50M |
| target | t = 200 (2M hands per seat) | t = 200 |
| grid | 10, 20, 50, 100, 200 | 10, 20, 50, 100, 200 |
| graded objects | exact average, current iterate | exact average, Π, current iterate |
| arms | all five (plus `line_r2` if added) | `none`, `random`, and the qualifiers |
| seeds | 0, 1, 2 | 0, 1, 2 |
| venue | this Mac | **undecided, Alec's**: this Mac in sequence, or Modal (a follow-up PR: the grader-backed refresher is not in the Modal image) |

Seeds are paired: the same seed is the same walks in every arm (the boost and the target draw
run on their own streams), so a seed's arms differ only by the boost until their strategies
drift apart. Runs go seed-major (every arm at seed 0, then seed 1, then seed 2), so the first
third of the matrix already shows every arm once.

## The metrics

**Primary:** the exact average's exploitability at t = 200, from the exact grader, in chips per
hand (the number every rung-4 arm is scored on in `docs/notes/rung4-run-log.md`).

**Secondary, reported beside it and not the verdict unless Alec promotes it:**

- *Equal wall clock.* A boosted table iteration costs about 3.2× a plain one, so an
  equal-iteration win can be an equal-time loss. For each seed, the boosted arm's exact average
  is read at the training clock the baseline took to reach t = 200, by log-linear interpolation
  between the two marks that bracket that clock:

  log e(τ) = log e(tₖ) + (log e(tₖ₊₁) − log e(tₖ)) · (τ − cₖ) / (cₖ₊₁ − cₖ)

  with cₖ the training clock through mark tₖ (each iteration's seconds summed, saves excluded,
  refreshes included) and e(tₖ) the exact average's exploitability there. Past the last mark the
  last value is used and flagged, and the flagged seed still counts: the arm finished inside
  that clock, so its last value is a floor on what the unspent clock would have read. The same
  win rule is then applied to those readings.
- The current iterate at every mark, and at the net tier Π.
- The whole curve, exact average against hands and against clock, every mark, every seed.

## The win rule: lower in every seed pair, and 10% lower on average

Arm A beats arm B at a mark when A's exact-average exploitability is lower than B's in all three
seed pairs and the mean relative gain, the mean over seeds of (B − A) / B, is at least 10%. The
10% is the bar the run log and the size sweep already use for a one-seed difference; three seeds
is the fewest that make "all pairs" mean anything. Check case (the plan's): baseline 0.086,
0.091, 0.083 against 0.074, 0.080, 0.075 is a win — lower in every pair, 12.0% on average,
though one pair alone gains 9.6%. Lower in two pairs of three is not a win; lower everywhere by
8% is not a win. The mean is the mean of the three per-seed ratios, not a ratio of means. Three
seeds make this a screen, not a significance test: lower in three of three pairs happens one
time in eight with no effect at all, before the 10% margin, so a pass says "worth the net tier",
and the per-seed values are reported beside every mean so the spread is read, not inferred.

Every boosted arm is judged twice: against `none` (does the boost help) and against `random`
(does the aim help beyond boosting anywhere). An arm that beats `none` and not `random` is
reported as "boosted rows help wherever they land".

**Qualifiers for the net tier:** `none`, `random`, and the boosted arms that beat `none` by the
rule, ranked by mean gain, at most two. If none qualifies, the net tier runs `none` and `random`
only if Alec wants the control's reading at the net; otherwise the race ends at the table with a
negative result, which is a result.

## Diagnostics read before the verdict

1. **`rows.skipped`** summed over a run must be at most 1% of 2 · B · t: a skipped row is a
   drawn row left untreated (zero arrival, or a weight that would read as a walk row's), so a
   larger share means the arm's budget was not B.
2. **`rows.turned_down`**, cumulative, against capacity: the walk's rows at targeted infosets
   are kept at weight 0 and hold reservoir slots. Seat 0 offers about 172,000 rows an iteration,
   34.4M to t = 200 against 50M; the turned-down rows add their share. If any memory reaches
   capacity before t = 200 the reservoir evicts, the pairing with `none` breaks, and the
   `TableLearner` refuses (it banks appended rows only); the run is then reported as evicting
   and the comparison at that seed is void.
3. **The variance ratio** at the t = 200 mark of each boosted table run
   (`targeting_variance.py`): for up to 60 targeted rows per stage, M = 16 play-outs under
   `Sampling()` give σ_b², M under `Sampling(opponent_range=1)` — the walk's own sample, one
   dealt opponent hand — give σ_w², the exact arrival gives p, and the ratio
   σ_b² / (σ_w² / (K · p)) says whether the boosted row is quieter (ratio < 1) than the K · p
   walk samples it replaces at that row. A win without ratios under 1 would be unexplained; a
   loss with ratios far under 1 would say the limit is not sampling noise.
4. **Where the boost went:** the exact average's leak by stage and by line at t = 200 for every
   run, beside the grade, so a win can be read as "the targeted lines got quieter" or not.
5. **Cost:** the boost's and the refresh's seconds as a share of the training clock, per arm.

## Budget, from measurements, not grades

*Superseded in part by the amendment of 2026-12-01 below, which has the launcher's own measurements.*

Timings, not grades, so none of them is read from a committed file; the grade files will carry
the measured clock. The handoff's numbers were measured by the previous agent on 2026-11-09 at
K = 10,000 with the oracle learner at low t (its logs were lost with its workspace); the rest
were measured today on this Mac (18 cores, 48 GB).

| what | seconds | source |
|---|---|---|
| plain table iteration, K = 10,000 | ≈ 22 | handoff, 2026-11-09 |
| `line` iteration, K = 10,000 (boost ≈ 35 s a seat pair, the rest the walks and the merge) | ≈ 71 | handoff, 2026-11-09 |
| `OracleLearner.write` over 34.4M rows (t = 200's memory) | 23.4 | today; the reason Tier 1 uses `TableLearner`, whose bank is per iteration |
| `ExactAverage.frozen` | 0.3 | today |
| `gains_by_row` on the uniform average (the first refresh grades this) | 188 | today |
| `BoostTargets.build` | 8.8 | today |
| arrivals, a line pool | ≈ 0.24 ms a row (69 s on 284,100 rows) | today; a race pool is ≈ 45,000 rows a seat (#93) |
| arrivals, the random arm's whole-seat pool, both seats | ≈ 1,012 (16 min 52 s) | #93 |
| a `line` refresh in a run, t = 1 | 1,380 | handoff; **unexplained**: the pieces above sum to ≈ 220–300 s; budgeted at 300 s a refresh with a 1,400 s allowance for the first, and measured again by the launcher's whole-game smoke (see Amendments) |

Per run, 200 iterations, 8 refreshes (t = 1, 26, …, 176):

| run | hours |
|---|---|
| `table-none` | 200 × 22 s ≈ 1.2 |
| `table-infoset`, `-line`, `-line_class` | 200 × 71 s + 1,400 s + 7 × 300 s ≈ 4.9 |
| `table-random` | 200 × 71 s + 8 × 1,020 s ≈ 6.2 |
| the table matrix, 15 runs | 3 × 1.2 + 9 × 4.9 + 3 × 6.2 ≈ 66 sequential; ≈ 23 with three launcher processes (one per seed, W = 5 each) |
| `net-none` on this Mac | 200 × ≈ 200 s ≈ 11 (the run log's 175–240 s an iteration, mps, W = 16) |
| a boosted net run on this Mac | ≈ 13.5 |
| the net matrix, 9 runs, on this Mac | ≈ 114 sequential, 4.8 days; the one GPU is not shared |
| the net matrix on Modal | the plan's $90–120 is unverified; a CPU refit of 16,000 steps is about 250 s a seat (the run log's 127 s at 8,000), so ≈ 30 h a run in parallel containers |

Disk: a table run's five marks hold its three memories (up to ≈ 60M rows, 28 bytes each, at
t = 200) and two 200 MB table models, about 10 GB a run at the top end, 150 GB for the matrix,
of 486 GB free today; a graded run's marks can go.

## Abort rules

- A run whose cumulative `skipped` passes 1% of 2 · B · t is stopped and reported; its arm is
  re-run only after the cause is found.
- A run that evicts (any memory at capacity before t = 200) is stopped where the learner
  refuses, reported, and its seed's comparison is void.
- A boosted table arm whose exact average at t = 50 is above the baseline's by more than 50%
  in every seed is stopped at t = 100 and reported; it counts as a loss (the run log's
  early-warning habit: compare at t ≥ 50, since the boost may be worse early).

## Open for Alec, not decided here

1. The net tier's venue: this Mac in sequence (≈ 5 days) or Modal (a follow-up PR puts the
   grader-backed refresher in the image; the price is unverified).
2. Whether `line_r2` joins the table matrix (+3 runs, ≈ 15 h sequential).
3. Whether equal wall clock is a co-primary at the table tier, or stays secondary.
4. Whether the LCFR 20M reference run (paused at 11,903,908) finishes first; the race does not
   need it.
5. The run order (seed-major is the default) and how many launcher processes at once.

## Amendments

**2026-12-01, after the launcher's whole-game smoke (before any graded run; the budget above is
superseded by this table).** One boosted `line` iteration at K = 10,000, W = 8, on this Mac with
nothing else running (`scripts/deepcfr/targeting_experiment.py --tier table --arms line --seeds 0
--target 1 --grid 1 --walks 10000 --capacity 5000000`), then its mark graded:

| what | seconds |
|---|---|
| the refresh at t = 1 (`leak = average`, two grader walks + the line pool's arrivals) | 205.5 |
| the walks, seat 0 / seat 1 | 14.3 / 8.8 |
| the boost, seat 0 / seat 1 (500 rows each, none skipped) | 40.5 / 24.5 |
| one boosted iteration, refresh excluded | ≈ 90 |
| a plain iteration (the walks and the merge) | ≈ 24 |
| one exact grade (`exact` / `current` at t = 1) | 289 / 245 |
| the leak by line at the last mark (`gains_by_row`) | ≈ 190 |

Rows an iteration: seat 0 offers 173,115 advantage rows, seat 1 100,367 (34.6M and 20.1M by
t = 200 against 50M, so no advantage memory evicts); the policy memory takes 438,250 a seat
pair, so it fills at t ≈ 114 and evicts from there, which is its normal operation and touches
nothing the table tier reads. Turned-down rows: 2,656 and 1,901 an iteration, about 0.5M by
t = 200. The grades of the same run made twice agree to every printed digit (4.8826 exact,
4.6959 current at t = 1), as the loop's determinism promises.

**The handoff's 1,380 s first refresh is explained: concurrent load.** The same refresh read
1,386.5 s in a first smoke run while other test runs shared the machine, and 205.5 s alone;
a `current` grade read 1,435 s beside a profiled process and 245 s alone; two grader walks run
at once cost 242 s each against 188 s alone. So the grader and the refresh slow by a third
with one neighbour and several-fold under a heavier mix. (BLAS threads are not it: pinning
Apple's Accelerate to one thread made a walk slower, 248 s alone and 440–500 s in a pair.)

Per run at the table tier, 200 iterations, 8 refreshes, 5 marks graded on two columns:

| run | hours |
|---|---|
| `table-none` | 200 × 24 s + 10 grades ≈ 1.3 + 0.8 |
| `table-infoset`, `-line`, `-line_class` | 200 × 90 s + 8 × 206 s + 10 grades + the leak ≈ 5.5 + 0.8 |
| `table-random` | 200 × 90 s + 8 × 1,020 s + 10 grades + the leak ≈ 7.3 + 0.8 |
| the matrix, 15 runs, one launcher at a time | ≈ 75 training + 12 grading ≈ 87, about 3.6 days |

The earlier "≈ 23 hours with three launcher processes" is withdrawn: today's readings say
concurrent work slows the refresh and the grader by a third to several-fold, so three at once
would have to be measured as a pair first. `--grade-only` in a second process can grade a
finished run while the next trains, which overlaps the 12 grading hours with training at the
cost of that slowdown. The net tier's hours above stand, each run plus about 5 marks × 3
grades × 4.5 min ≈ 1.1 h of grading.

**2026-12-03, Alec's decisions on the open items (before any graded run).** Item 1: the race
runs on Modal, both tiers (`scripts/deepcfr/modal_race.py`, one container per run, W = 8 as on
the Mac so each cell is the cell the Mac would train). Item 2: `line_r2` joins the table matrix,
so the table tier is six arms × three seeds, 18 runs. Item 5: every cell at once, one container
each; the cross-container slowdown measured on the Mac does not arise, since no two runs share a
machine. Items 3 and 4 are unchanged: equal wall clock stays secondary, and the LCFR 20M run is
not waited for. The secondary reading now uses Modal's clock, about 3.6× this Mac's per plain
table iteration (32 s against 8.8 s at t = 5), the same for every arm, so the ratios it compares
are unaffected; the hours are not comparable with the Mac's budget above. The net tier runs `none`, `random` and the table tier's qualifiers, as above.

**2026-12-18, a sixth aim, `pcs`: every hero hand at a public spot from one shared play-out
(before any graded `pcs` run; nothing above this line is edited).** The table tier's verdict of
2026-12-06 read the boost as cutting per-visit noise, not leak: the best arm, `infoset`, was 1.2%
under `none` at t = 200 in every seed, far short of the 10% bar, and about 3.5× worse at equal
clock, since its boost took 83% of the training clock. Each of its boosted rows is Johanson et
al.'s *self-public* chance sampling (2012): one hero infoset against the opponent's whole range,
the hidden hand summed out. Their *public* chance sampling pays the same play-out once per PUBLIC
spot and reads a row for every hero hand there, and its claimed gain is not a quieter row but
more rows per second. The race never asked whether too few updates per hand is what limits the
exact average at t = 200; this arm asks it.

*The arm.* `TargetSpec(granularity="pcs", alpha=0.0, budget=B_s)`, the same α, R = 25, noise
cap, pool rule (the `pool × B_s` best spots by leak × noise per reached row, whole) and leak on
the exact average as the other aims. A spot is a public point and the suit pattern of its board
(`boost_target.spots`: 5,185 in the game, 2,575 of seat 0's and 2,610 of seat 1's; a one-card
spot holds 194 rows, a two-card spot 151–286 before a throw and 1,445–2,860 after one). Each
iteration draws B_s spots of the pool without replacement ∝ the summed arrival of each spot's
rows (`TargetSet.spots_for`), and EVERY row of a drawn spot is boosted from one play-out
(`BoostTargets.spot_targets`, under the walk's own `Sampling()` against the whole range), at the
unchanged weight (1 − α) · K · arrival with the walk's rows there turned to α. Within a spot the
rows share the second board card, the opponent's replacements and the opponent's action line, so
they are correlated; each is unbiased, and under `EXACT` the spot call equals the per-row call
row for row (`tests/minidrawmaha/test_boost_spot.py`). Rows of a drawn spot with zero arrival
under the phase's σ are skipped and counted; the skipped-share diagnostic for this arm is skipped
over the rows of the drawn spots (boosted + skipped), since B_s counts spots.

*Stage 0, measured before the arm was built (the gate was: stop under about 5× on either count).*
Sharing: the walk enumerates hero's own actions, so a row's arrival carries the deck's and the
opponent's reach and never hero's σ, and every live hero state at a spot arrives about equally;
the effective number of rows sharing a spot, (Σa)²/Σa², read 182–186 of 194 at one-card spots,
279–281 of 286 and 2,753–2,781 of 2,860 at two-card spots. Speedup, one spot call against its
rows' per-row calls under the walk's sampling: 47–73× on a table where nothing prunes, 39–63×
under the infoset-s0 run's σ at t = 200 (per spot 0.25 s in round 1, 0.04–0.09 s at the draw,
0.006–0.07 s in round 2, against 1.4–65 ms a row). The sorted-sweep showdown of the paper was not
built: the showdown is not where the time goes at 455 hands. The `infoset` arm's own 500 rows a
seat at t = 200 fell in 27–29 spots, all in round 1 and the draw.

*Equal compute, not equal rows.* B_s is set so the arm's boost costs what the `infoset` arm's did
on this Mac — about 35 s for seat 0 and 22 s for seat 1 an iteration, 57 s in all, read off the Mac-run iterations of infoset-s0 near t = 200 — so an equal-iteration comparison with `infoset` is an
equal-compute one by construction. Under the infoset-s0 σ a drawn spot cost 0.061 s (seat 0) and
0.070 s (seat 1) and yielded about 1,500 rows in expectation under that σ (the runs read 1,400–1,650 a
spot, the same quantity under their own σ), with the draw landing 78% in round 2,
12% at the draw and 10% in round 1 (`.context/stage0/speedup.json`, outside the repo); the
launcher's whole-game smoke of two iterations at 435 spots then read 31.0 + 19.4 s and 29.0 + 22.0 s
for the two seats' boosts, with 730,000 and 495,000 rows boosted at t = 1 and 612,000 and
678,000 at t = 2. B_s = 490, the budget that lands on 57 s.
That is about 690,000 boosted rows a seat an iteration against the walk's 173,000, so the
arm's memories are 250M rows (`PCS_CAPACITY`) where the race's are 50M: a capacity is a storage
limit, nothing evicts in either run before t = 200, and the table learner refuses a full memory,
so the change moves no number; it is recorded because `DeepConfig.capacity` is in every mark's
config.

*What is compared, and the win rule.* The primary reading is unchanged: the exact average's
exploitability at t = 200, `pcs` against `none` and against `random` by the rule above (lower in
every seed pair, 10% on average), and additionally against `infoset`, the arm it is calibrated
to. Equal wall clock is reported beside it with this Mac's clocks: `none` is re-run here at seeds
0, 1, 2 for its clock (and as a check that the Mac reproduces the Modal cells' grades, which
PR #98 made bit-identical), and `pcs` is read at `none`'s clock by the log-linear rule. The
Modal cells' grades of `none`, `random` and `infoset` are reused for the equal-iteration readings.
A seed-swap placebo is read beside every comparison: the same rule with the reference's seeds
rotated by one (`targeting_analysis.seed_swap`). It tests the rule's every-pair-lower condition
with the pairing broken — lower in every unpaired pair means the arm's seeds sit under the
reference's as sets, not merely each under its own paired walk, which one lucky walk against one
unlucky one can arrange — while the mean gain barely moves under a swap (the same reference
values enter it) and is reported for completeness only. Abort rules as above but for the skipped
share, which is read over the rows of the drawn spots and reported, not aborted on: the smoke
skipped 170,000 of seat 1's 665,000 drawn rows at t = 1 and 2–9% at t = 2, and a skipped row of
this arm is, by construction, one whose arrival is zero under the phase's σ (a float32 weight
landing exactly on 1 or 0 at positive arrival is a measure-zero coincidence) — a hero hand that
clashes with every opponent hand the thinning σ still reaches, which no walk can visit and
which the spot call computes for free beside its reachable rows. The budget is spots, every
drawn spot is paid for, so the share says where σ has moved since the refresh, not that the
budget was short.

*Venue and budget.* This Mac, one launcher at a time (`targeting_experiment.py --tier table
--arms pcs --seeds s` then `--arms none --seeds s`, seed by seed), never Modal. A `pcs`
iteration is about 65 s (the smoke's 59 s at 435 spots, scaled) and a refresh 116 s in the smoke
(two grader walks and the pool's spot arrivals), so a `pcs` run is about 3.9 h of training and
0.8 h of grading, a `none` run 0.6 h and 0.8 h; the six runs about 18 h in sequence, started
2026-12-18 at about midnight. Disk: a `pcs` run's
marks and resume about 30 GB.

*Out of scope.* Replacing the walks themselves with public chance sampling (a PCS base learner
at rung 3, every hero hand of every walk from one play-out) is the larger test of the same
hypothesis and is not built here; it is the follow-up if this arm is null, since a null here
says only that the boost's 500 spots an iteration are not where more updates per hand would
have helped.

**2026-12-19, a note on the `pcs` pool, read off the code after the first cell had started
(nothing above is edited).** The pool rule above, the `pool × B` best spots, is 20 × 490 = 9,800
spots at this budget, and a seat has 2,575 or 2,610: the pool is every spot with a reached row,
the leak × noise ranking is inert for this arm, and the draw each iteration is by the last
refresh's summed arrival alone: arrival-weighted and unaimed, at equal compute. That is still the
test the amendment names — whether many rows at once beat one row at a time — but it is not an
aimed arm, so the `pcs` against `infoset` contrast mixes two changes, the shared play-out and the
loss of aiming, and does not isolate the sharing; the contrast against `none` is clean. An aimed
`pcs` would be a smaller pool (`pool` of 1 or 2) and is a separate cell. Its
skipped share, 0.7% and 1.6% by seat on seed 0, is the rows of drawn spots whose arrival had gone
to zero since the refresh, as the amendment says. Seed 0's readings at t = 200: `pcs` 0.1397
against `none` 0.6252 (the Mac's `none` reproduces the Modal cell to every digit) and `infoset`
0.6169; at `none`'s clock of 1,478 s the `pcs` curve reads 0.641 by the log-linear rule. So at
equal iterations `pcs` has far lower exploitability (0.1397 against 0.6252) and at equal wall
clock it is no better (0.641 against 0.625), as its clock to t = 200 implies: 14,012 s against
`none`'s 1,478 s on this Mac, 9.5×, where a boosted `infoset` iteration was 3.2× a plain one; the pre-registered primary reading is the equal-iteration one
at t = 200 over three seeds, and nothing is claimed before it and the placebo have run.

**2026-12-22, the `pcs` dose curve: fewer spots, and round 2 only (written before any cell of it
ran; nothing above is edited).** The three-seed reading of `pcs` (77% under `none` at t = 200, every
seed) passed at equal iterations and lost at equal clock: plain sampling given `pcs`'s 9× clock
reaches lower, and the break-even is about 4.5× a plain iteration. The sorted showdown (`f314dcc`)
cut a `pcs` iteration to about 6.5× on the quiet iterations of one seed-0 run, at the same grades
to within 1%. This amendment asks which of the two levers on a `pcs` iteration's cost keeps the
per-hand gain: the spots drawn, B, and `round_two_only`, which drops the 55 (seat 0) and 90 (seat 1)
round-1 and draw spots, few but drawn most often and dearest.

*Cells.* `pcs` at B = 490, 250, 100, each with `round_two_only` off and on (`pcs`, `pcs_b250`,
`pcs_b100`, `pcs_r2`, `pcs_b250_r2`, `pcs_b100_r2`), seeds 0 and 1, table tier, t = 200, on Modal
(`modal_race.py`, 48 GB). `pcs` at seed 0 is the Mac's sorted run, reused only if a Modal smoke of
`pcs` seed 0 to t = 10 reads its 1.2344 to every printed digit; otherwise it is re-run with the
rest. `none` at seeds 0 and 1 is the race's, graded. Two seeds, not three: this is exploratory,
and it does not reopen the race's verdict.

*Clocks.* Modal's clock is not compared with the Mac's. Each of the seven configurations is timed
on this Mac alone, about 20 iterations each, one after another, with nothing else running; a run's
walk seconds (which no arm changes) are the load gauge, and an iteration whose walks read more
than 15% over `none`'s is excluded. A cell's equal-clock curve is its graded marks at its config's
seconds per iteration.

*Decision rule.* A configuration earns the net tier if, on both seeds, its exact average at
t = 200 is lower than what plain sampling reaches at the same wall clock (`none` at t = 200 for the
clock's first 2M hands, rung 3's tabular LCFR beyond, as the visual report of 2026-12-20 priced
it), that is, if its iteration costs less than its own break-even multiple. If none does, the
cheapest configuration's shortfall is reported and `pcs` at the table tier is closed. Every cell is
reported, whichever way it reads.

*Abort.* The Modal spend is capped at $160 by Alec; cells stop if the projected total passes $120,
or a container runs out of its 48 GB.

*Clocks, revised the same day before any cell ran.* The Mac is busy with the VR-MCCFR net tier for
days, so the seven configurations are timed instead on one Modal container (`modal_race.py`'s
`time_arms`), 20 iterations each, one after another: on one host with nothing beside it, the cost
multiple of each config over `none` is clean, and it is the multiple the decision rule reads. Mac
minutes, where a figure needs them, are the multiple times the race's quiet-Mac `none` iteration
(7.9 s). Each race cell's own log is the cross-check: its iteration seconds over its walk seconds,
work every arm shares, is a multiple free of the host's speed.

