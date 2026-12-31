# Rung 4 run log: every Deep CFR arm trained so far, and what each one showed

A lab notebook, not a design. The spec (`docs/superpowers/specs/2026-10-07-deep-cfr-m1-design.md`)
says what rung 4 is meant to measure. This file records what has actually been run, with
which settings, and what the exact grader said. Every number below is read from a committed
file under `figures/rung4/` (or `figures/rung3/grades.json` for LCFR). They are copied by hand,
and `tests/deepcfr/test_rung4_quotes.py` checks the scoreboard and the README's rung-4 table
against those files: if a number here disagrees with its file, the file wins and this note is the bug.

Exploitability is in chips per hand, ante 1, from the exact best-response walk. Uniform random
play is 4.842. All runs in the scoreboard are seed 0, K = 10,000 walks per seat per iteration, 50M-row
reservoirs and 10,000-row minibatches, so iteration t has seen 10,000·t hands per seat, the
same hands LCFR had seen at lockstep iteration 1,000·t. Rows do not depend on the worker count
W (`collect.py` draws every walk from (seed, t, seat, walk)), so a Mac run and a Modal run of
the same config see identical data. Only the refit's arithmetic order can differ.

## The scoreboard: the exact average at each mark

Marks t = 1,000 and 2,000 (10M and 20M hands per seat) exist for one arm, the ÷ pot arm run to the race's own
endpoint; LCFR's grades at those hands are the race's last two checkpoints.

| arm | where | net | refit steps | Adam lr | ÷ pot^k | t=10 | t=20 | t=50 | t=100 | t=200 | t=500 | t=1000 | t=2000 | file |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **LCFR (rung 3, tabular)** | Modal | table | — | — | — | 3.048 | 2.697 | 1.876 | 1.131 | 0.630 | 0.264 | 0.126 | 0.061 | `figures/rung3/grades.json` |
| 3 × 64 | Mac, W = 8 | 3 × 64 | 4,000 | 1e-3 | 0 | 0.581 | 0.444 | 0.396 | | | | | | `figures/rung4/grades.json` |
| sweep 3 × 64 | Modal | 3 × 64 | 4,000 | 1e-3 | 0 | | | | 0.382 | | | | | `figures/rung4/sweep.json` |
| sweep 4 × 64 | Modal | 4 × 64 | 4,000 | 1e-3 | 0 | | | | 0.375 | | | | | `figures/rung4/sweep.json` |
| sweep 3 × 128 | Modal | 3 × 128 | 4,000 | 1e-3 | 0 | | | | 0.243 | | | | | `figures/rung4/sweep.json` |
| 3 × 128 to t = 200 | Mac | 3 × 128 | 4,000 | 1e-3 | 0 | | | | | 0.234 | | | | `figures/rung4/sweep_128x3_t200.json` |
| 3 × 128, double fit | Mac | 3 × 128 | 8,000 | 1e-3 | 0 | | | 0.213 | 0.184 | | | | | `figures/rung4/sweep_128x3-s8000.json` |
| 4 × 128 | Mac | 4 × 128 | 4,000 | 1e-3 | 0 | | | 0.220 | 0.221 | | | | | `figures/rung4/sweep_128x4.json` |
| 4 × 256 | Mac | 4 × 256 | 4,000 | 1e-3 | 0 | | 0.294 | 0.173 | 0.152 | | | | | `figures/rung4/sweep_256x4.json` |
| 4 × 256, double fit | Mac (cpu, then mps from t = 37) | 4 × 256 | 8,000 | 1e-3 | 0 | | 0.330 | 0.167 | 0.134 | | | | | `figures/rung4/sweep_256x4-s8000.json` |
| 4 × 256, 4× fit, half rate | Mac, mps | 4 × 256 | 16,000 | 5e-4 | 0 | 0.643 | 0.330 | 0.169 | 0.133 | 0.115 | 0.108 | | | `figures/rung4/sweep_256x4-s16000-lr5e-4.json` |
| 4 × 256, 4× fit, full rate | Mac, mps | 4 × 256 | 16,000 | 1e-3 | 0 | 0.850 | | | 0.127 | 0.104 | | | | `figures/rung4/sweep_256x4-s16000.json` |
| 4 × 256, 4× fit, half rate, ÷ √pot | Mac, mps | 4 × 256 | 16,000 | 5e-4 | 0.5 | 0.879 | | | **0.108** | 0.086 | | | | `figures/rung4/pot_0.5-256x4-s16000-lr5e-4.json` |
| **4 × 256, 4× fit, half rate, ÷ pot, to t = 2,000** | Mac, mps | 4 × 256 | 16,000 | 5e-4 | 1 | | | | 0.114 | **0.084** | **0.071** | **0.068** | 0.068 | `figures/rung4/pot_1-256x4-s16000-lr5e-4.json` |
| DCFR screen | Mac, mps | 4 × 256 | 4,000 | 1e-3 | 0 | 1.515 | 2.227 | 2.870 | | | | | | `figures/rung4/rule_dcfr-256x4.json` |
| CFR+ screen | Mac, mps | 4 × 256 | 4,000 | 1e-3 | 0 | 2.539 | 2.858 | 3.092 | | | | | | `figures/rung4/rule_cfrplus-256x4.json` |

