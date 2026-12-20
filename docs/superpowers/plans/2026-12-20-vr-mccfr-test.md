# VR-MCCFR Test Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Measure whether a VR-MCCFR baseline (Schmid et al. 2019) on the walk's sampled values lowers mini-drawmaha's exploitability per hand on the rung-3 table and makes the rung-4 refit's labels cleaner, in about 12 Mac hours, and report it.

**Architecture:** One keyword-only `baseline` on `mccfr.traverse` corrects the two sampled return sites (the chance branch and the opponent branch) with Σₒ qₒ·bₒ + (û − b_picked); `baseline=None` is today's walk byte for byte. A `Baseline` is a flat float64 array indexed by a scheme (`row`: the opponent's table slots; `class`: public node × each seat's hand class × outcome; `both`), read during a phase and updated after it from the walk's records by a decaying average, so lockstep's read-only phase, the W-independence and the resume all hold. The race harness grows a `vr_*` arm; a measurement script reads the removable share of the noise with the boost engine's `Sampling` knobs and the VR walk itself.

**Tech Stack:** Python 3.12, NumPy; torch only for the Stage-2 refit (the `deep` extra); pytest.

**Spec:** `/Users/alec/conductor/workspaces/drawmaha-solver/lahore/.context/vr-mccfr-rediscovery-2026-12-20.md` (the amended plan) and `/Users/alec/Desktop/Claude/poker/vr-mccfr-context/handoff-20261220-vr-mccfr.md` (Alec's request and constraints).

## Global Constraints

- No Modal. Everything runs on this Mac, niced (`nice -n 10`) beside the PCS race; `caffeinate -i` on every long run.
- Total compute about 12 hours: Stage 0 ≈ 1.5 h, Stage 1 ≈ 6.5 h, Stage 2 ≈ 1.5 h, slack for grades.
- Pre-register arms, metrics and the win rule in `docs/notes/vr-preregistration.md` BEFORE any graded run; amendments dated and appended.
- ≥ 3 seeds per arm, paired with the race's `none` seeds; a seed-swap placebo; equal-iteration and equal-clock views.
- `baseline=None` must reproduce today's walk bit for bit: `tests/minidrawmaha/test_lockstep.py` and `tests/deepcfr/test_train.py`'s oracle pin stay green untouched.
- Every function and class added gets a 2–4 line docstring: inputs → outputs with shapes and units, what they mean in poker terms, what the function is for.
- Graders never import the solver (`exploitability.py` untouched); `boost_target.py` never imports the grader.
- The two reach weights of `RegretMatcher.update` stay keyword-only (untouched here).
- Commit subjects `feat(rung3): …` / `feat(rung4): …`; the PR branches from main (fad13ad) and targets main; never stack on #99.

## Review Focus

1. A baseline read at a node whose outcome count differs from the stored slot's width (a draw decision's 4 columns against a betting node's 2 or 3) must raise, not read past the slot — Task 2's `locate` test pins widths.
2. A chance node whose `chance_outcomes` probabilities are not uniform (Leduc's are; mini-drawmaha's are) must still weight the baseline by q — Task 3's Leduc test uses the real probabilities.
3. The update must apply records in walk order with duplicates (one slot sampled twice in a phase) folded sequentially — Task 2's duplicate test.
4. A resumed run must load the baseline array or refuse by name — Task 5's resume test.
5. `Sampling(opponent_range=1, everything else None)` is "one hand, below enumerated": its play-outs must vary only through the hand — Task 1's test on the restricted deal checks that two play-outs with the same drawn hand agree.

---

### Task 1: The ceiling measurement script (Stage 0, part b)

**Files:**
- Create: `scripts/minidrawmaha/vr_ceiling.py`
- Test: `tests/minidrawmaha/test_vr_ceiling.py`

**Interfaces:**
- Consumes: `boost_target.BoostTargets.build/targets/sigma`, `boost_target.Sampling`, `lockstep.walk`, `lockstep.load_lockstep`, `table_learner.TableLearner`, `targeting.row_offsets`, `enumeration.public_decision_points`.
- Produces: `HAND_ONLY = Sampling(opponent_range=1, board_cards=None, opponent_draws=None, hero_draws=None, opponent_actions=None)`; `WALK = Sampling(opponent_range=1)`; `SOURCES: dict[str, Sampling]` (one source sampled, the rest exact, for the anatomy); `stage_of_rows(rows) -> np.ndarray[str]`; `visited_rows(table, seed, walks, seat) -> np.ndarray` (traverser rows of plain walks, ∝ arrival); `decompose(exact, sigma, *, seat, rows, playouts, seed) -> dict` with per-row `total`, `hand`, `removable = total − hand` (variance summed over legal columns, ddof 1) and per-source variances; `summary(stage, measured, leak_by_stage) -> dict` with per-stage medians, means, the removable share, and the leak-weighted share; `main` writing one JSON per σ under `figures/rung3/vr/ceiling-<name>.json`.

- [ ] Step 1: Write failing tests: `HAND_ONLY.is_exact is False` and its play-outs on the restricted deal `WIDE` at an opening row have zero variance when the drawn hand is forced (`opponent_range=1` on a deal set with one opponent hole gives identical play-outs); `decompose` returns `removable == total − hand` and non-negative `total`; `summary` weights stages by `leak_by_stage` and reports `share_removable = Σ leak_s · removable_s/total_s / Σ leak_s`; `stage_of_rows` maps the first row of each point to its stage.
- [ ] Step 2: Run `uv run pytest tests/minidrawmaha/test_vr_ceiling.py -v`; expect ImportError / module not found.
- [ ] Step 3: Implement the script. `main` arguments: `--sigma lcfr:<checkpoint.npz>` or `--sigma mark:<run_dir>:<t>` (TableLearner over the two `.pt` models), `--per-stage 40`, `--playouts 16`, `--walks 2000` (plain walks to sample reached rows), `--leak <grade.json>` (reads `leak.by_stage` of the exact column at t = 200), `--out`.
- [ ] Step 4: Tests pass; run the script on the restricted deal via a `--holes` smoke? No: smoke by `--per-stage 2 --playouts 3` on the LCFR-2M checkpoint, check the JSON.
- [ ] Step 5: Commit `feat(rung3): the VR ceiling script measures how much of a walk sample's noise sits below the row`.
- [ ] Step 6: Launch niced, background: LCFR-2M (`iter-002000000.npz`) and early (`pcs/table-none-s0` mark 10); about 45 min each.

### Task 2: The baseline store

**Files:**
- Create: `src/drawmaha_solver/minidrawmaha/solver/baseline.py`
- Test: `tests/minidrawmaha/test_baseline.py`

**Interfaces:**
- Produces: `Scheme = Literal["row", "class", "both"]`; `class Baseline` with `scheme`, `alpha: float = 0.5`, `values: np.ndarray` (float64, flat), `locate(state) -> tuple[int, int] | None` (start, n; None where the scheme keeps no baseline at this node), `update(records: Sequence[tuple[int, int, float]]) -> None` (start, index, sampled value; decaying average in order), `save(path)`, `load(path)`, `new_baseline(scheme, table: PackedTable) -> Baseline`. `row` keys an opponent decision by the packed table's slot of `state.infoset()` (the regret layout, `table.cumulative_regret.size` entries); `class` keys any opponent decision or chance node by `(public signature, InnerCategory and OuterCategory of each seat's cards)` with a dense index of `n_public_nodes × 8 × 8 × 8 × 8 × 14`.
- [ ] Step 1: Failing tests: `locate` at a seat-0 decision under `row` is that key's slot and `None` at a chance node; under `class` a chance node locates with n = number of outcomes; `update` with two records on one slot folds in order: b = (1−α)·((1−α)·0 + α·v₁) + α·v₂; a record whose index ≥ n raises; `save`/`load` round-trip; `new_baseline` is all zeros.
- [ ] Step 2: Run, expect failure. Step 3: implement. Step 4: pass. Step 5: commit `feat(rung3): a baseline store keyed by the opponent's row or by public node and hand class`.

