/*
 * content-map.js — the research map's data, as the two studies draw it.
 *
 * A snapshot of the content-map proposal of 2026-12-22 (seven research
 * areas, 27 experiments, each with a status, a rigor strip and the
 * experiment it follows from), plus the words a reader is shown:
 *
 *   an area's   `name`, `question` and `blurb`
 *   a test's    `title`, `what` (what was tried), `result` (what happened),
 *               `stats` (up to three headline numbers, each with a label)
 *               and `figures` (the names of the charts that will go there);
 *               and `headline` where one status word cannot answer "did it
 *               work?": a win at equal hands that is a tie at equal training
 *               time says both halves, and the test file demands it
 *
 * Those words are written to be read without decoding: no metaphor, the
 * proposal's jargon spelled out. `tests/test_research_studies.py` holds them
 * to that. A test's `line` and `numbers` are the proposal's own shorthand,
 * kept as the source the plain words were written from; the pages do not
 * show them.
 *
 * The numbers are QUOTED from that proposal, several from results that are
 * not committed yet (`committed: false`); the pages say so where they print
 * one. When the research section is built for real, each number is read from
 * its grade file and this snapshot goes away.
 *
 * The object sits between two marker comments as strict JSON, so the test
 * file can read it without running JavaScript.
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.CONTENT_MAP = factory();
})(typeof self !== 'undefined' ? self : this, function () {
  return /* content-map:begin */{
 "root": {
  "value": "0.068",
  "unit": "chips per hand",
  "line": "Deep CFR flattens at 0.068 chips per hand; the LCFR table reaches 0.061 at the same 20M hands and beats it at equal hours",
  "note": "Deep CFR’s limit"
 },
 "angles": [
  {
   "id": "foundation",
   "name": "Baselines",
   "question": "The two reference solvers and their best results",
   "blurb": "The numbers every experiment is compared against. The table solver (Linear CFR) reaches an exploitability of 0.061 chips per hand after 20M hands. Deep CFR is ten times better than the table at 1M hands, then stops improving at 0.068 from 10M hands on."
  },
  {
   "id": "net",
   "name": "Network",
   "question": "Is the network too small, or is it trained badly?",
   "blurb": "If the network were too small to represent a good strategy, no change to training could help. These experiments change the network’s size and how long it is fitted, and copy a finished table solution into it to see how much it can hold."
  },
  {
   "id": "averaging",
   "name": "Averaging",
   "question": "How much each iteration counts in the final strategy",
   "blurb": "CFR’s output is an average over all of its iterations. These experiments change how the iterations are weighted and how regrets are scaled before the network learns them."
  },
  {
   "id": "sampling",
   "name": "Sampling",
   "question": "Which hands and decision points get sampled",
   "blurb": "Each iteration can only play a limited number of hands. These experiments spend extra samples on the decision points where the strategy loses the most, or reuse one sampled play-out for every hand at the same public situation."
  },
  {
   "id": "variance",
   "name": "Variance reduction",
   "question": "Making each sampled value less noisy",
   "blurb": "A sampled regret is the true regret plus random noise. VR-MCCFR subtracts a learned estimate, called a baseline, from each sample to remove part of that noise."
  },
  {
   "id": "sizing",
   "name": "Bet sizes",
   "question": "One model for every stack depth, bet size and rake",
   "blurb": "Today a different stack depth or bet size needs a new training run. This area gives those settings to the network as inputs, so one model covers all of them."
  },
  {
   "id": "rigor",
   "name": "Fair comparisons",
   "question": "Checks that two results can be compared",
   "blurb": "Checks on how results are compared: what counts as equal work, whether two machines give the same result, and how many random seeds a claim needs."
  }
 ],
 "tests": [
  {
   "id": "race",
   "angle": "foundation",
   "title": "Regret-weighting rules",
   "what": "Four versions of CFR, differing in how they weight past regrets, run on the table solver to 20M hands.",
   "result": "Linear CFR was best, at 0.061 chips per hand. Rules that keep negative regrets were 3 to 4 times better than CFR+ and DCFR, and a linearly weighted average beat a uniform one.",
   "stats": [
    {
     "value": "0.061",
     "label": "Linear CFR at 20M hands"
    },
    {
     "value": "0.086",
     "label": "plain CFR"
    },
    {
     "value": "0.25",
     "label": "CFR+ and DCFR"
    }
   ],
   "figures": [
    "Exploitability over hands, one line per rule",
    "Linear against uniform averaging"
   ],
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
   "committed": true
  },
  {
   "id": "leak-profile",
   "angle": "foundation",
   "title": "Where the table loses",
   "what": "The table solver’s remaining 0.061 chips per hand, broken down by betting round and by how often each decision point is reached.",
   "result": "72% of the loss is in the second betting round. Rarely reached decision points lose far more per visit than common ones. The 8 first-round betting lines hold 22% of the loss on 0.13% of the decision points.",
   "stats": [
    {
     "value": "72%",
     "label": "of the loss is in betting round 2"
    },
    {
     "value": "22%",
     "label": "of the loss is in the 8 first-round betting lines"
    },
    {
     "value": "0.13%",
     "label": "of decision points are in those 8 lines"
    }
   ],
   "figures": [
    "Loss by how often a decision point is reached",
    "Loss by betting line"
   ],
   "status": "SETTLED",
   "seeds": 1,
   "prereg": false,
   "date": "2026-10-28",
   "from": [
    "race"
   ],
   "line": "72% of the 0.061 leaks in round 2; per visit the rarest band leaks far more than the commonest; the 8 round-1 lines hold 22% of the leak on 0.13% of infosets",
   "committed": true
  },
  {
   "id": "equal-hands",
   "angle": "foundation",
   "title": "Deep CFR vs the table",
   "what": "Both solvers graded after the same number of training hands.",
   "result": "At 1M hands Deep CFR is ten times less exploitable than the table. It stops improving at 0.068 from 10M hands, and the table passes it between 10M and 20M. At equal training hours the table is ahead. Played against each other they draw.",
   "stats": [
    {
     "value": "0.114",
     "label": "Deep CFR at 1M hands (table: 1.131)"
    },
    {
     "value": "0.068",
     "label": "Deep CFR at 10M hands (table: 0.126)"
    },
    {
     "value": "0.061",
     "label": "the table at 20M hands (Deep CFR: 0.068)"
    }
   ],
   "figures": [
    "Deep CFR and the table over hands",
    "The same over training hours"
   ],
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
   "committed": "grades yes; head-to-head and splice no (Desktop rung4-pot1-final)"
  },
  {
   "id": "size-sweep",
   "angle": "net",
   "title": "Width and depth",
   "what": "Wider and deeper networks, each trained the same way.",
   "result": "Width matters most: going from 64 to 128 units per layer cut exploitability 36% at 1M hands. An extra layer cut it 2 to 9%.",
   "stats": [
    {
     "value": "0.382",
     "label": "3 layers of 64 units, at 1M hands"
    },
    {
     "value": "0.243",
     "label": "3 layers of 128 units"
    },
    {
     "value": "0.152",
     "label": "4 layers of 256 units"
    }
   ],
   "figures": [
    "Exploitability by width and depth at 1M hands"
   ],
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
   "committed": true
  },
  {
   "id": "refit",
   "angle": "net",
   "title": "Longer network fits",
   "what": "More gradient steps each time the network is fitted, and a lower learning rate.",
   "result": "Four times the fitting steps took 12% off the 4 × 256 network, which then stopped improving at 0.108. Longer fits are worse early in training.",
   "stats": [
    {
     "value": "0.152",
     "label": "4 × 256 with the standard fit, at 1M hands"
    },
    {
     "value": "0.134",
     "label": "with four times the fitting steps"
    },
    {
     "value": "0.108",
     "label": "where the longer fit stops improving"
    }
   ],
   "figures": [
    "Exploitability by fitting steps and learning rate"
   ],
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
   "committed": true
  },
  {
   "id": "averages",
   "angle": "net",
   "title": "Which strategy to output",
   "what": "One run can output the exact average of every iteration, a second network trained to imitate that average, or just the last iteration.",
   "result": "The exact average is best, the imitating network second and the last iteration worst, at every checkpoint. The imitating network costs 0.035 chips per hand; a cross-entropy loss closes most of that gap.",
   "stats": [
    {
     "value": "0.035",
     "label": "extra exploitability of the imitating network"
    }
   ],
   "figures": [
    "The three outputs at each checkpoint",
    "Loss functions for the imitating network"
   ],
   "status": "SETTLED",
   "seeds": 1,
   "prereg": false,
   "date": "2026-10-26",
   "from": [
    "refit"
   ],
   "line": "exact < Pi < current at every linear mark; Pi costs 0.035 on top of the model; cross-entropy closes most of Pi's gap",
   "committed": true
  },
  {
   "id": "distill",
   "angle": "net",
   "title": "Distillation",
   "what": "A finished table solution copied into the network by supervised learning, to measure how good a strategy the network can hold.",
   "result": "The copy scores 0.033 to 0.039, against 0.016 for the table it copied and 0.068 for Deep CFR. So network size explains at most a third of Deep CFR’s limit. A 4 × 512 network holds 0.0175.",
   "stats": [
    {
     "value": "0.0157",
     "label": "the table solution being copied"
    },
    {
     "value": "0.033",
     "label": "its best copy in the 4 × 256 network"
    },
    {
     "value": "0.0685",
     "label": "Deep CFR with the same network"
    }
   ],
   "figures": [
    "Copy quality by network size",
    "Table, copy and Deep CFR compared"
   ],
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
   "committed": true
  },
  {
   "id": "wide-net",
   "angle": "net",
   "title": "Deep CFR at 4 × 512",
   "what": "The same training with a network twice as wide.",
   "result": "Not run yet. It would show directly whether training, not network size, sets the limit.",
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
   "title": "DCFR and CFR+",
   "what": "The DCFR and CFR+ discounting rules, applied to each sample inside Deep CFR.",
   "result": "Both were 17 times worse than linear weighting at 500k hands, and getting worse. By iteration 50 only 2 to 4% of the negative regret was left.",
   "stats": [
    {
     "value": "0.173",
     "label": "linear weighting at 500k hands"
    },
    {
     "value": "2.87",
     "label": "DCFR"
    },
    {
     "value": "3.09",
     "label": "CFR+"
    }
   ],
   "figures": [
    "DCFR and CFR+ against linear over hands",
    "Share of regrets that change sign"
   ],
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
   "committed": true
  },
  {
   "id": "pot-targets",
   "angle": "averaging",
   "title": "Pot-divided targets",
   "what": "Each regret target is divided by the pot size, or by its square root, before the network learns it.",
   "result": "Either divisor cut exploitability 25% at 2M hands. With the pot divisor Deep CFR stops at 0.068 instead of 0.108. The two divisors tie. One seed each.",
   "stats": [
    {
     "value": "0.115",
     "label": "no divisor, at 2M hands"
    },
    {
     "value": "0.086",
     "label": "divided by √pot"
    },
    {
     "value": "0.084",
     "label": "divided by the pot"
    }
   ],
   "figures": [
    "The three divisors at 1M and 2M hands",
    "Where each stops improving"
   ],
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
   "committed": true
  },
  {
   "id": "friction",
   "angle": "averaging",
   "title": "Friction",
   "what": "A penalty pulls the current strategy toward a reference strategy that is reset every 10k hands.",
   "result": "At 5M hands every friction setting made Linear CFR’s average worse than its control, by 3.4 to 3.9% at μ = 10. For CFR+ the change was within noise.",
   "stats": [
    {
     "value": "3.4–3.9%",
     "label": "worse than its control at μ = 10, 5M hands"
    },
    {
     "value": "≤ 1.2%",
     "label": "difference between seeds of the control"
    }
   ],
   "figures": [
    "Each friction strength against its control at 5M hands",
    "Last iteration against the average at each checkpoint"
   ],
   "status": "NEGATIVE",
   "seeds": "1-2",
   "prereg": false,
   "date": "2026-12-03",
   "from": [
    "race"
   ],
   "line": "at 5M hands every LCFR friction arm is above its control (mu=10 +3.4/+3.9%, seed gap <=1.2%); CFR+ -0.4 to -1.7% inside noise; the current strategy beats its own average at all 208 marks",
   "committed": "1M jsonl yes; 5M claims only on Desktop (friction-5m/claims.json), raw runs deleted 2026-12-21"
  },
  {
   "id": "current-vs-average",
   "angle": "averaging",
   "title": "Last iteration vs average",
   "what": "The table solver’s strategy at its last iteration, compared with the average over all iterations.",
   "result": "Until about 10M hands the last iteration is roughly 30% less exploitable than the average. The average overtakes it between 10M and 20M hands.",
   "stats": [
    {
     "value": "~30%",
     "label": "how much less exploitable the last iteration is, up to about 10M hands"
    }
   ],
   "figures": [
    "Last iteration and average over hands"
   ],
   "status": "SETTLED",
   "seeds": 1,
   "date": "2026-12-03",
   "from": [
    "friction"
   ],
   "line": "LCFR's current strategy is ~30% less exploitable than its average until ~10M hands; the average overtakes between 10M and 20M",
   "committed": "no (Desktop cfr-current-vs-average/analysis/out)"
  },
  {
   "id": "weights",
   "angle": "averaging",
   "title": "Averaging weights",
   "what": "Weighting iteration t by t² instead of t, starting the average later, or using the last iteration as the answer.",
   "result": "Not run yet.",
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
   "what": "Extra sampled play-outs at the decision points where the strategy loses most, chosen three different ways.",
   "result": "No real gain. The best version was 1.2% better than plain sampling, far below the 10% bar. At the same training time it was much worse (2.21 against 0.62), because the extra samples took 83% of the time. Noise in round 2 fell about 5,000 times, but the round-2 loss did not move.",
   "stats": [
    {
     "value": "0.616",
     "label": "best targeted version, mean of 3 seeds"
    },
    {
     "value": "0.624",
     "label": "plain sampling"
    },
    {
     "value": "83%",
     "label": "of training time spent on the extra samples"
    }
   ],
   "figures": [
    "Each version over hands",
    "Each version over training time"
   ],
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
   "committed": "no (~/drawmaha-race/figures/rung4/targeting)"
  },
  {
   "id": "per-spot",
   "angle": "sampling",
   "title": "Per-spot results",
   "what": "The targeted-sampling runs, examined one decision point at a time.",
   "result": "The targeted decision points were 2 to 4 times less noisy but lost 3.0% more, against a ±2.0% change at untargeted ones. Decision points reached less than once in a billion hands are 44% of all decision points and 0.1% of the loss.",
   "stats": [
    {
     "value": "+3.0%",
     "label": "change in loss at the targeted decision points"
    },
    {
     "value": "±2.0%",
     "label": "change at untargeted ones"
    },
    {
     "value": "44%",
     "label": "of decision points are reached less than once in a billion hands"
    }
   ],
   "figures": [
    "Loss by how often a decision point is reached",
    "Targeted against untargeted decision points"
   ],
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
   "committed": "no (Desktop rare-spot-leak, boost-per-spot-report)"
  },
  {
   "id": "pcs",
   "angle": "sampling",
   "title": "PCS",
   "what": "Public chance sampling. One sampled play-out of the opponent’s whole range at a public situation updates every hand the player could hold there, instead of one play-out per hand.",
   "headline": "Better at the same number of hands, no better at the same training time",
   "result": "At the same number of hands, exploitability was 77% lower (0.14 against 0.62, all three seeds). At the same training time it was no better, because one PCS iteration costs 9 times a plain one. It would need to cost under 4.5 times to pay off.",
   "stats": [
    {
     "value": "0.141",
     "label": "PCS, mean of 3 seeds, at the same hands"
    },
    {
     "value": "0.624",
     "label": "plain sampling"
    },
    {
     "value": "9×",
     "label": "cost of one PCS iteration; it pays off under 4.5×"
    }
   ],
   "figures": [
    "PCS against plain sampling over hands, three seeds",
    "The same over training time"
   ],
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
   "committed": "no (~/drawmaha-race/figures/rung4/pcs, pcs-verdict); PR #99 merged"
  },
  {
   "id": "sorted",
   "angle": "sampling",
   "title": "Faster showdowns",
   "what": "Showdowns are computed from hands sorted by rank, which makes each PCS iteration cheaper.",
   "result": "Same strategy quality (0.139 against 0.140). A PCS iteration now costs 6.5 times a plain one, down from 9. At the same training time it leads for the first 45 minutes, then trails by 1.4 times at 2.8 hours.",
   "stats": [
    {
     "value": "6.5×",
     "label": "cost of a PCS iteration now"
    },
    {
     "value": "9×",
     "label": "cost before"
    },
    {
     "value": "4.5×",
     "label": "cost at which PCS pays off"
    }
   ],
   "figures": [
    "Seconds per iteration, by part",
    "Sorted against unsorted over training time"
   ],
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
   "committed": "no (~/drawmaha-race/figures/rung4/pcs-sorted)"
  },
  {
   "id": "dose",
   "angle": "sampling",
   "title": "PCS with fewer spots",
   "what": "PCS with 250 and 100 boosted situations instead of 490, to find how few keep the gain.",
   "result": "Running on Modal. No result yet.",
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
   "title": "PCS for every sample",
   "what": "Use public chance sampling for all of training, not only for the extra samples.",
   "result": "Not run yet.",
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
   "title": "Removable noise",
   "what": "The share of each sample’s variance that a baseline could remove, measured at each stage of the hand.",
   "result": "95 to 98% in round 1 and the draw. Only 5 to 45% in round 2, where the opponent’s hidden hand causes most of the noise.",
   "stats": [
    {
     "value": "95–98%",
     "label": "of variance is removable in round 1 and the draw"
    },
    {
     "value": "5–45%",
     "label": "in round 2"
    }
   ],
   "figures": [
    "Removable variance at each stage of the hand"
   ],
   "status": "SETTLED",
   "date": "2026-12-20",
   "from": [
    "per-spot"
   ],
   "line": "95-98% of a walk sample's variance in round 1 and the draw is below the row (reachable by a baseline); 5-45% in round 2 where the opponent's hand dominates",
   "committed": "PR #100 branch (figures/rung3/vr)"
  },
  {
   "id": "vr-table",
   "angle": "variance",
   "title": "VR-MCCFR",
   "what": "A running average of past returns is subtracted from each sampled return, so each sample is less noisy. Run on the table solver.",
   "headline": "Better at the same number of hands, no better at the same training time",
   "result": "At the same number of hands, exploitability was 9 to 17% lower, in all three seeds. At the same training time it was no better, because each walk takes 20% longer.",
   "stats": [
    {
     "value": "17%",
     "label": "lower exploitability at iteration 50"
    },
    {
     "value": "8.7%",
     "label": "lower at iteration 200"
    },
    {
     "value": "+20%",
     "label": "time per walk"
    }
   ],
   "figures": [
    "Gain over plain sampling at each checkpoint, three seeds",
    "The same test on Leduc poker"
   ],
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
   "committed": "PR #100 branch"
  },
  {
   "id": "vr-labels",
   "angle": "variance",
   "title": "Cleaner training targets",
   "what": "The same baseline, measured by how noisy the network’s training targets are.",
   "result": "Target noise was 15 to 17% lower in round 1 and the draw. One network fit on the cleaner targets scored 10 to 15% better.",
   "stats": [
    {
     "value": "15–17%",
     "label": "less target noise in round 1 and the draw"
    },
    {
     "value": "10–15%",
     "label": "better score from one fit on the cleaner targets"
    }
   ],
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
   "title": "VR in Deep CFR",
   "what": "VR-MCCFR with the network as the learner, three seeds.",
   "result": "A first small run is under way. The full run, about 17 GPU-hours, has not started.",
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
   "what": "The network takes the stack depth, the rake and the bet sizes as inputs, so one model covers every setting.",
   "result": "Designed, not built. One extra bet size makes the game tree 15 to 28 times larger, so training has to query the network instead of storing a table.",
   "stats": [
    {
     "value": "15–28×",
     "label": "growth of the game tree per extra bet size"
    }
   ],
   "figures": [
    "Game-tree size by stack depth and bet sizes"
   ],
   "status": "PLANNED (design studied)",
   "date": "2026-12-20",
   "from": [
    "root"
   ],
   "line": "a setting is a public card dealt before the hand; rake, then stacks, then menus; one extra bet size grows the table 15-28x so the walk must query the net",
   "committed": "no (Desktop flexible-solver-report/tree_sizes.json)"
  },
  {
   "id": "hands-ruler",
   "angle": "rigor",
   "title": "Counting work in hands",
   "what": "Two very different batch sizes, compared at the same total number of hands.",
   "result": "They agree within 1% at every checkpoint from 100k to 2M hands. So the number of hands is a fair measure of work.",
   "stats": [
    {
     "value": "< 1%",
     "label": "difference between batch sizes at every checkpoint"
    }
   ],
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
   "title": "Mac against Modal",
   "what": "The same run repeated on the Mac and on Modal.",
   "result": "The results match to every digit.",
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
   "title": "Three-seed rerun",
   "what": "The three regret-target divisors (none, √pot, pot), each run with three random seeds under a rule written down in advance.",
   "result": "Not run yet (about 52 hours on the Mac). Every Deep CFR default so far rests on one seed.",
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