"Net" is depth × width (the JSON files spell it width x depth: `sweep_256x4` is four hidden
layers of 256). Every file also holds Π (the policy net) and the current iterate at each mark,
plus each seat's best response, the training clock and the full config. "÷ pot^k" is the
`pot_power` the refit's targets were divided by at each spot (finding 7); 0 is raw chips, the
spec's, and the default for new runs is ½ since 2026-10-27.

## What the arms say

**1. Width is the lever that mattered.** At 1M hands per seat (t = 100), 3 × 64 → 3 × 128 cut
the exact average from 0.382 to 0.243 (−36%). Depth did less at either width: 4 × 64 is 0.375
against 3 × 64's 0.382 (−2%), and 4 × 128 is 0.221 against 3 × 128's 0.243 (−9%, just under the
sweep's 10% bar). The widest net, 4 × 256,
reached 0.152. The sweep's pre-registered rule (stay at 3 × 64 unless another size is lower by
more than 10%) picked 3 × 128, and the later Mac arms went wider still.

**2. A longer refit helps, by less than a wider net.** Doubling the refit from 4,000 to 8,000
Adam steps took 3 × 128 from 0.243 to 0.184 at t = 100 (−24%) and 4 × 256 from 0.152 to 0.134
(−12%). The 3 × 128 baseline is the Modal sweep and the 4 × 256 one a Mac run; the rows do
not depend on W, so each pair saw the same hands. The gain shrinks as the net grows, which is what you would expect if the small net was
under-fit and the large one is closer to its fit's floor. Early on the longer fit can be worse
(4 × 256 at t = 20: 0.330 against 0.294), so compare arms at t ≥ 50.

**3. Deep CFR is far ahead of the table early, and the one arm graded past t = 100 may
be flattening.** At equal hands the best arm is 0.134 against LCFR's 1.131 at t = 100, an eighth of
the table's exploitability. The one arm graded at t = 200, 3 × 128, moved from 0.243 (the Modal
sweep) to 0.234 (a Mac run of the same config, whose own t = 100 mark
is not graded) between t = 100 and t = 200, a 4% change on one
seed, while LCFR fell 44% (1.131 → 0.630). The 16,000-step 4 × 256 arm — a different net and
a different fit, so a second reading rather than a confirmation — is the one net graded to 5M
hands, and its curve has the same shape: its exact average went 0.133 → 0.115 → 0.108
from t = 100 to t = 200 to t = 500 (−19% over five times the hands) while LCFR went
1.131 → 0.630 → 0.264 (−77%). At t = 500 Deep CFR is still 2.4× better at equal hands, but LCFR
reaches 0.061 at t = 2,000, so if the net stays near 0.108 the table passes it somewhere between
t = 500 and t = 2,000. That was one seed and an extrapolation; the arm was stopped at t = 506 and
its two averages at t = 500 are what `/solver` shows beside the table (below). The measurement
came from the ÷ pot arm (finding 8): run to t = 2,000, it is below the table at every mark to
t = 1,000 (0.068 against 0.126) and above it at t = 2,000 (0.068 against 0.061), so the table
passes the net between 10M and 20M hands, and the net's floor is lower than the raw arm's
(0.068 against 0.108) but a floor all the same.