### Task 3: The corrected walk

**Files:**
- Modify: `src/drawmaha_solver/minidrawmaha/solver/mccfr.py` (`traverse`), `lockstep.py` (`Recorded.baseline`, `walk(..., baseline=)`, `apply` updates), `collect.py` (`Collected.baseline_records`, `Collector(..., baseline=)` sharing the array in a second block).
- Test: `tests/minidrawmaha/test_mccfr.py` (add), `tests/minidrawmaha/test_lockstep.py` (add), `tests/deepcfr/test_collect.py` (add).

- [ ] Step 1: Failing tests: (a) `traverse(..., baseline=None)` equals today's bytes (already held; add a zero-valued `class` baseline test: a baseline of all zeros returns the same values as None — Σ q·0 + (u − 0) = u); (b) on Leduc with a `class`-style baseline (Leduc states satisfy the protocol; use a hash-keyed small scheme), the mean of 20,000 walks' root values equals the plain mean within 3 standard errors while the variance is lower; (c) on Leduc, MCCFR with the baseline converges to the LP value as `test_mccfr` grades vanilla (same threshold); (d) in lockstep the baseline records are returned, not applied, and `apply` updates them in worker order; (e) the collector with W = 0 and W = 2 returns identical rows and identical baseline records.
- [ ] Steps 2–5 as above; commit `feat(rung3): the walk corrects its two sampled returns with a baseline fixed before the phase`.

