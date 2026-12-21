/*
 * content-map.js — the research map's data, as the two studies draw it.
 *
 * A snapshot of the content-map proposal of 2026-12-22 (seven angles, 27
 * tests, each with a status, a rigor strip and the test it grew out of),
 * with three fields added for the drawing: an angle's short `name` and its
 * plain-words `blurb`, and a test's display `title` and one-line `what`.
 *
 * The numbers are QUOTED from that proposal, several from results that are
 * not committed yet (`committed: false`); the pages say so where they print
 * one. When the research section is built for real, each number is read from
 * its grade file and this snapshot goes away.
 *
 * The object sits between two marker comments as strict JSON, so
 * `tests/test_research_studies.py` can read it without running JavaScript.
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.CONTENT_MAP = factory();
})(typeof self !== 'undefined' ? self : this, function () {
  return /* content-map:begin */{
 "root": {
  "value": "0.068",
  "unit": "chips per hand",
  "line": "Deep CFR flattens at 0.068 chips per hand; the LCFR table reaches 0.061 at the same 20M hands and beats it at equal hours"
 },
 "angles": [
  {
   "id": "foundation",
   "name": "Foundation",
   "question": "Mini-drawmaha is solved twice and the net has a floor",
   "blurb": "The two numbers every other test is measured against. A table trained by sampled CFR reaches 0.061 chips per hand at 20M hands. At 1M hands the net is a tenth as exploitable as the table, and from 10M it stops at 0.068."
  },
  {
   "id": "net",
   "name": "Network",
   "question": "Is the floor the net or its training?",
   "blurb": "If the net were too small to hold the strategy, no change to training could help. These tests size the net, lengthen its fits and copy a solved table straight into it to see how much it can hold."
  },
  {
   "id": "averaging",
   "name": "Averaging",
   "question": "How regrets and strategies are weighted over time",
   "blurb": "CFR’s answer is an average over every iteration it ran. Which iterations count for how much, and how each regret is scaled before the net fits it, decides what that average converges to."
  },
  {
   "id": "sampling",
   "name": "Sampling",
   "question": "Where the samples go",
   "blurb": "Each iteration can only afford so many hands. These tests ask whether aiming them at the leakiest spots, or sharing one play-out across every hand at a public spot, buys a better strategy for the same work."
  },
  {
   "id": "variance",
   "name": "Variance",
   "question": "How noisy each sample is",
   "blurb": "A sampled regret is the true regret plus noise. VR-MCCFR subtracts a learned baseline from each sample, so the same hands carry less noise into the table or the net."
  },
  {
   "id": "sizing",
   "name": "Sizing",
   "question": "One solver for every stack, bet menu and rake",
   "blurb": "Today a new stack depth or bet size means training again. This angle gives the settings to the net as inputs, so one model covers them all."
  },
  {
   "id": "rigor",
   "name": "Rigor",
   "question": "How a verdict is earned",
   "blurb": "The rules every other test is read by: what counts as equal work, whether two machines give the same grade, and how many seeds a claim needs."
  }
 ],
 "tests": [
  {
   "id": "race",
   "angle": "foundation",
   "title": "The four-rule race",
   "what": "Four ways of weighting regret, raced on the table.",
   "status": "SETTLED",
   "seeds": 1,
   "prereg": false,
   "date": "2026-10-01",
   "from": [
    "root"
   ],
   "line": "LCFR 0.061 at 20M hands; keeping negative regret beats CFR+ and DCFR 3-4x; linear averaging beats uniform",
   "numbers": {
    "lcfr_20m": 0.061,
    "vanilla_20m": 0.086,
    "cfrplus_20m": 0.248,
    "dcfr_20m": 0.25
   },
   "figures": [
    "race curves by rule",
    "averaging columns"
   ],
   "committed": true
  },
  {
   "id": "leak-profile",
   "angle": "foundation",
   "title": "Where the 0.061 leaks",
   "what": "Where the table’s remaining 0.061 sits, by round and by how often a spot is visited.",
   "status": "SETTLED",
   "seeds": 1,
   "prereg": false,
   "date": "2026-10-28",
   "from": [
    "race"
   ],
   "line": "72% of the 0.061 leaks in round 2; per visit the rarest band leaks far more than the commonest; the 8 round-1 lines hold 22% of the leak on 0.13% of infosets",
   "figures": [
    "leak by reach band",
    "leak by betting line"
   ],
   "committed": true
  },
  {
   "id": "equal-hands",
   "angle": "foundation",
   "title": "Net vs table, equal hands",
   "what": "The net and the table graded at the same number of hands.",
   "status": "SETTLED",
   "seeds": 1,
   "prereg": false,
   "date": "2026-11-03",
   "from": [
    "race"
   ],
   "line": "the pot-divided net is a tenth as exploitable at 1M hands, flattens at 0.068 from 10M; the table passes it between 10M and 20M; equal hours favour the table; head to head a draw; LCFR round 1 + net round 2 = 0.0599",
   "numbers": {
    "net": {
     "1M": 0.114,
     "2M": 0.084,
     "5M": 0.071,
     "10M": 0.068,
     "20M": 0.068
    },
    "lcfr": {
     "1M": 1.131,
     "2M": 0.63,
     "5M": 0.264,
     "10M": 0.126,
     "20M": 0.061
    },
    "hours": {
     "1M": 6.2,
     "2M": 10.6,
     "5M": 22.5,
     "10M": 51.7,
     "20M": 100.7
    },
    "head_to_head_per_hand": 0.0023,
    "splice": 0.0599
   },
   "figures": [
    "two clocks on one ruler of hands",
    "price ratio; equal-hours chart still to build"
   ],
   "committed": "grades yes; head-to-head and splice no (Desktop rung4-pot1-final)"
  },
  {
   "id": "size-sweep",
   "angle": "net",
   "title": "Net-size sweep",
   "what": "Wider and deeper nets, each trained the same way.",
   "status": "SETTLED",
   "seeds": 1,
   "prereg": true,
   "date": "2026-10-23",
   "from": [
    "equal-hands"
   ],
   "line": "width is the lever: 3x64 to 3x128 cut 36% at 1M hands; an extra layer 2-9%",
   "numbers": {
    "3x64": 0.382,
    "4x64": 0.375,
    "3x128": 0.243,
    "4x128": 0.221,
    "4x256": 0.152
   },
   "figures": [
    "width vs depth at 1M hands"
   ],
   "committed": true
  },
  {
   "id": "refit",
   "angle": "net",
   "title": "Refit length and rate",
   "what": "More gradient steps per fit, and a lower learning rate.",
   "status": "SETTLED",
   "seeds": 1,
   "prereg": "stop rule",
   "date": "2026-10-26",
   "from": [
    "size-sweep"
   ],
   "line": "4x the refit steps took 12% off 4x256 and flattened at 0.108; longer fits are worse early",
   "numbers": {
    "s8000_1M": 0.134,
    "s16000_1M": 0.133,
    "s16000_5M": 0.108
   },
   "figures": [
    "refit steps vs learning rate"
   ],
   "committed": true
  },
  {
   "id": "averages",
   "angle": "net",
   "title": "Exact average, Π, current",
   "what": "Three strategies one run can hand back: the exact average, the policy net Π and the current iterate.",
   "status": "SETTLED",
   "seeds": 1,
   "prereg": false,
   "date": "2026-10-26",
   "from": [
    "refit"
   ],
   "line": "exact < Pi < current at every linear mark; Pi costs 0.035 on top of the model; cross-entropy closes most of Pi's gap",
   "figures": [
    "three averages by mark",
    "Pi loss sweep"
   ],
   "committed": true
  },
  {
   "id": "distill",
   "angle": "net",
   "title": "Distillation",
   "what": "A solved table copied into the net by supervised learning, to measure what the net can hold.",
   "status": "SETTLED",
   "seeds": 1,
   "prereg": false,
   "date": "2026-11-06",
   "from": [
    "equal-hands"
   ],
   "line": "the table copied into 4x256 grades 0.0331-0.0389 vs teacher 0.0157 and Deep CFR 0.0685: capacity at most a third of the floor; 4x512 holds 0.0175; reach weighting worth 2.6x; no transfer to an unseen half (0.1046)",
   "numbers": {
    "teacher": 0.0157,
    "4x256": 0.0389,
    "4x256_400k": 0.0331,
    "4x512": 0.0175,
    "4x1024": 0.0158,
    "unweighted": 0.0995,
    "half_rows": 0.1046,
    "deep_cfr": 0.0685
   },
   "figures": [
    "copy grade by parameter count",
    "the three gaps"
   ],
   "committed": true
  },
  {
   "id": "wide-net",
   "angle": "net",
   "title": "Deep CFR at 4 × 512",
   "what": "The same training at twice the width.",
   "status": "PLANNED",
   "from": [
    "distill"
   ],
   "line": "Deep CFR at 4x512: does training cap the plateau?",
   "committed": false
  },
  {
   "id": "rule-screens",
   "angle": "averaging",
   "title": "DCFR and CFR+ screens",
   "what": "DCFR and CFR+ discounting applied per sample under Deep CFR.",
   "status": "NEGATIVE",
   "seeds": 1,
   "prereg": false,
   "date": "2026-10-25",
   "from": [
    "race"
   ],
   "line": "per-sample DCFR and CFR+ are 17x worse than linear at 500k hands and get worse; 2-4% of negative regret mass survives by t=50",
   "numbers": {
    "linear_500k": 0.173,
    "dcfr_500k": 2.87,
    "cfrplus_500k": 3.092
   },
   "figures": [
    "screens vs linear by mark",
    "sign-flip shares"
   ],
   "committed": true
  },
  {
   "id": "pot-targets",
   "angle": "averaging",
   "title": "Pot-normalised targets",
   "what": "Regret targets divided by the pot, or its square root, before the net fits them.",
   "status": "SETTLED",
   "seeds": 1,
   "prereg": false,
   "date": "2026-10-27",
   "from": [
    "refit"
   ],
   "line": "dividing regret targets by sqrt(pot) or pot cuts 25% at 2M hands; pot's floor 0.068 vs raw 0.108; the two tie; the noise yardstick is not a seed gap; clipping confound open",
   "numbers": {
    "raw_2M": 0.115,
    "sqrtpot_2M": 0.086,
    "pot_2M": 0.084,
    "raw_floor": 0.108,
    "pot_floor": 0.068
   },
   "figures": [
    "three divisors at 1M and 2M",
    "floors"
   ],
   "committed": true
  },
  {
   "id": "friction",
   "angle": "averaging",
   "title": "Friction",
   "what": "A pull on the current strategy toward a reference that resets every 10k hands.",
   "status": "NEGATIVE",
   "seeds": "1-2",
   "prereg": false,
   "date": "2026-12-03",
   "from": [
    "race"
   ],
   "line": "at 5M hands every LCFR friction arm is above its control (mu=10 +3.4/+3.9%, seed gap <=1.2%); CFR+ -0.4 to -1.7% inside noise; the current strategy beats its own average at all 208 marks",
   "figures": [
    "mu sweep at 5M vs control",
    "current/average ratio by mark"
   ],
   "committed": "1M jsonl yes; 5M claims only on Desktop (friction-5m/claims.json), raw runs deleted 2026-12-21"
  },
  {
   "id": "current-vs-average",
   "angle": "averaging",
   "title": "Current vs average",
   "what": "The strategy at the last iteration against the average of all of them.",
   "status": "SETTLED",
   "seeds": 1,
   "date": "2026-12-03",
   "from": [
    "friction"
   ],
   "line": "LCFR's current strategy is ~30% less exploitable than its average until ~10M hands; the average overtakes between 10M and 20M",
   "figures": [
    "current vs average over hands, LCFR and CFR+"
   ],
   "committed": "no (Desktop cfr-current-vs-average/analysis/out)"
  },
  {
   "id": "weights",
   "angle": "averaging",
   "title": "Averaging weights",
   "what": "A t² average, a delayed start, or the current iterate as the answer.",
   "status": "PLANNED",
   "from": [
    "current-vs-average"
   ],
   "line": "t^2 average, delayed start, the current iterate as the answer (D4a)",
   "committed": false
  },
  {
   "id": "boost-race",
   "angle": "sampling",
   "title": "Targeted sampling",
   "what": "Extra play-outs aimed at the leakiest spots, at three grains.",
   "status": "NULL",
   "seeds": 3,
   "prereg": true,
   "equal_clock": true,
   "date": "2026-12-06",
   "from": [
    "leak-profile"
   ],
   "line": "best arm infoset 1.2% under none, lower in every pair but far under the 10% bar; at equal clock 2.21 vs 0.62 (boost = 83% of clock); round-2 noise cut ~5,000x yet round-2 leak flat",
   "numbers": {
    "none": [
     0.6252,
     0.6211,
     0.6243
    ],
    "random": [
     0.6182,
     0.6234,
     0.6199
    ],
    "infoset": [
     0.6169,
     0.6151,
     0.6157
    ],
    "infoset_equal_clock": [
     2.2096,
     2.206,
     2.2157
    ],
    "boost_share_of_clock": 0.835
   },
   "figures": [
    "curves by arm vs hands",
    "curves vs clock"
   ],
   "committed": "no (~/drawmaha-race/figures/rung4/targeting)"
  },
  {
   "id": "per-spot",
   "angle": "sampling",
   "title": "Where the boost went",
   "what": "The boost race read spot by spot: did the targeted spots leak less?",
   "status": "SETTLED",
   "date": "2026-12-16",
   "from": [
    "boost-race"
   ],
   "line": "targeted spots 2-4x quieter but their leak +3.0% vs a +-2.0% placebo; rows rarer than 1 in a billion are 44% of infosets and 0.1% of the leak",
   "numbers": {
    "rare_band_share_infosets": 0.437,
    "rare_band_share_leak": 0.0013
   },
   "figures": [
    "leak by reach band at t=200",
    "targeted vs placebo spots"
   ],
   "committed": "no (Desktop rare-spot-leak, boost-per-spot-report)"
  },
  {
   "id": "pcs",
   "angle": "sampling",
   "title": "PCS",
   "what": "Public chance sampling: one opponent-range play-out per public spot updates every hero hand there.",
   "status": "WIN at equal hands, LEVEL at equal clock",
   "seeds": 3,
   "prereg": true,
   "equal_clock": true,
   "placebo": true,
   "date": "2026-12-20",
   "from": [
    "boost-race"
   ],
   "line": "0.140/0.141/0.142 vs none 0.625/0.621/0.624 (77% lower, every pair, placebo passed); at none's clock 0.641/0.566/0.620 vs 0.625/0.621/0.624 (-2.3%); a pcs iteration costs 9x, break-even 4.5x; pool inert so unaimed",
   "numbers": {
    "pcs": [
     0.1397,
     0.1411,
     0.1415
    ],
    "none": [
     0.6252,
     0.6211,
     0.6243
    ],
    "pcs_at_none_clock": [
     0.641,
     0.566,
     0.62
    ],
    "cost_multiple": 8.98,
    "breakeven": 4.5,
    "leak_by_stage_none": {
     "round1": 0.192,
     "draw": 0.06,
     "round2": 0.372
    },
    "leak_by_stage_pcs": {
     "round1": 0.037,
     "draw": 0.01,
     "round2": 0.094
    }
   },
   "figures": [
    "pcs vs none vs infoset over hands, three seeds",
    "the same over clock with break-even"
   ],
   "committed": "no (~/drawmaha-race/figures/rung4/pcs, pcs-verdict); PR #99 merged"
  },
  {
   "id": "sorted",
   "angle": "sampling",
   "title": "Sorted showdown",
   "what": "The showdown read from a rank-ordered prefix sum, to make a PCS step cheaper.",
   "status": "SETTLED",
   "seeds": 1,
   "date": "2026-12-21",
   "from": [
    "pcs"
   ],
   "line": "same strategy (0.139 vs 0.140 at t=200); boost 1.51x faster, a pcs iteration 6.5x plain (was 9x); wins the first 45 minutes at equal clock, trails 1.4x at 2.8 h",
   "numbers": {
    "sorted_t200": 0.1391,
    "pcs_t200": 0.1397,
    "cost_multiple_sorted": 6.48,
    "cost_multiple_pcs": 8.98,
    "breakeven": 4.5
   },
   "figures": [
    "seconds per iteration: walks, boost, refresh",
    "equal-clock curve, sorted vs plain"
   ],
   "committed": "no (~/drawmaha-race/figures/rung4/pcs-sorted)"
  },
  {
   "id": "dose",
   "angle": "sampling",
   "title": "PCS dose curve",
   "what": "How few boosted spots keep the PCS gain.",
   "status": "RUNNING",
   "prereg": true,
   "date": "2026-12-22",
   "from": [
    "sorted"
   ],
   "line": "B = 250 and 100 spots, each also round-2-only, vs none and sorted pcs at B = 490; on Modal",
   "pr": 101,
   "committed": false
  },
  {
   "id": "pcs-base",
   "angle": "sampling",
   "title": "PCS as the base learner",
   "what": "Public chance sampling in place of the walks themselves.",
   "status": "PLANNED",
   "from": [
    "pcs"
   ],
   "line": "public chance sampling as the base learner, every hero hand of every walk from one play-out",
   "committed": false
  },
  {
   "id": "noise-ceiling",
   "angle": "variance",
   "title": "The noise ceiling",
   "what": "How much of a sample’s variance a baseline could remove, by stage.",
   "status": "SETTLED",
   "date": "2026-12-20",
   "from": [
    "per-spot"
   ],
   "line": "95-98% of a walk sample's variance in round 1 and the draw is below the row (reachable by a baseline); 5-45% in round 2 where the opponent's hand dominates",
   "figures": [
    "ceiling by stage under three strategies"
   ],
   "committed": "PR #100 branch (figures/rung3/vr)"
  },
  {
   "id": "vr-table",
   "angle": "variance",
   "title": "VR-MCCFR",
   "what": "A running-mean baseline subtracted from every sampled return, on the table.",
   "status": "WIN at equal hands, LEVEL at equal clock",
   "seeds": 3,
   "prereg": true,
   "equal_clock": true,
   "date": "2026-12-20",
   "from": [
    "noise-ceiling"
   ],
   "line": "class-keyed running-mean baseline: 10% at t=10, 17% at t=50, 13% at t=100, 8.7% at t=200, every pair lower from t=5; +20% a walk makes it a wash at equal clock on the table; decay inflates a bucketed store 1.7-1.9x; sign fold lifted Leduc control to 25-42%",
   "numbers": {
    "gain_by_t": {
     "10": 0.101,
     "20": 0.155,
     "50": 0.169,
     "100": 0.129,
     "200": 0.087
    },
    "vr_t100": [
     0.971,
     0.972,
     0.975
    ],
    "none_t100": [
     1.121,
     1.117,
     1.114
    ],
    "walk_cost": "+20%"
   },
   "figures": [
    "gain over plain by mark, three seeds",
    "Leduc control folded vs unfolded"
   ],
   "committed": "PR #100 branch"
  },
  {
   "id": "vr-labels",
   "angle": "variance",
   "title": "Cleaner labels",
   "what": "The same baseline, measured as label noise for the net.",
   "status": "SETTLED",
   "seeds": 3,
   "date": "2026-12-20",
   "from": [
    "vr-table"
   ],
   "line": "label noise 15-17% lower in round 1 and the draw; one refit on the baselined memory grades 10-15% better, 15-26% at a quarter of the rows",
   "committed": "PR #100 branch"
  },
  {
   "id": "vr-net",
   "angle": "variance",
   "title": "VR-MCCFR on the net",
   "what": "VR-MCCFR with the net as the learner.",
   "status": "RUNNING (smoke) / PLANNED",
   "from": [
    "vr-labels"
   ],
   "line": "vr_class vs none at the net tier, 3 seeds to t=100, ~17 GPU-hours; the walk is a twentieth of a net iteration",
   "committed": false
  },
  {
   "id": "flex",
   "angle": "sizing",
   "title": "Settings as inputs",
   "what": "Stack, rake and bet menus as net inputs, so one model covers every setting.",
   "status": "PLANNED (design studied)",
   "date": "2026-12-20",
   "from": [
    "root"
   ],
   "line": "a setting is a public card dealt before the hand; rake, then stacks, then menus; one extra bet size grows the table 15-28x so the walk must query the net",
   "figures": [
    "tree size by stack and menu"
   ],
   "committed": "no (Desktop flexible-solver-report/tree_sizes.json)"
  },
  {
   "id": "hands-ruler",
   "angle": "rigor",
   "title": "Hands are the ruler",
   "what": "Whether exploitability depends on hands dealt or on how they are batched.",
   "status": "SETTLED",
   "date": "2026-12-20",
   "from": [
    "root"
   ],
   "line": "W=10 lockstep and K=10,000 walks agree within 1% at every mark from 100k to 2M hands: hands per seat is the ruler",
   "committed": "half (rung-3 grades yes; race table-none grades no)"
  },
  {
   "id": "mac-modal",
   "angle": "rigor",
   "title": "Mac and Modal agree",
   "what": "The same run on the Mac and on Modal, compared digit for digit.",
   "status": "SETTLED",
   "date": "2026-12-16",
   "from": [
    "root"
   ],
   "line": "a cell re-run on the Mac reproduces its Modal grade to every digit",
   "pr": 98,
   "committed": "grades not committed"
  },
  {
   "id": "three-seed",
   "angle": "rigor",
   "title": "Three-seed experiment",
   "what": "{raw, √pot, pot} × three seeds, pre-registered.",
   "status": "PLANNED",
   "from": [
    "pot-targets"
   ],
   "line": "{raw, sqrt pot, pot} x 3 seeds at one rate plus 3 LCFR seeds, ~52 h on the Mac; recommended 2026-10-29 and 2026-12-03",
   "committed": false
  }
 ]
}/* content-map:end */;
});