**4. The three graded objects usually order exact < Π < current, not always.** The exact
average beats Π at every graded mark of every linear arm. The current iterate is usually worst
but not always: in the Modal sweep, 4 × 64's current iterate (0.418) beats its Π (0.444), and in
4 × 256 at t = 20 with the double fit the current iterate and the exact average tie (0.3299 and
0.3300). The 16,000-step arm's current iterate beats both averages at t = 10 (0.528 against
exact 0.643 and Π 0.663). CFR promises nothing about the current iterate, so none of these is a bug.

**5. Per-sample DCFR and CFR+ lose to linear by 17× and get worse with training.** See
`docs/notes/regret-rules-dcfr-cfrplus.md` for the mechanism. The linear rule is the only one
worth running further.

**6. The refit is the iteration.** Per iteration, the two refits are about 95% of the time
(`progress.jsonl` → `seconds.fit`). The move to Apple's GPU (#61, `--device mps`) cut a
4 × 256, 8,000-step refit from 127 s to 34 s per seat. The 16,000-step arm costs about 70 s per
seat per refit on mps, about 152 s an iteration.

**7. Dividing each regret target by its spot's pot moves the plateau: −25% at 2M hands, on
one seed.** The three 16,000-step, 5e-4 arms differ only in `pot_power`, the k in the
scoreboard's "÷ pot^k" column, and saw the same hands (rows do not depend on W or on the
targets). Their exact averages at t = 100 and t = 200:

- raw chips (k = 0): 0.133 → 0.115
- ÷ √pot (k = ½): 0.108 → 0.086
- ÷ pot (k = 1): 0.114 → 0.084

Why it should work, top-down. *The problem:* one net fits every spot's mean regret with one
accuracy budget, and the loss decides where that budget goes. *The mechanism:* a regret is
in chips, so a spot's regrets are about as large as its pot, and a relative error ε in the
net's output there costs (ε · pot)² per sample. Squared error in raw chips therefore weighs a
spot by how often it is reached × pot², which makes the 52-chip spots count 676 times the
2-chip spots they are reached as often as, and fits the ante spots, where every hand begins,
last. *Why dividing is free:* the divisor is the pot at the decision, which every sample at
that spot shares, so the spot's mean regret is scaled by one constant across its actions and
regret matching, which reads only a row's sign pattern and ratios, plays the same σ from the
scaled regrets as from the raw ones. That is exact for the regrets themselves, a spot's true
mean or any sample of it; what the fitted net gets wrong, and so the σ it actually plays, is
what the weighting moves, and is the point. A divisor that depended on the sampled hand's
outcome would reweight samples within a spot and move its mean; this one cannot (`pot_scaled`
in `train.py`; `tests/deepcfr/test_train.py` pins the σ invariance). *What k does:* dividing by
pot^k leaves a weight of how often × pot^(2 − 2k). k = ½ leaves how often × pot, the chips a
σ mistake at that spot costs the player; k = 1 weighs every spot alike, however small its
pot. The accuracy the net gives up at the biggest pots it spends at the many small ones,
which is where the exact grader finds the exploitable play.

