# `scripts/` — hand-run entry points

Grouped by what they serve. Every script is run from the repo root, and its
docstring opens with the exact command to run it.

- `site/` — `vercel_build.sh`, the build command `vercel.json` names;
  `serve_site.py`, which serves `public/` with the same rewrites, stdlib only;
  `make_static_pages.py`, which writes the static pages; `wiki.py`, which
  it imports to render `docs/wiki/` into `/wiki`; and `make_research_map.py`,
  which writes the research map's data, `web/research-studies/content-map.js`,
  from one module per research area under `site/research_map/` (each reads
  its grade files under `figures/` and returns its experiments with their
  sentences, stat tiles and chart points computed; `research_map/schema.py`
  holds the records and refuses an unsourced figure, `research_map/papers.py`
  the references); and four browser checks in Node over a headless Chrome
  (`chrome.mjs`, which they share; Node 22 or later and a Chrome, no
  package): `solver_fit_check.mjs`, which fails if the range explorer at
  `/explorer` does not fit the window; `main_pages_check.mjs`, which opens the
  homepage, the solver and the research page and their old and new links;
  `home_landing_check.mjs`, which counts what lands in the homepage's figure
  against the number it prints; and `home_story_check.mjs`, which scrolls the
  homepage's five steps, tabs through it, switches reduced motion and loads
  it with its figure unable to run.
- `leduc/` — `generate_referee.py` regenerates `tests/leduc/referee.json`
  from OpenSpiel.
- `minidrawmaha/` — rung 3's race and its outputs: `generate_census.py`
  (regenerates `tests/minidrawmaha/census.json`), `run_lockstep.py` (one
  rule on this machine), `modal_rung3.py` (the four-rule race on Modal),
  `grade_checkpoint.py` (the exact meter on a checkpoint),
  `freeze_strategy.py` (one averaging column into the release file),
  `friction_experiment.py` (one friction arm, resumable from a saved table),
  `friction_sweep.py` (its sixteen arms on this machine),
  `modal_friction.py` (the same arms on Modal, in 1M-hand segments),
  `vr_ceiling.py` (how much of a walk sample's noise sits below the row,
  where a VR baseline can reach it, by stage under a frozen σ, and each
  bucket scheme's residual by re-walking one deal; writes `figures/rung3/vr/`)
  and the three that price a bet-size menu at 10 antes
  (`docs/notes/bet-sizes-preregistration.md`): `bet_sizes_run.py` (one of
  `baseline`, `menu-first`, `menu-second` on this machine, resumable),
  `bet_sizes_read.py` (one checkpoint graded exactly: each seat's guaranteed
  amount and ceiling, and the sizes bet) and `bet_sizes_compare.py` (the
  three readings into the worth of the menu and the pre-registered verdict).
- `deepcfr/` — `run_deep_cfr.py`, Deep CFR on this machine, resumable,
  `--boost <arm>` for the targeted-sampling boost;
  `modal_rung4.py`, the same run on Modal (`train`), one grader per grid
  mark (`grade`, writes `figures/rung4/grades.json`), the `smoke`, the
  net-size `sweep` and `status`; `rule_sign_flips.py`, how much a
  per-sample regret rule bends a run's advantage memory (writes
  `figures/rung4/rule_sign_flips.json`); `distill_teacher.py`, the LCFR
  table's average distilled into the rung-4 net at several sizes, each
  copy graded exactly (writes `figures/rung4/distill/results.json`), and
  `distill_figures.py`, the figures drawn from that file;
  `targeting_refresh.py`, the grader-backed refresher of the targeted-sampling
  boost (`GraderRefresher`, built around the run's exact average) — the one
  file on the trainer's side that runs the exact meter — and, run directly,
  one refresh from a release, printed; and the race's three
  (`docs/notes/targeting-preregistration.md`): `targeting_experiment.py`,
  the arm × seed matrix of one tier trained on this Mac and graded into
  one file a run under figures/rung4/targeting/, a directory the first
  graded run creates (the table tier through `deepcfr.table_learner`, the
  net tier the ÷ √pot config), `targeting_variance.py`,
  the per-row σ_b² against σ_w² / (K · p) at a mark's targeted rows, and
  `targeting_analysis.py`, the pre-registered verdict and figures read from
  those files alone; `modal_race.py`, the same cells on Modal, one
  container per run on the Volume `drawmaha-race`, each calling
  `targeting_experiment.py`'s own `train` and `grade`, with `status` and
  `pull` (the grade files into figures/rung4/targeting/). Both Modal
  launchers grade a mark through
  `src/drawmaha_solver/minidrawmaha/answer/marks.py`, which the race shares.

## Rules

- **Tests find scripts by path.** `tests/minidrawmaha/test_modal_rung3.py`,
  `tests/deepcfr/test_modal_rung4.py`, `tests/deepcfr/test_train.py`,
  `tests/deepcfr/test_targeting_refresh.py`, `tests/deepcfr/test_targeting_experiment.py`,
  `tests/deepcfr/test_targeting_variance.py`,
  `tests/deepcfr/test_targeting_analysis.py` and
  `tests/deepcfr/test_modal_race.py` load
  a script with `importlib` (registered in `sys.modules` first when the
  script defines a dataclass, whose string annotations resolve through it), and
  `tests/test_vercel_config.py` reads the `rungs=(…)` list out of
  `site/vercel_build.sh`. Moving or renaming a script means updating them,
  `vercel.json`, `README.md`, and the `_source` string the two generators
  write into their fixtures, in the same change.
- **`open_spiel` is never a dependency.** `leduc/generate_referee.py` is the
  only file that imports it, nothing imports that script, and it runs under
  `uv run --with open_spiel --with cvxpy --with ecos --no-project`. The Vercel
  build must never pull its wheels.
- **Modal is deployed before it is run.** `modal deploy` first, then
  `modal run …::main`: `main` spawns on the deployed app, so a run outlives
  the terminal and can spawn its own continuation across Modal's 24-hour cap.
  One container trains one rule, writing to the volume `drawmaha-rung3`
  under `<rule>/`, and a heartbeat in `<rule>/owner.json` keeps a second
  trainer off a rule that is live. Rung 4 is the same shape on the volume
  `drawmaha-rung4`: one trainer per run (the main run under deep/, the sweep
  under sweep/<size>/) with the claim helpers lifted rather than imported,
  and graders fanned out one per mark. It costs money; only a person
  launches it.
- **The `rungs=(…)` list in `site/vercel_build.sh` and the rewrites in
  `vercel.json` move together**; a surface added to one without the other is
  the silent break `tests/test_vercel_config.py` exists to catch.
- Trainers take `--out` for the run directory and resume when re-run with the
  same one; Ctrl-C or SIGTERM finishes the iteration and saves.
