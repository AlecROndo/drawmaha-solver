# Targeted sampling, PR 5: the race — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task, test first. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** everything the race needs short of the runs themselves: the pre-registration note committed first, a launcher that trains the arm × seed matrix of one tier on this Mac and grades every kept mark into `figures/rung4/targeting/`, a per-row variance check that tells "the boost helps" from "the boost is merely unbiased", and the analysis that reads the committed grades back into curves, paired deltas and the pre-registered verdict. No graded run starts in this PR: Alec OKs the pre-registration first, and Modal is never launched by an agent.

**Done when:** `uv run pytest` passes without torch; the oracle pin passes unchanged; `tests/deepcfr/test_table_learner.py` pins that the new table learner writes what `OracleLearner` writes over six iterations to float precision and refuses a full memory; `tests/minidrawmaha/test_marks.py` pins the shared mark grader with a learner and a column set; `tests/deepcfr/test_targeting_experiment.py` pins the matrix, the names, the per-tier configs, the grade file's layout (with a stand-in grader), the resume and the dry run; `tests/deepcfr/test_targeting_analysis.py` pins the win rule on the plan's worked case, the equal-clock reading and the three figures; `tests/deepcfr/test_targeting_variance.py` pins the ratio on a restricted deal; the pre-registration is committed before any of it; a two-iteration whole-game smoke of the launcher at K = 10,000 has run (its `seconds.refresh` is the number the budget was missing); the PR is merge-ready and Alec has the pre-registration draft to OK.

**Architecture:** three new scripts under `scripts/deepcfr/` (the launcher `targeting_experiment.py`, the verdict `targeting_analysis.py`, the variance check `targeting_variance.py`), one new package module for Tier 1's learner (`deepcfr/table_learner.py`: LCFR's running bank over a memory that never evicts, so an iteration costs what it offers rather than everything offered so far), and the grading of a mark lifted out of the Modal launcher into `minidrawmaha/answer/marks.py` so the race, the local grade and the Modal fan-out share one grader that takes a learner and a column set. `train.run_deep` gains one keyword, `keep_nets`, so a table run does not write a 200 MB model every iteration. The grader stays out of `deepcfr/`: `marks.py` lives beside `analysis.py`, which already imports the meter.

**Tech stack:** Python 3.12+, NumPy, matplotlib (house style from `drawmaha_solver.plotting`). torch only through `NetLearner` and Π's fit, imported inside methods; the default suite runs the table tier only.

**Spec:** the targeted-sampling plan outside the repo (`~/Desktop/Claude/poker/targeted-sampling-plan/targeted-sampling-plan.md`: §3 Idea 3, §6, the file tree and "PR 5 — experiment, grading, verdict"), superseded where #94's body says so (sampled boosted rows, B = 500, `--boost` flags, the measured 35 s); the handoff breadcrumb of 2026-12-01 (its seeds 1–5 go to Alec in the pre-registration, not into code as decisions); PR 4's plan `docs/superpowers/plans/2026-11-09-targeted-sampling-pr4-boost-stage.md` for the conventions.

## Decisions taken in this plan (each stated in the pre-registration for Alec to overturn)

- **Tier 1's learner is a running LCFR bank, not `OracleLearner`.** Measured today: `OracleLearner.write` re-sums the whole memory each phase, 23 s at 34M rows (0.68 µs a row), so a run to t = 200 would spend about 2.3 h in writes alone and save a 1 GB model every iteration. `TableLearner` banks only the rows appended since its last fit, which with no eviction to t = 200 is the same cumulative regret in another summation order. Where the memory would evict (size reaches capacity) it refuses by name: the race's K and capacity never get there, and the refusal is the pin.
- **The launcher runs on this Mac only.** The Tier-2 venue is Alec's; the Modal path needs `GraderRefresher` inside the image (it lives in `scripts/`, which the image does not mount), so a Modal venue is a follow-up PR if chosen, said in the pre-registration. One launcher process runs its runs in sequence; three processes with disjoint `--seeds` run three at once.
- **The grade file carries what the analysis reads, so the analysis reads committed files only.** Beside each graded column: the arm, the seed, the tier, the cumulative boost counts and seconds through that mark (from `progress.jsonl`), and at the last mark the exact average's leak by stage and by line (`gains_by_row`, one call, about 190 s).
- **Equal wall clock is read by log-linear interpolation of the exact average between marks** on the training clock, at the baseline's t = 200 clock of the same seed; a secondary reading, reported beside the primary, never the verdict, unless Alec promotes it.
- **The variance check measures σ_w² with the oracle, not from the memory:** `Sampling(opponent_range=1)` is the walk's own sampling at a row, so M play-outs under it at the mark's σ give σ_w² free of the drift a memory's samples across iterations carry; `Sampling()` gives σ_b²; the arrival gives p. The ratio σ_b² / (σ_w² / (K · p)) < 1 is "quieter".