### Task 4: Stage 0 part c, the bucket schemes measured

**Files:**
- Modify: `scripts/minidrawmaha/vr_ceiling.py` (add `--schemes row,class,both --warm-walks 20000 --deals 400 --rewalks 16`).
- Test: `tests/minidrawmaha/test_vr_ceiling.py` (add).

- [ ] Step 1: Failing test: `rewalk_variance(table, deal, baseline, seed, rewalks)` returns, per visited row, the variance over re-walks of the banked regret (same deal, streams `seed + m`), and with a zero baseline equals the plain walk's.
- [ ] Steps 2–5; commit `feat(rung3): the ceiling script measures each bucket scheme's residual by re-walking one deal`.
- [ ] Step 6: run for both σ; about 10 min.

### Task 5: The run state and the `vr_*` arms

**Files:**
- Modify: `src/drawmaha_solver/deepcfr/train.py` (`DeepConfig.baseline: str | None = None` in `ADDED_LATER`; `DeepRun.baseline`; `step` updates after each phase; `save_run`/`load_run` carry `baseline-t{t}.npz`), `scripts/deepcfr/targeting_experiment.py` (`ARMS` values become `Arm(target, baseline)`; arms `vr_row`, `vr_class`, `vr_both`; `RACE_GRID` unchanged, `--grid` can add 1, 2, 5).
- Test: `tests/deepcfr/test_train.py` (add resume test), `tests/deepcfr/test_targeting_experiment.py` (add arm test).

- [ ] Step 1: Failing tests: a run with `baseline="row"` saves and resumes the array and refuses a resume under another scheme by name; `run_config("table", "vr_row", 0, workers=1).baseline == "row"`; `_require_same_run` compares the baseline too.
- [ ] Steps 2–5; commit `feat(rung4): the race harness gains the vr arms and carries the baseline as resume state`.

### Task 6: Pre-registration, then Stage 1

- [ ] Write `docs/notes/vr-preregistration.md`: arms (`none` = the race's existing seeds 0–2 with marks 1, 2, 5 added by short plain re-runs; `vr_<best scheme from Stage 0>`), seeds 0–2, K = 10,000, target t = 100, grid 1, 2, 5, 10, 20, 50, 100, exact at every mark and current at 5, 20, 100; primary metric the exact average at t = 100; secondary equal clock, the whole curve; win rule = the race's; placebo the `none` seeds' spread; budget table. Commit.
- [ ] Run: `nice -n 10 caffeinate -i uv run python scripts/deepcfr/targeting_experiment.py --tier table --arms none --seeds 0,1,2 --target 10 --grid 1,2,5 --out /Users/alec/drawmaha-vr/runs --grades /Users/alec/drawmaha-vr/grades` (≈ 1 h with grades), then the vr arm to 100 for seeds 0, 1, 2 (≈ 5.5 h with grades).

### Task 7: Stage 2, the labels and the refit

**Files:**
- Create: `scripts/deepcfr/vr_labels.py`.
- Test: `tests/deepcfr/test_vr_labels.py`.

- [ ] Failing test: `label_error(memory, exact_targets, rows)` returns the mean squared error of a memory's resident targets at `rows` against exact targets, weighted as the refit weights them.
- [ ] Script: at mark t = 50 of each seed, both arms: (a) the memory's label error against `EXACT` at 150 rows a stage (≈ 2 min); (b) one refit of the net-tier config on each memory (mps, ≈ 1.5 min) and the current iterate's exact grade (4.5 min) — 6 refits + 6 grades ≈ 40 min; (c) the same at a quarter capacity by uniform subsampling of the memory, 6 more refits and grades ≈ 40 min. Commit `feat(rung4): the label study grades the refit on plain and VR memories at one mark`.

### Task 8: The report and the PR

- [ ] `scripts/minidrawmaha/vr_analysis.py`: figures (ceiling by stage, residual by scheme, curves exact and current against hands and against clock, early marks, label error, refit grades) into `figures/rung3/vr/`; the verdict by the pre-registered rule.
- [ ] Report, PDF + Markdown twin, in `/Users/alec/Desktop/Claude/poker/vr-mccfr-test/` via `/paper`-style house format of the race verdict: plain words first, per-figure takeaways, where VR helps (street, early vs late, table vs net) and at what cost.
- [ ] Open the PR with `/open-pr`, drive it merge-ready, do not merge. Update `docs/notes/rung4-run-log.md`, the wiki page if one claims otherwise, `README.md` rung-3/4 sections as needed.