What was measured, and the caveats. Every arm is a single seed, and the only noise estimate
available is the two raw 16,000-step runs (5e-4 and 1e-3, which differ in more than their
seed): 0.005 apart at 1M hands. Against that, the pot arms' gain over raw at 2M hands (0.029
and 0.031) is five to six times the gap. The two pot weightings are tied at 2M hands: 0.086
against 0.084 is inside that noise. √pot leads at 1M hands (0.108 against 0.114) and its
current iterate is much better at 2M (0.158 against 0.214), and it is the weighting the
chip-cost argument picks, so k = ½ is the default for new runs. The t = 10 grades point the
other way, both pot arms worse than raw early (0.879 and raw 0.643), as a longer fit was
worse early in finding 2; compare arms at t ≥ 100. The full-rate arm (lr 1e-3, raw targets)
is a separate, single-seed gain over 5e-4 (0.104 against 0.115 at 2M hands): √pot with
lr 1e-3 together has not been run, and the lr default is unchanged, so the default config
(√pot at lr 1e-3) is a pairing no arm has graded. One more confound: `fit.py` does not
normalise its targets (each row is weighted by t over the batch's mean t, nothing else), so
dividing them by up to √52 ≈ 7.2 also shrinks the residuals, and with them the gradient norms
the clip of 1.0 sees. Adam's step is scale-free, the clip is not: it bites less often in the
pot arms than in the raw arm, so part of the gain may be a changed clipping regime rather than
the reweighting. A raw arm with a looser clip would separate the two; it has not been run.
Whether the pot arms flatten where the raw arm did (0.108 at t = 500) was the next thing to
grade: the ÷ pot arm was run on to t = 2,000 (finding 8) and flattens lower, at 0.068; the √pot
arm was stopped at t = 200, so whether it lands on the same floor is ungraded.

**8. Run to the race's own endpoint, the ÷ pot net flattens at 0.068 from 10M hands, and the
table passes it between 10M and 20M.** The ÷ pot arm's exact average, from `pot_1-256x4-s16000-lr5e-4.json`:

| hands per seat | 1M | 2M | 5M | 10M | 20M |
|---|---|---|---|---|---|
| exact average | 0.114 | 0.084 | 0.071 | 0.068 | 0.068 |
| Π | 0.152 | 0.115 | 0.098 | 0.114 | 0.103 |
| current iterate | 0.197 | 0.214 | 0.175 | 0.163 | 0.191 |
| LCFR at the same hands | 1.131 | 0.630 | 0.264 | 0.126 | 0.061 |
| training clock, hours | 6.2 | 10.6 | 22.5 | 51.7 | 100.7 |

To four figures the last two exact grades are 0.0679 and 0.0685: the second 10M hands, 49 hours
of training, bought nothing. The net is a tenth as exploitable as the table at 1M hands and
half at 10M; at 20M the table, still on its ~1/√N line, is under it by 0.007. So the plateau in
finding 3 is real at this net size for the ÷ pot weighting too, lower than the raw arm's by
37% (0.068 against 0.108) and not removed. Π at these marks does not track the exact average
(0.098 at 5M, then 0.114 and 0.103): the squared-error Π fit of finding 4 and the Π sweep in
`/mini-drawmaha` chapter 07, which this run did not change. One seed, one net; the open questions
are in "Not yet run".

**9. Distilling the table into the net splits the 0.068 plateau: at 4 × 256 at most about a
third is what the net cannot hold (33% after a 400,000-step fit, 44% after 100,000) and the rest
is what Deep CFR's training did not find; one doubling of the width removes almost all of the
first part.** The experiment (`docs/superpowers/specs/2026-11-05-rung4-distillation-design.md`,
`deepcfr/distill.py`, `scripts/deepcfr/distill_teacher.py`) takes Deep CFR out of the picture: the
LCFR table's linear average at iteration 10,000,000 (100M hands per seat, graded 0.0157) is the
teacher, and the rung-4 net is fitted straight to it by cross-entropy over every one of the 6.2M
infosets, each row drawn in proportion to its own reach × deal multiplicity under the teacher,
100,000 Adam steps of 16,384 rows under a cosine schedule from 1e-3, then frozen as the softmax at
every key, reloaded and graded exactly. Every number below is `figures/rung4/distill/results.json`;
`err` is the reach-weighted mean absolute error per column against the teacher.

| arm | net | differs by | steps | err | exploitability | × teacher |
|---|---|---|---|---|---|---|
| `3x64` | 3 × 64 | size | 100,000 | 0.1147 | 0.1842 | 11.7× |
| `3x128` | 3 × 128 | size | 100,000 | 0.0904 | 0.1015 | 6.5× |
| `4x256` | 4 × 256 | **the Deep CFR net** | 100,000 | 0.0450 | 0.0389 | 2.5× |
| `4x512` | 4 × 512 | size | 100,000 | 0.0061 | 0.0175 | 1.1× |
| `4x1024` | 4 × 1024 | size | 100,000 | 0.0010 | 0.0158 | 1.0× |
| `4x256-25k` | 4 × 256 | fewer steps | 25,000 | 0.0615 | 0.0560 | 3.6× |
| `4x256-400k` | 4 × 256 | more steps | 400,000 | 0.0369 | 0.0331 | 2.1× |
| `4x256-unweighted` | 4 × 256 | rows drawn uniformly | 100,000 | 0.0826 | 0.0995 | 6.3× |
| `4x256-f0.5` | 4 × 256 | trained on 50% of rows | 100,000 | 0.0707 | 0.1046 | 6.7× |
| `4x256-f0.1` | 4 × 256 | trained on 10% of rows | 100,000 | 0.1356 | 0.3457 | 22.0× |

The three gaps at the Deep CFR net's own size: teacher 0.0157 → copy 0.0389 is representation
(+0.0233), copy → Deep CFR's exact average 0.0685 is training (+0.0295). Neither
half is the whole story, and the representation half is a property of that size: the 4 × 512 copy
grades 0.0175, within 0.0019 of the teacher, with its error against the teacher down
from 0.0450 to 0.0061, and the 4 × 1024 copy grades 0.0158, the teacher to four places
(error 0.0010). The copy's grade is an upper bound on the net's floor (cross-entropy copies
probabilities, it does not minimise exploitability), and part of the 4 × 256 bound is the fit's:
25,000 steps grade 0.0560 against 100,000's 0.0389, the headline's curve was still easing down
when its schedule ran out, and 400,000 steps grade 0.0331 (error 0.0369), which moves the
representation share of the plateau from 44% to 33% — so at this size capacity is at most about
a third, possibly less, and the 4 × 512 copy reached 0.0061 in a quarter of those steps. The
shares are a reading of grades along one axis, not a decomposition of causes: exploitability is
not additive in a strategy's errors. Two more readings: drawing rows uniformly instead of by reach
takes the same net from 0.0389 to 0.0995, so the weight is worth 2.6× in the grade (which rows
absorbed the uniform draw's steps was not measured); and a copy trained on half the rows grades
0.1046 (error 0.0228 on the rows it saw, 0.1185 on the rows it never saw), a tenth 0.3457: this
net on these 136 features does not transfer to a random half of the infosets, which is the number
that matters for a game that cannot be enumerated. Whether the features, the architecture or the
teacher's own irregularity at rarely visited rows is the limit, one split does not separate. One seed of
everything. The write-up is the preprint in `~/Desktop/Claude/poker/rung4-distill/` and the
wiki page `docs/wiki/research/distillation.md`.

**10. A VR-MCCFR baseline on the walks does not help Deep CFR.** The class-keyed baseline that made the
table 13% less exploitable at 1M hands was trained into the ÷ √pot arm's config from the first
iteration, three paired seeds. The exact average at t = 100 is 0.1068 / 0.1065 / 0.1068 with it against
0.1077 / 0.1072 / 0.1066 without: 0.4% lower on average, two seeds of three. At t = 20 and t = 50 it is
0.6% and 0.7% higher. Files: `figures/rung4/vr/`; the rule, the secondary readings and the clock are in
`docs/notes/vr-preregistration.md`. The plain side also gives the ÷ √pot arm its second and third seed:
at 1M hands the three lie within 1.0% of each other. The baseline stays off.

## The Modal main run: started, then stopped

The Modal trainer's directory `deep/` on the volume `drawmaha-rung4` holds a 3 × 64 run with
`--target 500`, started 2026-10-23 16:40 UTC on 32 workers (about 127 s per iteration). It was
stopped at t = 64, six minutes after the sweep's verdict (written 20:07 UTC) picked 3 × 128
over 3 × 64. Its marks t = 10, 20 and 50 and a resume at t = 64 are kept there, and none of
them has been graded. Because the sweep superseded its net size, it is a dead arm. Its marks
would only be worth grading as a Modal-vs-Mac reproducibility check of
`figures/rung4/grades.json`, which is the same config.

## The 16,000-step arm: 4 × 256 at half the learning rate, run to t = 506, graded to t = 500, flat

`runs/sweep-256x4-s16000-lr5e-4`, started 2026-10-25 02:11 EDT on this Mac and stopped at
t = 506 on 2026-10-26 once the t = 500 grade showed the curve had flattened:

    uv run --extra deep python scripts/deepcfr/run_deep_cfr.py --out runs/sweep-256x4-s16000-lr5e-4 \
        --target 1000 --walks 10000 --workers 16 --width 256 --depth 4 --steps 16000 \
        --lr 5e-4 --device mps --save-every-s 600

It asks whether the plateau in finding 3 is fit error: four times the steps of the 4,000-step
arm at half its rate, so each refit can settle closer to the weighted mean it is fitting. At
about 152 s an iteration, 1,000 iterations is roughly 42 hours.

**Stop rule, fixed before its marks are graded.** Keep going past t = 100 only if its exact
average at t = 100 is below 0.121, which is more than 10% below the double-fit arm's 0.134 (the
same 10% bar the size sweep used). If it is not, the extra fit buys nothing at this net size
and the remaining ~38 hours are better spent elsewhere. t = 50 (bar: 0.167) is an early warning
only, because a longer fit has been worse early before (finding 2).

**What it said.** The exact average at t = 100 was 0.133 — under the double-fit arm's 0.134 by
less than 1%, nowhere near the 0.121 bar — so by the rule the longer fit buys nothing at this
net size. The arm was run on anyway to see the shape of the curve past 1M hands, which no other
net had shown: 0.115 at t = 200 and 0.108 at t = 500 (Π 0.136, the current iterate 0.265), and
it was stopped at t = 506. Finding 3 reads the slope. The marks t = 10, 20 and 50 were graded
after the fact so the file holds every kept mark.

**What shipped from it.** Its two averages at t = 500 are the release `rung4-deep-t500`
(`deep-256x4-s16000-lr5e-4-t500-pi.npz` and `…-exact.npz`, the files `grade` wrote under
`runs/…/frozen/`), and `uv run minidraw-ranges --release deep-pi` / `--release deep-exact`
export them for `/solver`, where a switch shows either beside rung 3's tabular strategy with
the grade quoted from this file (see `figures/AGENTS.md`).

Grade a mark as it lands, without Modal spend:

    uv run --extra deep --with modal modal run scripts/deepcfr/modal_rung4.py::grade \
        --local runs/sweep-256x4-s16000-lr5e-4 --marks 20 \
        --grades figures/rung4/sweep_256x4-s16000-lr5e-4.json

A grade takes several minutes and competes with the trainer for cores, so grade one mark at a
time while a trainer is live.

## The pot arms and the full-rate arm: three 16,000-step runs to t = 200, 2026-10-26 to 27

Three more 4 × 256, 16,000-step arms, each to t = 200 (2M hands per seat) on this Mac with
`--device mps --workers 16`, started 2026-10-26 19:20 EDT (÷ √pot), 21:05 EDT (lr 1e-3, raw)
and 2026-10-27 02:54 EDT (÷ pot); 175 to 240 s an iteration, the refit nearly all of it. The
pot arms were run from an uncommitted branch where `--pot-power` defaulted to 0 and had to be
asked for; from this change on, ½ is the default and the same runs read

    uv run --extra deep python scripts/deepcfr/run_deep_cfr.py --out runs/pot0.5-256x4-s16000-lr5e-4 \
        --target 200 --walks 10000 --workers 16 --width 256 --depth 4 --steps 16000 \
        --lr 5e-4 --device mps --save-every-s 600                     # --pot-power 0.5 is the default
    …  --out runs/pot1-256x4-s16000-lr5e-4 … --pot-power 1
    …  --out runs/sweep-256x4-s16000 … --lr 1e-3 --pot-power 0

Each arm's marks t = 10, 100 and 200 were graded (the ÷ pot arm's t = 10 was not) by
`modal_rung4.py::grade --local runs/<arm> --grades figures/rung4/<file>`, and the files were
copied into `figures/rung4/` as `sweep_256x4-s16000.json` (lr 1e-3; the name follows the
`sweep_*` scheme, which omits a setting at the spec's value) and `pot_0.5-…`, `pot_1-…`.
Finding 7 reads them. A run saved before `pot_power` existed resumes only with `--pot-power 0`:
its state reads as raw chips, and a resume under the new default is refused by name.

**The ÷ pot arm went on.** After its t = 200 grade the ÷ pot arm was resumed with `--target 2000`
on this Mac (mps, 16 workers) and ran to t = 2,000, 100.7 hours of training clock in all, with
marks kept at 500, 1,000 and 2,000; each was graded by `modal_rung4.py::grade --local
runs/pot1-256x4-s16000-lr5e-4 --marks <t> --grades …` as it landed, the last on 2026-11-02, and
`figures/rung4/pot_1-256x4-s16000-lr5e-4.json` now holds all five marks. Finding 8 reads them;
the homepage, the Benchmarks page and `/mini-drawmaha`'s Figures 8, 9 and 13 draw this file against
LCFR. The t = 500 and 1,000 marks' frozen averages are in `runs/…/frozen/` and are not released:
the best graded Deep CFR object is now this arm's exact average at t = 1,000 (0.0679), and
releasing it for `/solver` and the Play tab is a catalogue edit, an asset upload and a re-export.

**What shipped from it.** The ÷ √pot arm's two averages at t = 200 are the release
`rung4-deep-pot0.5-t200` (`deep-pot0.5-256x4-s16000-lr5e-4-t200-exact.npz` and `…-pi.npz`, the
files `grade` wrote under `runs/pot0.5-…/frozen/`), catalogued with the three earlier releases in
`src/drawmaha_solver/minidrawmaha/answer/releases.py`. The exact average — 0.086, the best
graded Deep CFR object when it was packed; the ÷ pot arm's 0.068 at t = 1,000 (finding 8) is
not released — is what `uv run minidraw-deals` packs for `/rung3`'s Play tab,
which quotes that grade from the pack's manifest. `/solver` and the Learn tab still show the
t = 500 raw arm's Π and exact average (`rung4-deep-t500`); moving them to this release is a
catalogue edit and a re-export.

## Not yet run

- The 2,000-iteration Modal run at the chosen size, the spec's headline, was made on a Mac
  instead: the ÷ pot arm of finding 8. A Modal run of the same config would be a
  reproducibility check, not a new arm.
- The tᵞ sample-weight arm (γ = 0 vanilla, γ = 2 quadratic). Linear is γ = 1.
- ÷ √pot with lr 1e-3: the two single-seed gains of finding 7 have not been tried together,
  and it is the pairing the default config now runs.
- A raw arm with a looser gradient clip, to separate the pot weighting from the clipping
  regime it changes (finding 7's last caveat).
- The √pot arm past t = 200: whether it flattens where the ÷ pot arm did (0.068) or elsewhere.
- A bigger net, or the cross-entropy Π, run to t = 2,000 under ÷ pot: whether anything moves the
  0.068 floor, now that the table is known to pass it. Finding 9 says what to expect: at 4 × 256
  the floor is about half capacity and half training, and a 4 × 512 copy of the table grades
  0.0175, so a wider net trained the same way is capped near its own copy and the larger gain is
  in the training.
- A second seed for any arm but ÷ √pot, which has three at t = 100 (finding 10). Every comparison in
  findings 1 to 9 is one seed, so differences under ~10% are suggestive, not settled.
- The targeted-sampling race: five arms × three seeds, a table screen then the network final,
  pre-registered in `docs/notes/targeting-preregistration.md` (the launcher is
  `scripts/deepcfr/targeting_experiment.py`). Nothing has been raced with the boost yet.