## Global constraints

- `src/drawmaha_solver/deepcfr/` never imports `minidrawmaha/exploitability.py` or `answer.analysis` (`tests/deepcfr/test_targeting.py` reads the import blocks); `answer/marks.py` may, as `answer/analysis.py` does.
- The oracle pin `test_the_oracle_loop_is_lcfr_bit_for_bit` passes unchanged; `step` is not edited.
- Every Modal launch is Alec's; nothing here spawns on the deployed app. `modal_rung4.py` keeps the names `grade_mark_dir`, `_wall_clock_s`, `_kept_marks`, `_config_to` as aliases so its tests pass unchanged.
- The committed grade files are regenerated, never hand-edited; nothing under `figures/rung4/targeting/` is committed in this PR (no graded run has started), so no `AGENTS.md` names that directory yet (`tests/test_agent_docs.py` requires named paths to exist); its layout is in the pre-registration.
- torch stays optional; every torch test opens with `pytest.importorskip("torch")`; whole-game runs sit behind `MINIDRAWMAHA_FULL_DEEP=1`.
- Never `git stash`, never rebase, the repo is public (nothing from the Desktop plan folder's private analysis is copied in; its numbers are re-derived from `figures/rung3/exploit_by_line.json` where quoted).
- Commit subjects read `feat(rung4): <the finding>`; docstrings state the contract and the why.

## Review focus

1. **A resumed table run.** The learner's running bank must continue from the saved model, not from zero: `TableLearner.fit` continues the model `write` last saw for that seat, and the loop writes before every fit, a resume included. Task 1 pins stop-and-restart equals straight.
2. **A memory that fills.** `TableLearner` refuses by name the first fit whose memory size reaches its capacity (Task 1); the launcher's dry run prints the projected offers against capacity so the refusal is never met in a 4-hour run (Task 3).
3. **A grade file half-written when a trainer is live.** `targeting_experiment.grade` writes the file atomically and skips marks already graded, so a re-run grades only what is new (Task 3).
4. **A run directory whose name does not match its config** (a hand-renamed directory). The launcher reads the arm and seed back from the mark's saved config and refuses a mismatch by name before grading (Task 3).
5. **A seed missing from one arm** in the analysis (a run not finished). The verdict for that pair is "incomplete", named, never computed from the seeds present as if they were three (Task 4).

---

## File structure

- Create `docs/notes/targeting-preregistration.md` — the question, arms, tiers, configs, grid, metrics, win rule, qualifier rule, equal-clock reading, diagnostics, budget, abort rules, open items for Alec, status line.
- Create `src/drawmaha_solver/deepcfr/table_learner.py` — `TableModel`, `TableLearner`.
- Modify `src/drawmaha_solver/deepcfr/train.py` — `run_deep(..., keep_nets: bool = True)`, `_Saves.keep_nets`.
- Create `src/drawmaha_solver/minidrawmaha/answer/marks.py` — `TABLE_COLUMNS`, `kept_marks`, `wall_clock_s`, `config_record`, `grade_mark`.
- Modify `scripts/deepcfr/modal_rung4.py` — import the four from `marks` under the old names; drop the local definitions.
- Create `scripts/deepcfr/targeting_experiment.py` — the matrix, the train, the grade, the dry run.
- Create `scripts/deepcfr/targeting_analysis.py` — the grades reader, the win rule, the equal-clock reading, the verdict file and three figures.
- Create `scripts/deepcfr/targeting_variance.py` — the per-row σ_b² against σ_w² / (K · p) at a mark.
- Tests: create `tests/deepcfr/test_table_learner.py`, `tests/minidrawmaha/test_marks.py`, `tests/deepcfr/test_targeting_experiment.py`, `tests/deepcfr/test_targeting_analysis.py`, `tests/deepcfr/test_targeting_variance.py`; modify `tests/deepcfr/test_train.py` (`keep_nets`).
- Docs: `src/drawmaha_solver/deepcfr/AGENTS.md` (the table learner, the race's launcher), `scripts/AGENTS.md` (three scripts; the tests-find-scripts rule gains the new test files), `src/drawmaha_solver/minidrawmaha/AGENTS.md` (`marks` under `answer/`), `docs/AGENTS.md` (`notes/targeting-preregistration.md`), `docs/notes/rung4-run-log.md` ("Not yet run" gains the race, pointing at the pre-registration), `src/drawmaha_solver/deepcfr/__init__.py` if it lists modules.

---

### Task 0: the pre-registration, committed before anything else

**Files:**
- Create: `docs/notes/targeting-preregistration.md`
- Modify: `docs/AGENTS.md` (the `notes/` list), `docs/notes/rung4-run-log.md` ("Not yet run")

**Interfaces:**
- Produces: the names every later task uses — tiers `table` and `net`; arms `none`, `random`, `infoset`, `line`, `line_class`, and the optional `line_r2` (`round_two_only=True`); run names `<tier>-<arm>-s<seed>`; the race grid `(10, 20, 50, 100, 200)`; graded columns `exact`, `current` at the table tier and `exact`, `pi`, `current` at the net tier; grade files `figures/rung4/targeting/<tier>-<arm>-s<seed>.json` keyed `deep/<t:05d>/<column>`; `verdict-<tier>.json`, `curves-<tier>.png`, `curves_clock-<tier>.png`, `by_line-<tier>.png`, `variance-<run>.json` and `variance.png` beside them.

- [ ] **Step 1: Write the note.** Sections, in order, each with the exact values:
  - *The question*, one paragraph: whether boosting leaky, noisy infosets with range-summed play-outs lowers Deep CFR's exact-average exploitability faster than plain sampling, and how finely the aim must be.
  - *Arms*: the five of the plan with their `TargetSpec` (α = 0, B = 500, R = 25, leak = average, draws ∝ arrival; `none` has no spec); `line_r2` listed as available and not in the default matrix, for Alec.
  - *Tiers*: table — `TableLearner`, K = 10,000, capacity 50M, W = 8 by default; net — 4 × 256, 16,000 steps, lr 5e-4, pot_power ½, device mps, W = 16, the `pot_0.5-256x4-s16000-lr5e-4` arm's config; grid (10, 20, 50, 100, 200); target t = 200.
  - *Seeds*: 0, 1, 2, paired (same walks across arms; the boost on its own streams).
  - *Primary metric*: exact-average exploitability at t = 200. *Secondary*: the same at the baseline's t = 200 training clock by log-linear interpolation between marks (the formula written out in unicode); the current iterate and, at the net tier, Π; the curve at every mark.
  - *Win rule*: arm A beats arm B when A's exact average at t = 200 is lower in all three seed pairs and the mean relative gain, mean over seeds of (B − A) / B, is at least 10%. The plan's worked case as the check: baseline 0.086, 0.091, 0.083 against 0.074, 0.080, 0.075 is a win (12.0% mean).
  - *Qualifier rule*: Tier 2 races `none`, `random`, and the boosted arms that beat `none` by the rule, ranked by mean gain, at most two; a boosted arm that beats `none` but not `random` is reported as "boosted rows help anywhere" and still qualifies if in the top two.
  - *Diagnostics, read before the verdict*: `rows.skipped` summed over the run ≤ 1% of 2 · B · t (else the arm's budget is not B and the run is flagged); `rows.turned_down` cumulative against capacity (eviction before t = 200 breaks the pairing and is named); the variance ratio at the t = 200 mark of each boosted table run, per stage, with the share of rows under 1.
  - *Budget*, from today's measurements, a table: Tier 1 plain ≈ 22 s an iteration (handoff, 2026-11-09 at K = 10,000) → 1.2 h to t = 200; boosted ≈ 71 s → 3.9 h plus refreshes — the breakdown measured today in isolation (frozen 0.3 s, `gains_by_row` 188 s on the uniform average, `BoostTargets.build` 9 s, a line pool's arrivals about 0.24 ms a row), the handoff's in-run 1,380 s first refresh unexplained and budgeted at 300 s a refresh with a 1,400 s allowance for the first, the random arm's whole-seat arrivals ≈ 17 min a refresh (PR 3) → 8 refreshes ≈ 2.3 h a run; the matrix total in hours sequential and with three processes; disk per run (marks at five t with three memories, the two table models) ≈ 9 GB, 15 runs ≈ 130 GB of the 486 GB free; Tier 2 on the Mac ≈ 11 h a plain run and ≈ 13.5 h boosted, 9 runs ≈ 4.6 days; the `OracleLearner` cost that motivated `TableLearner` (23 s a write at 34M rows).
  - *Abort rules*: a run whose `skipped` share passes 1%; a run that evicts; a Tier-1 arm whose exact average at t = 50 is above the baseline's by more than 50% in every seed is stopped at t = 100 and reported (the plan's early-warning habit; it still counts as a loss).
  - *Open for Alec* (not decided here): the Tier-2 venue; whether `line_r2` joins the matrix; whether equal wall clock is a co-primary at Tier 1; whether LCFR 20M finishes first; the order the matrix runs (seed-major is the default).
  - *Status*: "Draft, 2026-12-01. Awaiting Alec's OK on the arms, metrics and win rule. No graded run has started. Amendments go below this line, dated, never edited above it."
- [ ] **Step 2: Add the note to `docs/AGENTS.md`'s `notes/` list and a "the race" bullet to the run log's "Not yet run".**
- [ ] **Step 3: Run `uv run pytest tests/test_agent_docs.py -q`.** Expected: PASS.
- [ ] **Step 4: Commit.**

```bash
git add docs/notes/targeting-preregistration.md docs/AGENTS.md docs/notes/rung4-run-log.md docs/superpowers/plans/2026-12-01-targeted-sampling-pr5-race.md
git commit -m "docs(rung4): pre-register the targeted-sampling race — five arms × three seeds, exact average at t = 200, lower in every pair and 10% on average, before any run"
```

---

### Task 1: `TableLearner`, and `run_deep(keep_nets=)`

**Files:**
- Create: `src/drawmaha_solver/deepcfr/table_learner.py`
- Modify: `src/drawmaha_solver/deepcfr/train.py` (`run_deep` signature, `_Saves`), `src/drawmaha_solver/deepcfr/AGENTS.md`
- Test: `tests/deepcfr/test_table_learner.py`, `tests/deepcfr/test_train.py`

**Interfaces:**
- Produces: `@dataclass(frozen=True, slots=True) class TableModel: regret: np.ndarray  # float64 (table.cumulative_regret.size,); seen: int  # rows of the memory already banked`.
- Produces: `class TableLearner:` with `__init__(self, *, capacity: int)`, `fit(rows, t, targets, weight, *, seed) -> Fitted` (continues the model `write` last saw for seat `seed[2]`, banking `rows[model.seen:]` as R[cols] += t · weight · target in float64; refuses by name when `rows.size >= capacity`, and when `rows.size < model.seen`), `write(table, models)` (assigns the sum of the given models' `regret` into `table.cumulative_regret`, zeros for `None`, and remembers `models`), `save(model, path)` / `load(path) -> TableModel` (`np.savez` with keys `regret`, `seen`, through an open file).
- Produces: `run_deep(..., keep_nets: bool = True)`; with `False`, `nets/` is never written and the progress line's `wrote` lists no `nets/…` entry; marks and the resume still save the models.

- [ ] **Step 1: Write the failing tests** in `tests/deepcfr/test_table_learner.py`:

```python
def test_the_table_learner_writes_what_the_oracle_writes_to_float_precision():
    # SMALL (test_train's config) for six iterations, plain; the two written tables agree to rtol 1e-9.

def test_the_table_learner_banks_a_rows_weight():
    # one fit of three hand-made rows at t = 2 with weights 1, 0, 2.5 → R equals Σ t·w·target by hand.

def test_a_second_fit_banks_only_the_appended_rows():
    # fit twice on a growing memory; the second model's regret equals the first's plus the new rows' bank, and seen == rows.size.

def test_a_full_memory_is_refused_by_name():
    # capacity 10, a memory of 10 rows → ValueError matching "capacity|full".

def test_a_shrunk_memory_is_refused_by_name():
    # fit on 5 rows, then on 3 → ValueError matching "seen".

def test_write_sums_both_seats_and_plays_uniform_for_none():
    # write((model0, None)) puts model0.regret in the table; write((None, None)) zeros it.

def test_a_model_round_trips_through_its_file(tmp_path):

def test_a_boosted_table_run_stopped_and_restarted_equals_one_straight_run(tmp_path):
    # BOOSTED (test_train's) with TableLearner, keep_nets=False: resume at 3 of 6 equals straight to 6 (written tables equal).
```

and in `tests/deepcfr/test_train.py`:

```python
def test_keep_nets_false_writes_no_net_outside_marks_and_the_resume(tmp_path):
    # drive(..., keep_nets=False): no `nets/` directory; marks/t00004 holds the two nets; the progress lines' `wrote` has no "nets/" entry.
```

- [ ] **Step 2: Run them.** `uv run pytest tests/deepcfr/test_table_learner.py tests/deepcfr/test_train.py -q -k "table_learner or keep_nets"`. Expected: FAIL (module not found; unexpected keyword).
- [ ] **Step 3: Implement `table_learner.py`** (docstring: why a running bank, why it equals the oracle only without eviction, why `fit` reads the model from the last `write`, the `(seed, t, seat)` contract) **and the `keep_nets` keyword** (`_Saves.keep_nets: bool`; `after_iteration` skips the `nets/` block when False).
- [ ] **Step 4: Run the tests and the oracle pin.** `uv run pytest tests/deepcfr/test_table_learner.py tests/deepcfr/test_train.py -q`. Expected: PASS.
- [ ] **Step 5: Add the learner to `deepcfr/AGENTS.md`** (one rule: "the table learner is Tier 1's; it equals the oracle only while nothing is evicted, and refuses a full memory") **and commit.**

```bash
git commit -m "feat(rung4): a running LCFR bank for the race's table tier — banks only the rows appended since its last fit, equal to the oracle without eviction, 23 s a write cheaper at 34M rows; run_deep(keep_nets=) skips the per-iteration net"
```

---

### Task 2: the mark grader shared by the race, the local grade and the Modal fan-out

**Files:**
- Create: `src/drawmaha_solver/minidrawmaha/answer/marks.py`
- Modify: `scripts/deepcfr/modal_rung4.py` (imports; delete `_kept_marks`, `grade_mark_dir`, `_wall_clock_s`, `_config_to` bodies), `src/drawmaha_solver/minidrawmaha/AGENTS.md`
- Test: `tests/minidrawmaha/test_marks.py`; `tests/deepcfr/test_modal_rung4.py` unchanged and passing

**Interfaces:**
- Produces: `TABLE_COLUMNS = ("exact", "current")`; `kept_marks(run_dir: Path) -> list[int]`; `wall_clock_s(progress: Path, t: int) -> float`; `config_record(config: DeepConfig) -> dict`; `grade_mark(run_dir: Path, t: int, *, learner: Learner | None = None, columns: Sequence[str] = DEEP_COLUMNS, grade: Callable[[FrozenStrategy], Grade] = analysis.grade) -> dict[str, dict]` — `learner` None means `NetLearner(saved config)`; `"pi"` in `columns` needs the net learner's `fit_config` and is refused by name with a table learner; the result's keys are `columns` in order; everything else as `grade_mark_dir` did (frozen files under `frozen/`, `hands_per_seat`, `wall_clock_s`, `config`, `grade_s`, `pi_fit_s`).
- `modal_rung4.py`: `grade_mark_dir = marks.grade_mark`, `_wall_clock_s = marks.wall_clock_s`, `_kept_marks = marks.kept_marks`, `_config_to = marks.config_record`.

- [ ] **Step 1: Write the failing tests** in `tests/minidrawmaha/test_marks.py` (the oracle-tier cases; the net-tier case stays in `test_modal_rung4.py`):

```python
def test_grade_mark_with_a_table_learner_grades_the_exact_average_and_the_current_iterate(tmp_path):
    # a 2-iteration TableLearner run (SMALL-like config, grid=(2,)), grade=fake → keys ["exact", "current"], hands, wall clock, frozen files.

def test_pi_is_refused_by_name_with_a_learner_that_has_no_fit_config(tmp_path):

def test_kept_marks_lists_marks_that_reached_their_state_in_order(tmp_path):

def test_the_training_clock_is_the_sum_of_the_last_line_per_iteration(tmp_path):
```

- [ ] **Step 2: Run them.** Expected: FAIL (no module `marks`).
- [ ] **Step 3: Create `marks.py`** by moving the four functions out of `modal_rung4.py` with the two new keywords; **rewire `modal_rung4.py`** to import them under the old names.
- [ ] **Step 4: Run `uv run pytest tests/minidrawmaha/test_marks.py tests/deepcfr/test_modal_rung4.py -q`.** Expected: PASS, the Modal tests unchanged.
- [ ] **Step 5: Add `marks` to the `answer/` line of `minidrawmaha/AGENTS.md`; commit.**

```bash
git commit -m "feat(rung4): one grader of a mark for the race, the local grade and the Modal fan-out — answer/marks.py takes the learner and the columns, so a table run grades its exact average and current iterate without torch"
```

---

### Task 3: the launcher, `targeting_experiment.py`

**Files:**
- Create: `scripts/deepcfr/targeting_experiment.py`
- Modify: `scripts/AGENTS.md`
- Test: `tests/deepcfr/test_targeting_experiment.py` (loads the script by path, as `test_targeting_refresh.py` does)

**Interfaces:**
- Consumes: `TableLearner(capacity=)`, `run_deep(keep_nets=)`, `marks.grade_mark(learner=, columns=)`, `marks.kept_marks`, `GraderRefresher`, `Boost`, `ExactAverage`, `analysis.gains_by_row`, `targeting.groups`/`row_offsets`, `public_decision_points`.
- Produces (module level): `ARMS: dict[str, TargetSpec | None]` (`none` → None; `random`, `infoset`, `line`, `line_class` → `TargetSpec(granularity=arm, alpha=0.0)`; `line_r2` → `TargetSpec(granularity="line", alpha=0.0, round_two_only=True)`); `DEFAULT_ARMS = ("none", "random", "infoset", "line", "line_class")`; `TIERS = ("table", "net")`; `RACE_GRID = (10, 20, 50, 100, 200)`; `TARGET = 200`; `GRADES = Path("figures/rung4/targeting")`; `RUNS = Path("runs/targeting")`.
- Produces: `@dataclass(frozen=True) class Run: tier: str; arm: str; seed: int; config: DeepConfig` with `name` property `f"{tier}-{arm}-s{seed}"`; `run_config(tier, arm, seed, *, walks=10_000, workers, device="cpu", grid=RACE_GRID) -> DeepConfig` (table: defaults plus capacity 50M; net: width 256, depth 4, steps 16,000, lr 5e-4, pot_power 0.5, threads 8); `matrix(tier, arms, seeds, **kw) -> list[Run]` seed-major; `learner_for(run) -> Learner`; `columns_for(tier) -> tuple[str, ...]`; `train(run, out: Path, *, target: int, log) -> DeepRun` (builds the average, the boost when `config.target` is set, `keep_nets = tier == "net"`); `boost_summary(progress: Path, t: int) -> dict` (`rows`: cumulative `boosted`, `skipped`, `turned_down` per seat through t, last line per t; `seconds`: cumulative `boost` per seat and `refresh`, and `refreshes`, the count of lines with `refresh > 0`); `leak_summary(strategy, *, game=None) -> dict` (`by_stage`: {round 1, draw, round 2} sums of gain; `by_line`: list of {point, line, stage, gain, reached}); `grade(run, run_dir: Path, grades_path: Path, *, marks=None, grade=analysis.grade, leak_at=TARGET) -> dict` (grades the kept marks the file lacks, each column entry gaining `"run": {tier, arm, seed}` and `"boost": boost_summary(...)`, the exact column at `leak_at` gaining `"leak": leak_summary(...)`; refuses by name a mark whose saved config's `target` disagrees with `ARMS[run.arm]` or whose seed disagrees; writes the file atomically, sorted); `budget(runs, *, target) -> dict` (hours by tier from `SECONDS_PER_ITERATION = {"table": {"plain": 22.0, "boosted": 71.0}, "net": {"plain": 200.0, "boosted": 249.0}}`, `REFRESH_S = {"random": 1_020.0, "other": 300.0}`, `FIRST_REFRESH_S = 1_400.0`; offers per seat through `target` against capacity from `OFFERS_PER_ITERATION = 172_000`); `main(argv=None)` with flags `--tier {table,net}` (required), `--arms` (comma list, default `DEFAULT_ARMS`), `--seeds` (default `0,1,2`), `--target` (200), `--walks`, `--workers` (8), `--device`, `--grid` (comma list), `--out` (RUNS), `--grades` (GRADES), `--dry-run` (print the matrix, the budget and the offers-against-capacity line, exit), `--grade-only`.
- The docstring opens with the two commands (table tier; net tier with `--extra deep … --device mps --workers 16`) and says how to run three seeds at once.

- [ ] **Step 1: Write the failing tests:**

```python
def test_the_arms_are_the_plans_five_plus_the_round_two_line(experiment):
def test_run_names_and_the_seed_major_order(experiment):
    # matrix("table", ("none","line"), (0,1)) → names table-none-s0, table-line-s0, table-none-s1, table-line-s1
def test_the_table_tier_is_a_table_run_and_the_net_tier_is_the_pot_arms_config(experiment):
def test_an_unknown_arm_or_tier_is_refused_by_name(experiment):
def test_train_hands_the_loop_a_boost_only_for_an_aimed_arm(experiment, monkeypatch):
    # monkeypatch run_deep; none → boost None, keep_nets False at the table tier; line → a Boost around a GraderRefresher with the average
def test_grade_writes_one_file_per_run_keyed_like_grades_json_with_the_run_the_boost_and_the_leak(experiment, tmp_path):
    # a real 2-iteration table run of a tiny config, grid (1, 2), with FixedRefresher-style boost? — no: arm none (no boost), stand-in grade and stand-in leak; keys deep/00001/exact … deep/00002/current; entry["run"] == {...}; entry["boost"]["rows"] zeros; leak only at the last mark's exact entry
def test_grade_skips_marks_already_in_the_file_and_grades_the_new_one(experiment, tmp_path):
def test_grade_refuses_a_run_directory_whose_saved_aim_or_seed_disagrees(experiment, tmp_path):
def test_boost_summary_sums_the_last_line_per_iteration_through_t(experiment, tmp_path):
def test_the_budget_counts_refreshes_and_offers_against_capacity(experiment):
def test_dry_run_prints_the_matrix_and_starts_nothing(experiment, capsys, monkeypatch):
def test_cli_refuses_the_net_tier_without_torch_before_any_run(experiment, monkeypatch):  # importorskip-inverse: fake a missing torch
```

- [ ] **Step 2: Run them.** Expected: FAIL (no script).
- [ ] **Step 3: Write the script.** Module docstring top-down: what the race is, the two tiers, why seed-major, what each grade file holds and why the analysis reads only it, why the Mac only.
- [ ] **Step 4: Run `uv run pytest tests/deepcfr/test_targeting_experiment.py -q`.** Expected: PASS.
- [ ] **Step 5: Add the gated whole-game smoke** to the same test file: `MINIDRAWMAHA_FULL_DEEP=1` runs `main(["--tier","table","--arms","line","--seeds","0","--target","2","--grid","1,2","--walks","10000","--out",tmp,"--grades",tmp])` and asserts the grade file holds `deep/00002/exact` and `deep/00002/current`, `boost.rows.boosted` summing to about 2 · 2 · 500, prints `seconds.refresh`. Run it once by hand and record the refresh seconds in the pre-registration's budget table (amend below the status line).
- [ ] **Step 6: `scripts/AGENTS.md`**: the three scripts in the `deepcfr/` bullet, the new test files in the tests-find-scripts rule. **Commit.**

```bash
git commit -m "feat(rung4): the race's launcher — the arm × seed matrix of one tier on this Mac, seed-major, each run trained to t = 200 and its kept marks graded into figures/rung4/targeting/ with the boost's counts and the leak by line beside the grade"
```

---

### Task 4: the verdict, `targeting_analysis.py`

**Files:**
- Create: `scripts/deepcfr/targeting_analysis.py`
- Test: `tests/deepcfr/test_targeting_analysis.py`

**Interfaces:**
- Consumes: the grade files' layout from Task 3 (`deep/<t:05d>/<column>` entries with `exploitability`, `hands_per_seat`, `wall_clock_s`, `run`, `boost`, `leak`).
- Produces: `read_grades(directory: Path) -> dict[str, dict[str, dict[int, dict[int, dict[str, dict]]]]]` (tier → arm → seed → t → column → entry; a file whose `run` disagrees with its name is refused); `WIN_MARGIN = 0.10`; `pairwise(a: Mapping[int, float], b: Mapping[int, float]) -> dict` (`seeds`, `gains` per seed as (b − a)/b, `mean_gain`, `lower_in_every_pair`, `wins`, or `{"status": "incomplete", "missing": [...]}` when the seed sets differ or are fewer than three); `at_clock(curve: Mapping[int, tuple[float, float]], clock_s: float) -> float | None` (t → (wall_clock_s, exploitability); log-linear in exploitability against clock between the two bracketing marks; None before the first mark; the last mark's value past it, flagged); `verdict(grades, *, tier: str, target: int = 200) -> dict` (per boosted arm: `vs_none` and `vs_random` by `pairwise` at `target`, `equal_clock` the same with each seed's arm value read by `at_clock` at that seed's `none` clock at `target`, `cost` the mean boost share of the training clock and the mean `refreshes`, `skipped_share`, `turned_down` cumulative at `target`; `qualifiers`: `["none", "random", *top two boosted arms that win vs none by mean gain]`); `fig_curves(grades, tier, out: Path, *, x: "hands" | "clock")` (one panel per boosted arm, stacked, shared x; in each: `none` in `INK` thin per seed and bold mean, `random` in `MUTED`, the arm in `CATEGORICAL[0]`; log y; titles state the finding read from the verdict); `fig_by_line(grades, tier, out: Path)` (the 20 leakiest lines of `none` at t = 200, mean over seeds, as a horizontal bar per line with each boosted arm's mean beside it in the three categorical inks and a second panel for the remaining arms if more than three — or two panels of two arms each); `main(argv)` with `--grades GRADES --tier table|net --target 200` writing `verdict-<tier>.json`, `curves-<tier>.png`, `curves_clock-<tier>.png`, `by_line-<tier>.png` into the grades directory and printing the verdict table.

- [ ] **Step 1: Write the failing tests:**

```python
def test_the_plans_worked_case_is_a_win(analysis):
    # none {0: .086, 1: .091, 2: .083} vs arm {0: .074, 1: .080, 2: .075} → wins, mean_gain ≈ 0.120
def test_lower_in_two_pairs_of_three_is_not_a_win(analysis):
def test_a_mean_gain_under_ten_percent_is_not_a_win_even_when_lower_everywhere(analysis):
def test_a_missing_seed_reads_incomplete_and_never_as_a_win(analysis):
def test_the_equal_clock_reading_interpolates_log_linearly_between_marks(analysis):
    # curve {50: (1000, 0.4), 100: (2000, 0.1)} at 1500 s → √(0.4·0.1) = 0.2
def test_the_verdict_names_the_qualifiers_in_gain_order_at_most_two(analysis, tmp_path):
def test_read_grades_refuses_a_file_whose_run_disagrees_with_its_name(analysis, tmp_path):
def test_main_writes_the_verdict_and_the_three_figures(analysis, tmp_path):
```

- [ ] **Step 2: Run them.** Expected: FAIL.
- [ ] **Step 3: Write the script** (docstring: the rule in words and why "all pairs and 10%", the equal-clock reading and why it is secondary, the figures and the three-ink constraint).
- [ ] **Step 4: Run the tests.** Expected: PASS.
- [ ] **Step 5: Commit.**

```bash
git commit -m "feat(rung4): the race's verdict — paired per-seed deltas against the baseline and the random control, lower in every pair and 10% on average, an equal-clock reading beside it, curves by hands and by clock, the leak by line"
```

---

### Task 5: the variance check, `targeting_variance.py`

**Files:**
- Create: `scripts/deepcfr/targeting_variance.py`
- Test: `tests/deepcfr/test_targeting_variance.py`

**Interfaces:**
- Consumes: `TargetSet.load`, `TableLearner`/`NetLearner`, `load_run`, `BoostTargets.{build,sigma,targets}`, `Sampling`, `targeting_experiment.learner_for`-style tier inference from the run name.
- Produces: `ratios(exact, sigma, *, seat, rows, walks, playouts, seed, t) -> dict[str, np.ndarray]` with keys `arrival`, `sigma_b2`, `sigma_w2`, `ratio` — per row: M = `playouts` targets under `Sampling()` and M under `Sampling(opponent_range=1)`, each with `seed + m`, the variance at the column of largest |mean of the range play-outs|, `ratio = sigma_b2 / (sigma_w2 / (walks · arrival))`; `sample_rows(targets: TargetSet, *, t, seat, seed, per_stage: int) -> np.ndarray` (from `rows_for(t, seat, seed)`, up to `per_stage` of each stage); `summary(rows, stage, out: dict) -> dict` (per stage: n, median ratio, share under 1, geometric-mean σ_b²/σ_w²); `main(argv)` with `RUN_DIR --mark 200 --per-stage 60 --playouts 16 --out figures/rung4/targeting/variance-<run>.json --figure figures/rung4/targeting/variance.png` (scatter, log-log, σ_b² against σ_w² / (K · p), one ink per stage, the diagonal).
- The docstring: what σ_b² and σ_w² are in the problem's terms, why `Sampling(opponent_range=1)` is the walk's own sample, why the ratio and not the difference, why the row's arrival and not the memory's count.

- [ ] **Step 1: Write the failing tests** on the restricted deal of `tests/deepcfr/test_boost.py` (restated, as test modules never import one another): `test_the_ratio_is_under_one_where_the_range_sum_removes_the_hands_noise` (an opening row at K = 40: σ_w² large, σ_b² small, ratio < 1), `test_a_row_the_walk_cannot_reach_is_left_out`, `test_the_summary_counts_rows_under_one_per_stage`, `test_main_writes_the_file_and_the_figure(tmp_path)` with a two-iteration table run and a fixed set.
- [ ] **Step 2: Run them.** Expected: FAIL.
- [ ] **Step 3: Write the script. Step 4: tests PASS. Step 5: commit.**

```bash
git commit -m "feat(rung4): the per-row variance check the race reads before its verdict — one range-summed play-out's σ_b² against the walk's σ_w² over K · p at a mark's targeted rows"
```

---

### Task 6: the smoke, the docs, the PR

- [ ] **Step 1: `MINIDRAWMAHA_FULL_DEEP=1 uv run pytest tests/deepcfr/test_targeting_experiment.py -q -k whole_game -s`** (two iterations at K = 10,000, the line arm; several minutes). Record `seconds.refresh`, `seconds.boost`, `rows.turned_down` under the pre-registration's status line, dated.
- [ ] **Step 2: `uv run pytest`** (whole suite, about 15 min). Expected: PASS, no torch needed.
- [ ] **Step 3: Docs pass:** `deepcfr/AGENTS.md` (the race's three scripts, the table learner), `scripts/AGENTS.md`, `minidrawmaha/AGENTS.md`, `docs/AGENTS.md`; `uv run pytest tests/test_agent_docs.py -q`.
- [ ] **Step 4: Open the PR** with `/open-pr` from this branch against `main`: title `feat(rung4): the race, pre-registered — launcher, grading, verdict and the variance check for five arms × three seeds, no run started`; body with the decisions above, the measurements, the tests, "Not in this PR" (the runs, the Modal venue, the grades directory), and the open items for Alec.

---

## Self-review

- *Spec coverage:* pre-registration (Task 0), launcher (3), grading per mark keyed as today (2, 3), verdict with curves, paired deltas, equal clock, leak by line, cost share (4), the variance check #94 asked for (5), skipped and turned_down read (3's summary, 4's verdict), the budget hours (0, 3), the eviction question (0's budget line and 1's refusal). Not covered on purpose: the Modal venue (stated), the runs (Alec's OK).
- *Type consistency:* `Run.name`, `grade(run, run_dir, grades_path)`, `boost_summary(progress, t)` and `marks.grade_mark(..., learner=, columns=)` are the names Tasks 3–5 share; `TABLE_COLUMNS` lives in `marks.py` and `columns_for` in the launcher returns it.
- *Proportion:* no bodies but the hand-worked test values.
