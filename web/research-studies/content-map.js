/*
 * content-map.js — the research map's data, as the two studies draw it.
 *
 * WRITTEN BY scripts/site/make_research_map.py; do not edit. Every number, sentence and
 * chart point here is computed from a committed result file by the area
 * modules under scripts/site/research_map/, and each figure lists the files
 * it was read from under `sources`. To change a word or a chart, change its
 * module and run
 *
 *     uv run python scripts/site/make_research_map.py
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
  "note": "Deep CFR at 20M hands"
 },
 "angles": [
  {
   "id": "deepcfr",
   "name": "Deep CFR",
   "question": "Convergence against tabular Linear CFR, and which average strategy to grade",
   "blurb": "Deep CFR replaces the regret table of external-sampling MCCFR with advantage networks, refit every iteration on reservoir-sampled counterfactual regrets. Mini-drawmaha has 6,220,050 information sets, few enough for tabular Linear CFR to store and for an exact best-response walk to grade any strategy, so the network's exploitability is measured against the table's at equal hands per seat. Every run here uses seed 0 and K = 10,000 traversals per seat per iteration."
  },
  {
   "id": "capacity",
   "name": "Network capacity",
   "question": "Is Deep CFR's limit of about 0.068 chips per hand set by what the advantage network can represent, or by how it is trained?",
   "blurb": "Deep CFR's exact average strategy stops improving near 0.068 chips per hand, measured to 20M hands per seat, while tabular Linear CFR reaches 0.016 at 100M. Either the advantage network cannot represent a less exploitable strategy, or Deep CFR's training (sampled counterfactual regrets, a reservoir-sampled advantage memory, a from-scratch refit every iteration) does not find one. The first experiment varies the network's width, depth and refit budget inside Deep CFR. The second removes Deep CFR and fits the same architecture directly to a converged tabular strategy."
  },
  {
   "id": "regret",
   "name": "Regret weighting",
   "question": "How sampled regrets are discounted across iterations and scaled across information sets",
   "blurb": "These experiments change one thing each about a sampled counterfactual regret: its weight across iterations (vanilla CFR, Linear CFR, CFR+, DCFR), its scale before a network regresses it (division by pot^k), and the payoff it is computed from (RTCFR+). Linear weighting, which depends neither on a regret's sign nor on how often an information set is sampled, was the lowest rule in both solvers: the sign-dependent rules ended 4× higher in the table at 20M hands and 17 to 18× higher in Deep CFR at 500k. Dividing regret targets by a power of the pot is the change in this area that lowered Deep CFR's exploitability, by 25 to 27% at 2M hands."
  },
  {
   "id": "sampling",
   "name": "Sampling",
   "question": "Which information sets should a sampled iteration update, and how many per play-out?",
   "blurb": "External-sampling MCCFR updates the information sets that one dealt hand passes through. Both experiments here add sampled play-outs against the opponent's whole range after each iteration's traversals, weighted so that the expected accumulated regret is unchanged, and differ in where the play-outs go: to the single information sets where the average strategy loses most to a best response, or to public states, where one play-out updates every hand the player could hold. They run on mini-drawmaha with a Linear CFR table in place of the advantage network and are graded by exact best response to the average strategy."
  },
  {
   "id": "variance",
   "name": "Variance reduction",
   "question": "How much sampling variance a baseline can remove, by how it is keyed, and what that buys",
   "blurb": "External-sampling MCCFR samples the chance cards and the opponent's actions, so every regret it stores is unbiased and noisy. VR-MCCFR (Schmid et al. 2019) subtracts a baseline, a control variate, from each sampled return. Mini-drawmaha is too large for a baseline per history, so the baseline is stored per bucket. These experiments measure how much variance each bucket key removes at each stage of the hand, what the best key does to exploitability in the tabular solver, what it does to the regret targets Deep CFR's advantage network is fitted to, and whether Deep CFR trained with it does better."
  }
 ],
 "tests": [
  {
   "id": "convergence",
   "title": "Deep CFR vs tabular LCFR",
   "method": "Deep CFR (advantage networks on external-sampling traversals) against tabular Linear CFR (external-sampling MCCFR)",
   "what": "Both solvers train on the same game from seed 0 and are graded by the exact best-response walk at equal hands per seat. Deep CFR runs K = 10,000 external-sampling traversals per seat per iteration and refits each seat's advantage network from scratch (4 hidden layers of 256 units, 16,000 Adam steps at learning rate 0.0005, samples weighted linearly by iteration) on a 50M-row reservoir, with each regret target divided by the pot at its information set. Its graded strategy is the exact reach-weighted average of the iterates. Linear CFR keeps one regret row per information set and is graded on its linearly weighted average strategy. A second Deep CFR run, the same network on raw regret targets, supplies the marks below 1M hands.",
   "result": "At 1M hands per seat Deep CFR's exploitability is 0.114 chips per hand against LCFR's 1.131, 9.9 times lower. It then stops improving: 0.0679 at 10M hands and 0.0685 at 20M. LCFR keeps falling, from 0.126 at 10M to 0.061 at 20M, and passes Deep CFR between those two marks. One seed each.",
   "status": "SETTLED",
   "date": "2026-11-02",
   "figures": [
    {
     "title": "Deep CFR is 9.9× less exploitable than tabular LCFR at 1M hands, plateaus at 0.068, and LCFR passes it between 10M and 20M",
     "kind": "line",
     "x": {
      "label": "hands per seat",
      "scale": "log",
      "better": null
     },
     "y": {
      "label": "exploitability, chips per hand (lower is better ↓)",
      "scale": "log",
      "better": "lower"
     },
     "series": [
      {
       "name": "Tabular LCFR",
       "points": [
        [
         100000,
         3.048348
        ],
        [
         200000,
         2.696529
        ],
        [
         500000,
         1.876289
        ],
        [
         1000000,
         1.130774
        ],
        [
         2000000,
         0.629627
        ],
        [
         5000000,
         0.264072
        ],
        [
         10000000,
         0.125722
        ],
        [
         20000000,
         0.061346
        ]
       ],
       "tone": 1,
       "band": []
      },
      {
       "name": "Deep CFR, targets ÷ pot",
       "points": [
        [
         1000000,
         0.114301
        ],
        [
         2000000,
         0.084101
        ],
        [
         5000000,
         0.070858
        ],
        [
         10000000,
         0.067941
        ],
        [
         20000000,
         0.068467
        ]
       ],
       "tone": 2,
       "band": []
      },
      {
       "name": "Deep CFR, raw targets",
       "points": [
        [
         100000,
         0.643331
        ],
        [
         200000,
         0.329965
        ],
        [
         500000,
         0.168972
        ],
        [
         1000000,
         0.132636
        ],
        [
         2000000,
         0.115182
        ],
        [
         5000000,
         0.10794
        ]
       ],
       "tone": 3,
       "band": []
      }
     ],
     "sources": [
      "figures/rung3/grades.json",
      "figures/rung4/pot_1-256x4-s16000-lr5e-4.json",
      "figures/rung4/sweep_256x4-s16000-lr5e-4.json"
     ],
     "note": "Both axes are logarithmic. One seed per line; every point is a grade by the exact best-response walk."
    },
    {
     "title": "72% of LCFR's remaining exploitability is in round 2; 53% of Deep CFR's is in round 1 and the draw",
     "kind": "bars",
     "x": {
      "label": "betting stage",
      "scale": "band",
      "better": null
     },
     "y": {
      "label": "exploitability, chips per hand (lower is better ↓)",
      "scale": "linear",
      "better": "lower"
     },
     "series": [
      {
       "name": "Tabular LCFR at 20M hands",
       "points": [
        [
         "round 1",
         0.013677
        ],
        [
         "draw",
         0.003626
        ],
        [
         "round 2",
         0.044043
        ]
       ],
       "tone": 1,
       "band": []
      },
      {
       "name": "Deep CFR exact average, raw regret targets, at 5M hands",
       "points": [
        [
         "round 1",
         0.038608
        ],
        [
         "draw",
         0.018602
        ],
        [
         "round 2",
         0.05073
        ]
       ],
       "tone": 3,
       "band": []
      }
     ],
     "sources": [
      "figures/rung3/exploit_by_reach.json",
      "figures/rung4/exploit_by_reach_deep-exact.json"
     ],
     "note": "Each bar sums the one-step best-response gain over the information sets of that stage; a strategy's three bars sum to its exploitability (0.061 and 0.108)."
    }
   ],
   "cites": [
    {
     "authors": "Brown, N., Lerer, A., Gross, S. & Sandholm, T.",
     "year": 2019,
     "title": "Deep Counterfactual Regret Minimization",
     "venue": "ICML 2019",
     "arxiv": "1811.00164",
     "url": "",
     "cited_in": "src/drawmaha_solver/deepcfr/fit.py"
    },
    {
     "authors": "Brown, N. & Sandholm, T.",
     "year": 2019,
     "title": "Solving Imperfect-Information Games via Discounted Regret Minimization",
     "venue": "AAAI 2019",
     "arxiv": "1809.04040",
     "url": "",
     "cited_in": "src/drawmaha_solver/minidrawmaha/solver/regret_rules.py"
    }
   ],
   "headline": "Deep CFR lower to 10M hands, tabular LCFR lower at 20M",
   "stats": [
    {
     "value": "9.9×",
     "label": "lower exploitability than tabular LCFR at 1M hands"
    },
    {
     "value": "0.068",
     "label": "Deep CFR's plateau, 10M to 20M hands"
    },
    {
     "value": "0.061",
     "label": "tabular LCFR at 20M hands"
    }
   ],
   "why": [
    "Splitting each strategy's exploitability by betting stage shows where each solver is still wrong. LCFR at 20M hands has 72% of its 0.061 in round 2, which holds 6,191,920 of the 6,220,050 information sets: external sampling visits most of those rows rarely, and a row with no visits plays uniform. Deep CFR's exact average (the raw-target run at 5M hands, the checkpoint the decomposition was run on) has 53% of its 0.108 in round 1 and the draw, 2.8 and 5.1 times LCFR's totals there, while its round-2 total is 0.051 against LCFR's 0.044. This is consistent with the network generalising across rarely sampled round-2 information sets, which gives the early lead, and carrying function-approximation error at the frequently reached ones, where a table row with many samples is more accurate than a regression.",
    "The plateau is measured on one seed and one network size. The second 10M hands took 49 of the run's 101 hours of training and did not lower the grade (0.0679 to 0.0685). From 1M to 20M hands LCFR's exploitability fell 18.4-fold, a log-log slope of −0.97. The plateau's level depends on the configuration: the same network on raw regret targets is at 0.108 at 5M hands, against 0.071 here."
   ],
   "seeds": 1,
   "angle": "deepcfr",
   "from": [
    "root"
   ]
  },
  {
   "id": "averages",
   "title": "Exact average vs Π network",
   "method": "Deep CFR's output strategy: the exact reach-weighted average (Single Deep CFR), the average-strategy network Π, and the current iterate",
   "what": "Every mark of every Deep CFR run is graded three ways. The exact average accumulates t · π_t(I) · σ_t(I, a) at every information set as training runs, π_t(I) being the player's own reach under iterate t. It is the linearly weighted average strategy that Single Deep CFR computes from its stored advantage networks, held here in a table because the game can be enumerated. Π is Deep CFR's average-strategy network: a fresh network fit by t-weighted squared error to a 50M-row reservoir of strategy samples taken at the opponent's information sets during traversal. The current iterate is regret matching on the latest advantage networks. A separate sweep holds one run's strategy reservoir fixed and refits Π under other losses, each refit graded by the exact best-response walk.",
   "result": "The exact average is below Π at all 34 graded marks of the 13 runs trained with linear weighting. In the run to 20M hands it ends at 0.068 chips per hand against Π's 0.103 and the current iterate's 0.191. The current iterate is below the exact average at 5 marks, all at 200k hands or fewer. With the reservoir at 5M hands held fixed, Π fit by cross-entropy on a softmax output grades 0.109 against 0.116 for squared error at the same 64,000 steps. Refit on the reservoirs at 1M, 2M, 5M hands it stays within 0.0015 of the exact average, where the Π the run trained went from 0.135 at 2M hands to 0.136 at 5M.",
   "status": "WIN",
   "date": "2026-11-02",
   "figures": [
    {
     "title": "At 20M hands the exact average grades 0.068, Π 0.103 (+51%) and the current iterate 0.191",
     "kind": "line",
     "x": {
      "label": "hands per seat",
      "scale": "log",
      "better": null
     },
     "y": {
      "label": "exploitability, chips per hand (lower is better ↓)",
      "scale": "log",
      "better": "lower"
     },
     "series": [
      {
       "name": "Exact reach-weighted average",
       "points": [
        [
         1000000,
         0.114301
        ],
        [
         2000000,
         0.084101
        ],
        [
         5000000,
         0.070858
        ],
        [
         10000000,
         0.067941
        ],
        [
         20000000,
         0.068467
        ]
       ],
       "tone": 2,
       "band": []
      },
      {
       "name": "Average-strategy network Π",
       "points": [
        [
         1000000,
         0.152277
        ],
        [
         2000000,
         0.115057
        ],
        [
         5000000,
         0.097789
        ],
        [
         10000000,
         0.114131
        ],
        [
         20000000,
         0.103373
        ]
       ],
       "tone": 1,
       "band": []
      },
      {
       "name": "Current iterate",
       "points": [
        [
         1000000,
         0.197343
        ],
        [
         2000000,
         0.213956
        ],
        [
         5000000,
         0.174846
        ],
        [
         10000000,
         0.163281
        ],
        [
         20000000,
         0.191084
        ]
       ],
       "tone": 4,
       "band": []
      }
     ],
     "sources": [
      "figures/rung4/pot_1-256x4-s16000-lr5e-4.json"
     ],
     "note": "The three strategies of one run (regret targets ÷ pot), graded at the same marks. Both axes are logarithmic."
    },
    {
     "title": "On a fixed reservoir, Π fit by cross-entropy grades 0.109 at 64,000 steps against 0.116 for squared error; the exact average is 0.108",
     "kind": "line",
     "x": {
      "label": "Adam steps in the Π refit",
      "scale": "log",
      "better": null
     },
     "y": {
      "label": "exploitability, chips per hand (lower is better ↓)",
      "scale": "linear",
      "better": "lower"
     },
     "series": [
      {
       "name": "Exact reach-weighted average",
       "points": [
        [
         16000,
         0.10794
        ],
        [
         256000,
         0.10794
        ]
       ],
       "tone": 2,
       "band": []
      },
      {
       "name": "Π, squared error (the run's loss)",
       "points": [
        [
         16000,
         0.136341
        ],
        [
         64000,
         0.116315
        ],
        [
         128000,
         0.115123
        ]
       ],
       "tone": 1,
       "band": []
      },
      {
       "name": "Π, cross-entropy on a softmax output",
       "points": [
        [
         16000,
         0.119319
        ],
        [
         64000,
         0.109262
        ],
        [
         128000,
         0.108764
        ],
        [
         256000,
         0.108612
        ]
       ],
       "tone": 3,
       "band": []
      }
     ],
     "sources": [
      "figures/rung4/pi_sweep/results.json",
      "figures/rung4/sweep_256x4-s16000-lr5e-4.json"
     ],
     "note": "Π refit on the strategy reservoir of the raw-target run at 5M hands. The 16,000-step refits use a constant learning rate of 0.0005, as the run did; longer refits use cosine decay from 0.001. The exact average is one grade, drawn level."
    },
    {
     "title": "Refit by cross-entropy, Π stays within 0.0015 of the exact average from 1M to 5M hands; the squared-error Π ends at 0.136",
     "kind": "line",
     "x": {
      "label": "hands per seat",
      "scale": "log",
      "better": null
     },
     "y": {
      "label": "exploitability, chips per hand (lower is better ↓)",
      "scale": "linear",
      "better": "lower"
     },
     "series": [
      {
       "name": "Exact reach-weighted average",
       "points": [
        [
         1000000,
         0.132636
        ],
        [
         2000000,
         0.115182
        ],
        [
         5000000,
         0.10794
        ]
       ],
       "tone": 2,
       "band": []
      },
      {
       "name": "Π as trained: squared error, 16,000 steps",
       "points": [
        [
         1000000,
         0.161441
        ],
        [
         2000000,
         0.134573
        ],
        [
         5000000,
         0.136341
        ]
       ],
       "tone": 1,
       "band": []
      },
      {
       "name": "Π refit: cross-entropy, 64,000 steps",
       "points": [
        [
         1000000,
         0.133613
        ],
        [
         2000000,
         0.116638
        ],
        [
         5000000,
         0.109262
        ]
       ],
       "tone": 3,
       "band": []
      }
     ],
     "sources": [
      "figures/rung4/pi_sweep/results.json",
      "figures/rung4/sweep_256x4-s16000-lr5e-4.json"
     ],
     "note": "The raw-target run. Each refit uses the strategy reservoir stored at that mark; one seed."
    }
   ],
   "cites": [
    {
     "authors": "Brown, N., Lerer, A., Gross, S. & Sandholm, T.",
     "year": 2019,
     "title": "Deep Counterfactual Regret Minimization",
     "venue": "ICML 2019",
     "arxiv": "1811.00164",
     "url": "",
     "cited_in": "src/drawmaha_solver/deepcfr/fit.py"
    },
    {
     "authors": "Steinberger, E.",
     "year": 2019,
     "title": "Single Deep Counterfactual Regret Minimization",
     "venue": "arXiv preprint",
     "arxiv": "1901.07621",
     "url": "",
     "cited_in": "src/drawmaha_solver/deepcfr/average.py"
    }
   ],
   "headline": "Exact average below Π at all 34 graded marks",
   "stats": [
    {
     "value": "0.068",
     "label": "exact average at 20M hands"
    },
    {
     "value": "0.103",
     "label": "average-strategy network Π, same mark"
    },
    {
     "value": "0.191",
     "label": "current iterate, same mark"
    }
   ],
   "why": [
    "Π adds two errors to the exact average: the reservoir's sampling of the strategy samples and the regression's fit. The sweep fixes the reservoir, so it measures the fit. At the run's own recipe (16,000 steps, constant learning rate) cross-entropy removes 60% of Π's gap to the exact average (0.119 against 0.136); at 64,000 steps with cosine decay it removes 95%, against 71% for squared error on that schedule, and a 1,024-unit cross-entropy refit grades 0.1079, level with the exact average's 0.1079. Squared error charges a miss by its absolute size and cross-entropy by its ratio to the target, and a best response exploits errors at low-probability actions. The mean absolute error to the exact average over all action probabilities is nearly the same for the two fits (0.174 and 0.170); weighted by the player's own reach it falls 49%, from 0.033 to 0.017.",
    "The cross-entropy Π has been graded only as a refit of one run's stored reservoirs (raw regret targets, one seed). The training runs still fit Π by squared error, and in the run to 20M hands that Π does not follow the exact average past 5M hands: 0.098, 0.114, 0.103 against 0.071, 0.068, 0.068 at 5M, 10M, 20M. The exact average as computed here needs a table over every information set. In a game too large to enumerate, Single Deep CFR obtains the same average from the stored advantage networks, and Π is the form that needs one network."
   ],
   "seeds": 1,
   "angle": "deepcfr",
   "from": [
    "convergence"
   ]
  },
  {
   "id": "size-sweep",
   "title": "Width, depth and refit steps",
   "method": "Deep CFR advantage network: width, depth and refit budget",
   "what": "Deep CFR refits its advantage network from scratch every iteration on a reservoir-sampled memory of sampled counterfactual regrets. The network is a ReLU MLP, written depth × width. The sweep trained 5 sizes (3 × 64, 4 × 64, 3 × 128, 4 × 128 and 4 × 256) with a 4,000-step Adam refit at learning rate 1e-3. The refit budget was then varied at 3 × 128 (8,000 steps) and at 4 × 256 (8,000 and 16,000 steps, and 16,000 steps at learning rate 5e-4). Every arm is seed 0 with 10,000 external-sampling MCCFR traversals per seat per iteration, Linear CFR weighting of the regret samples and regret targets in raw chips. Each checkpoint is graded by the exact best-response exploitability of its average strategy, accumulated exactly over every information set with no average-strategy network.",
   "result": "At 1M hands per seat the exact average grades 0.382 at 3 × 64, 0.375 at 4 × 64, 0.243 at 3 × 128, 0.221 at 4 × 128 and 0.152 at 4 × 256. Doubling the width cuts exploitability 36% (3 × 64 to 3 × 128), 41% (4 × 64 to 4 × 128) and 31% (4 × 128 to 4 × 256). A fourth hidden layer cuts 2% at width 64 and 9% at width 128. Doubling the refit to 8,000 steps cuts 24% at 3 × 128 and 12% at 4 × 256, where 16,000 steps reach 0.127 (0.133 at learning rate 5e-4). The 16,000-step run at 5e-4 was continued and flattens: 0.133, 0.115 and 0.108 at 1M, 2M and 5M hands.",
   "status": "SETTLED",
   "date": "2026-10-27",
   "figures": [
    {
     "title": "Doubling the width cuts exploitability 31 to 41% at 1M hands; a fourth layer cuts 2 to 9%",
     "kind": "bars",
     "x": {
      "label": "hidden-layer width",
      "scale": "band",
      "better": null
     },
     "y": {
      "label": "exploitability, chips per hand (lower is better ↓)",
      "scale": "linear",
      "better": "lower"
     },
     "series": [
      {
       "name": "3 hidden layers",
       "points": [
        [
         "64 units",
         0.382391448137715
        ],
        [
         "128 units",
         0.24346309802503582
        ]
       ],
       "tone": 3,
       "band": []
      },
      {
       "name": "4 hidden layers",
       "points": [
        [
         "64 units",
         0.37499895360866986
        ],
        [
         "128 units",
         0.22127338237213706
        ],
        [
         "256 units",
         0.15244316953226617
        ]
       ],
       "tone": 1,
       "band": []
      }
     ],
     "sources": [
      "figures/rung4/sweep.json",
      "figures/rung4/sweep_128x4.json",
      "figures/rung4/sweep_256x4.json"
     ],
     "note": "Exact average at 1M hands per seat, 4,000-step refit at learning rate 1e-3, seed 0. No 3-layer network was trained at width 256."
    },
    {
     "title": "A 16,000-step refit cuts the 4 × 256 grade 13 to 16% at 1M hands, and the run continued to 5M flattens at 0.108",
     "kind": "line",
     "x": {
      "label": "hands per seat",
      "scale": "log",
      "better": null
     },
     "y": {
      "label": "exploitability, chips per hand (lower is better ↓)",
      "scale": "log",
      "better": "lower"
     },
     "series": [
      {
       "name": "4,000 steps, lr 1e-3",
       "points": [
        [
         200000,
         0.29391587149594733
        ],
        [
         500000,
         0.17265715939581044
        ],
        [
         1000000,
         0.15244316953226617
        ]
       ],
       "tone": 1,
       "band": []
      },
      {
       "name": "8,000 steps, lr 1e-3",
       "points": [
        [
         200000,
         0.3300146103290369
        ],
        [
         500000,
         0.16682991342176412
        ],
        [
         1000000,
         0.13410824519372994
        ]
       ],
       "tone": 3,
       "band": []
      },
      {
       "name": "16,000 steps, lr 1e-3",
       "points": [
        [
         100000,
         0.8504550436146967
        ],
        [
         1000000,
         0.12745008084937604
        ],
        [
         2000000,
         0.10356515515611497
        ]
       ],
       "tone": 2,
       "band": []
      },
      {
       "name": "16,000 steps, lr 5e-4",
       "points": [
        [
         100000,
         0.6433313391143642
        ],
        [
         200000,
         0.32996534399837363
        ],
        [
         500000,
         0.1689715152589439
        ],
        [
         1000000,
         0.13263566598115867
        ],
        [
         2000000,
         0.11518245608024391
        ],
        [
         5000000,
         0.10794019398465793
        ]
       ],
       "tone": 4,
       "band": []
      }
     ],
     "sources": [
      "figures/rung4/sweep_256x4.json",
      "figures/rung4/sweep_256x4-s8000.json",
      "figures/rung4/sweep_256x4-s16000.json",
      "figures/rung4/sweep_256x4-s16000-lr5e-4.json"
     ],
     "note": "All four runs are 4 × 256, seed 0, exact average. Only the 16,000-step run at lr 5e-4 was graded past 2M hands."
    }
   ],
   "cites": [
    {
     "authors": "Brown, N., Lerer, A., Gross, S. & Sandholm, T.",
     "year": 2019,
     "title": "Deep Counterfactual Regret Minimization",
     "venue": "ICML 2019",
     "arxiv": "1811.00164",
     "url": "",
     "cited_in": "src/drawmaha_solver/deepcfr/fit.py"
    }
   ],
   "headline": "Width dominates; depth and refit budget are second-order",
   "stats": [
    {
     "value": "0.152",
     "label": "4 × 256 at 1M hands per seat, 4,000-step refit"
    },
    {
     "value": "−36%",
     "label": "from doubling the width, 3 × 64 to 3 × 128"
    },
    {
     "value": "−12%",
     "label": "from doubling the refit to 8,000 steps at 4 × 256"
    }
   ],
   "why": [
    "Width is the setting that moved the grade: each doubling cut 31 to 41%, against at most 9% for a fourth layer. 3 × 64 has 17,543, 3 × 128 has 51,463 and 4 × 256 has 234,247 parameters (counts recorded by the distillation run for the same architecture). The gain from a doubled refit shrinks as the network widens, 24% at 3 × 128 and 12% at 4 × 256, which is what an under-fit small network and a better-fit large one would produce; fit error itself was not measured. Longer refits are worse early: at 200k hands 4 × 256 grades 0.294 with 4,000 steps and 0.330 with 8,000. The runs record this without a tested explanation.",
    "No size or refit budget removed the plateau. From 1M to 5M hands the 16,000-step 4 × 256 run improved 19% on 5 times the hands, and 3 × 128 moved from 0.243 to 0.234 between 1M and 2M. Dividing each regret target by its pot lowers the 4 × 256 plateau from 0.108 to 0.068 (Regret weighting), the level the distillation is read against. Every arm changes capacity and optimisation together under one training procedure, so the sweep cannot say whether the plateau needs a larger network or a different procedure; the distillation experiment separates the two. Each arm is one seed. The two 16,000-step runs, which differ in learning rate, are 0.005 apart at 1M hands, the only available indication of how far two similar runs differ."
   ],
   "seeds": 1,
   "angle": "capacity",
   "from": [
    "convergence"
   ]
  },
  {
   "id": "distill",
   "title": "Distilling the LCFR table",
   "method": "Supervised distillation of the tabular Linear CFR average strategy into the advantage-network architecture",
   "what": "The teacher is the average strategy of tabular Linear CFR after 10,000,000 iterations (100M hands per seat). The advantage-network architecture is fitted to it by supervised learning over all 6,220,050 information sets: cross-entropy between the teacher's action distribution and a softmax over the network's legal-action outputs, with minibatch rows sampled in proportion to the acting player's own reach probability under the teacher times the number of deals the row stands for. The fit was run at 5 sizes from 3 × 64 to 4 × 1024, each with 100,000 Adam steps of 16,384 rows on a cosine schedule from 1e-3. At 4 × 256 the fit was repeated with 25,000 and 400,000 steps, with uniform row sampling, and on a random 50% and 10% of the rows. Every copy is frozen and graded by exact best response over the whole game.",
   "result": "The teacher grades 0.0157. Its 4 × 256 copy grades 0.0389 after 100,000 steps and 0.0331 after 400,000, against 0.0685 for Deep CFR's exact average with the same network (pot-normalised regret targets, 20M hands per seat). Representation therefore accounts for at most 33% of the gap between Deep CFR and the table, and training for at least 67%. The 4 × 512 copy grades 0.0175, within 0.0019 of the teacher, and the 4 × 1024 copy 0.0158.",
   "status": "SETTLED",
   "date": "2026-11-05",
   "figures": [
    {
     "title": "The 4 × 256 copy of the table grades 0.0389, between the teacher's 0.0157 and Deep CFR's 0.0685; at 4 × 512 the copy grades 0.0175",
     "kind": "line",
     "x": {
      "label": "advantage-network parameters",
      "scale": "log",
      "better": null
     },
     "y": {
      "label": "exploitability, chips per hand (lower is better ↓)",
      "scale": "log",
      "better": "lower"
     },
     "series": [
      {
       "name": "distilled copy, 100,000 steps",
       "points": [
        [
         17543,
         0.1841672508215041
        ],
        [
         51463,
         0.10149410625707596
        ],
        [
         234247,
         0.03894176126206649
        ],
        [
         861703,
         0.017542362634112213
        ],
        [
         3296263,
         0.015789998533682646
        ]
       ],
       "tone": 2,
       "band": []
      },
      {
       "name": "LCFR table (teacher)",
       "points": [
        [
         17543,
         0.015684797836808387
        ],
        [
         3296263,
         0.015684797836808387
        ]
       ],
       "tone": 1,
       "band": []
      },
      {
       "name": "Deep CFR exact average, 4 × 256",
       "points": [
        [
         17543,
         0.06846696311352235
        ],
        [
         3296263,
         0.06846696311352235
        ]
       ],
       "tone": 3,
       "band": []
      }
     ],
     "sources": [
      "figures/rung4/distill/results.json"
     ],
     "note": "Copies left to right: 3 × 64, 3 × 128, 4 × 256, 4 × 512 and 4 × 1024 (17,543 to 3,296,263 parameters). Deep CFR was trained to 20M hands per seat only at 4 × 256 (234,247 parameters); its level and the teacher's are drawn across for reference."
    },
    {
     "title": "Longer fits lower the 4 × 256 copy from 0.0560 to 0.0331, and the representational share of the gap from 76% to 33%",
     "kind": "line",
     "x": {
      "label": "Adam steps in the distillation fit",
      "scale": "log",
      "better": null
     },
     "y": {
      "label": "exploitability, chips per hand (lower is better ↓)",
      "scale": "linear",
      "better": "lower"
     },
     "series": [
      {
       "name": "distilled 4 × 256 copy",
       "points": [
        [
         25000,
         0.05595455115003637
        ],
        [
         100000,
         0.03894176126206649
        ],
        [
         400000,
         0.033070345253389054
        ]
       ],
       "tone": 2,
       "band": []
      },
      {
       "name": "LCFR table (teacher)",
       "points": [
        [
         25000,
         0.015684797836808387
        ],
        [
         400000,
         0.015684797836808387
        ]
       ],
       "tone": 1,
       "band": []
      },
      {
       "name": "Deep CFR exact average, 4 × 256",
       "points": [
        [
         25000,
         0.06846696311352235
        ],
        [
         400000,
         0.06846696311352235
        ]
       ],
       "tone": 3,
       "band": []
      }
     ],
     "sources": [
      "figures/rung4/distill/results.json"
     ],
     "note": "Each point is a separate fit with its own cosine schedule, not a checkpoint of one fit. The share is the copy's distance above the teacher over Deep CFR's distance above the teacher."
    },
    {
     "title": "Uniform row sampling raises the 4 × 256 copy's exploitability 2.6×; fitting a random 50% of the information sets raises it 2.7×",
     "kind": "bars",
     "x": {
      "label": "rows the copy was fitted to, and how they were sampled",
      "scale": "band",
      "better": null
     },
     "y": {
      "label": "exploitability, chips per hand (lower is better ↓)",
      "scale": "linear",
      "better": "lower"
     },
     "series": [
      {
       "name": "distilled 4 × 256 copy, 100,000 steps",
       "points": [
        [
         "all rows, by reach",
         0.03894176126206649
        ],
        [
         "all rows, uniform",
         0.09954342312131438
        ],
        [
         "50% of rows, by reach",
         0.10464170462479605
        ],
        [
         "10% of rows, by reach",
         0.3456598665547591
        ]
       ],
       "tone": 2,
       "band": []
      }
     ],
     "sources": [
      "figures/rung4/distill/results.json"
     ],
     "note": "Every copy is graded on the whole game, including the rows a partial fit never saw."
    }
   ],
   "cites": [
    {
     "authors": "Brown, N., Lerer, A., Gross, S. & Sandholm, T.",
     "year": 2019,
     "title": "Deep Counterfactual Regret Minimization",
     "venue": "ICML 2019",
     "arxiv": "1811.00164",
     "url": "",
     "cited_in": "src/drawmaha_solver/deepcfr/fit.py"
    },
    {
     "authors": "Brown, N. & Sandholm, T.",
     "year": 2019,
     "title": "Solving Imperfect-Information Games via Discounted Regret Minimization",
     "venue": "AAAI 2019",
     "arxiv": "1809.04040",
     "url": "",
     "cited_in": "src/drawmaha_solver/minidrawmaha/solver/regret_rules.py"
    }
   ],
   "headline": "Representation accounts for at most 33% of the gap to the table",
   "stats": [
    {
     "value": "0.0157",
     "label": "LCFR teacher, 100M hands per seat"
    },
    {
     "value": "0.0331",
     "label": "its 4 × 256 copy, 400,000 steps"
    },
    {
     "value": "0.0685",
     "label": "Deep CFR exact average, 4 × 256, 20M hands per seat"
    }
   ],
   "why": [
    "Deep CFR's plateau confounds the function class with the procedure that trains it. Distillation removes the procedure: a strategy the copy attains is one the architecture represents, so the copy's exploitability is an upper bound on the lowest the architecture can represent, and the teacher-to-copy gap is an upper bound on the representational part. The bound is loose in two known ways. Cross-entropy matches the teacher's probabilities and does not minimise exploitability, and the 4 × 256 grade was still falling with fit length (44% of the gap at 100,000 steps, 33% at 400,000). The shares read three grades on one axis and are not a decomposition of causes, since exploitability is not additive in a strategy's errors, and the two objects differ in kind: the copy is one network's softmax policy, while Deep CFR's graded average is accumulated exactly over the regret-matched outputs of every iteration's network.",
    "Two ablations at 4 × 256 say where the fit's accuracy matters. Sampling rows uniformly instead of by reach raises the copy's exploitability from 0.0389 to 0.0995 (2.6×): a best response gains at an information set in proportion to how often play arrives there, so the fit's accuracy has to follow reach. A copy fitted to a random 50% of the information sets grades 0.1046, with reach-weighted error 0.0228 on the rows it was fitted to and 0.1185 on the rest, so with this feature encoding the network memorises the table and does not generalise across information sets. Whether the features, the architecture or the teacher's irregularity at rarely visited rows causes that was not separated. Every fit is one seed."
   ],
   "seeds": 1,
   "angle": "capacity",
   "from": [
    "size-sweep"
   ]
  },
  {
   "id": "rules-tabular",
   "title": "CFR, LCFR, CFR+ and DCFR",
   "method": "Vanilla CFR, Linear CFR, CFR+ and DCFR(3/2, 0) regret updates in tabular external-sampling MCCFR",
   "what": "Four regret updates were run in one tabular external-sampling MCCFR solver on mini-drawmaha (6,220,050 information sets): vanilla CFR (R ← R + r), Linear CFR (R ← R + t·r), CFR+ (regret matching+, R ← max(R + r, 0)) and DCFR with α = 3/2, β = 0 (after iteration t, positive cumulative regret is multiplied by t^α/(t^α + 1) and negative by 1/2). Each ran 2,000,000 iterations of 10 traversals per seat, 20M hands per seat, on one seed. The linearly weighted average strategy was graded by exact best response at 8 checkpoints.",
   "result": "At 20M hands Linear CFR's average strategy is exploitable for 0.061 chips per hand and vanilla CFR's for 0.086; CFR+ is at 0.248 and DCFR at 0.250, 2.9 to 4.1× the two rules that keep negative cumulative regret. The gap widens with training: over the last tenfold increase in hands, exploitability falls as hands^−1.01 for Linear CFR, hands^−0.89 for vanilla CFR and hands^−0.59 for CFR+. DCFR stays within 0.7% of CFR+ at all 8 checkpoints. The averaging weight does not explain the order: DCFR's own t² average grades 0.224, and a uniform average is worse than the linear one for vanilla CFR (0.155) and for CFR+ (0.365).",
   "status": "SETTLED",
   "date": "2026-10-07",
   "figures": [
    {
     "title": "Linear CFR reaches 0.061 chips per hand at 20M hands; CFR+ and DCFR end 4.1× higher",
     "kind": "line",
     "x": {
      "label": "hands per seat",
      "scale": "log",
      "better": null
     },
     "y": {
      "label": "exploitability, chips per hand (lower is better ↓)",
      "scale": "log",
      "better": "lower"
     },
     "series": [
      {
       "name": "Linear CFR",
       "points": [
        [
         100000,
         3.0483475
        ],
        [
         200000,
         2.6965285000000003
        ],
        [
         500000,
         1.8762885000000002
        ],
        [
         1000000,
         1.1307744999999998
        ],
        [
         2000000,
         0.6296269999999999
        ],
        [
         5000000,
         0.2640715
        ],
        [
         10000000,
         0.125722
        ],
        [
         20000000,
         0.0613465
        ]
       ],
       "tone": 2,
       "band": []
      },
      {
       "name": "vanilla CFR",
       "points": [
        [
         100000,
         3.020887
        ],
        [
         200000,
         2.6565005
        ],
        [
         500000,
         1.8986169999999998
        ],
        [
         1000000,
         1.144864
        ],
        [
         2000000,
         0.665468
        ],
        [
         5000000,
         0.31321200000000005
        ],
        [
         10000000,
         0.167026
        ],
        [
         20000000,
         0.086128
        ]
       ],
       "tone": 1,
       "band": []
      },
      {
       "name": "CFR+",
       "points": [
        [
         100000,
         3.417605
        ],
        [
         200000,
         3.08031
        ],
        [
         500000,
         2.3336225
        ],
        [
         1000000,
         1.564389
        ],
        [
         2000000,
         0.9775015
        ],
        [
         5000000,
         0.552785
        ],
        [
         10000000,
         0.3685085
        ],
        [
         20000000,
         0.24849849999999998
        ]
       ],
       "tone": 3,
       "band": []
      },
      {
       "name": "DCFR",
       "points": [
        [
         100000,
         3.4416919999999998
        ],
        [
         200000,
         3.101262
        ],
        [
         500000,
         2.3390145
        ],
        [
         1000000,
         1.559836
        ],
        [
         2000000,
         0.9806455000000001
        ],
        [
         5000000,
         0.5525395
        ],
        [
         10000000,
         0.36987349999999997
        ],
        [
         20000000,
         0.24969799999999998
        ]
       ],
       "tone": 4,
       "band": []
      }
     ],
     "sources": [
      "figures/rung3/grades.json"
     ],
     "note": "Linearly weighted average strategy of each rule, graded by exact best response; one seed. The CFR+ and DCFR lines coincide."
    },
    {
     "title": "DCFR's exploitability is within 0.7% of CFR+'s at all 8 checkpoints",
     "kind": "bars",
     "x": {
      "label": "hands per seat",
      "scale": "band",
      "better": null
     },
     "y": {
      "label": "|DCFR − CFR+| ÷ CFR+, percent",
      "scale": "linear",
      "better": null
     },
     "series": [
      {
       "name": "DCFR against CFR+",
       "points": [
        [
         "100k",
         0.7047918059576735
        ],
        [
         "200k",
         0.6801912794491562
        ],
        [
         "500k",
         0.23105707971190984
        ],
        [
         "1M",
         0.2910401441073818
        ],
        [
         "2M",
         0.32163633508491146
        ],
        [
         "5M",
         0.044411480051016146
        ],
        [
         "10M",
         0.37041208004698656
        ],
        [
         "20M",
         0.4826990907389752
        ]
       ],
       "tone": 1,
       "band": []
      }
     ],
     "sources": [
      "figures/rung3/grades.json"
     ],
     "note": "Absolute difference of the two linear-average grades at equal hands, as a share of CFR+'s."
    },
    {
     "title": "At 20M hands DCFR's own t² average grades 0.224, still 3.7× Linear CFR's 0.061",
     "kind": "bars",
     "x": {
      "label": "regret update, averaging weight",
      "scale": "band",
      "better": null
     },
     "y": {
      "label": "exploitability, chips per hand (lower is better ↓)",
      "scale": "linear",
      "better": "lower"
     },
     "series": [
      {
       "name": "average strategy at 20M hands",
       "points": [
        [
         "Linear CFR, t",
         0.0613465
        ],
        [
         "vanilla CFR, t",
         0.086128
        ],
        [
         "vanilla CFR, uniform",
         0.1554565
        ],
        [
         "DCFR, t²",
         0.223964
        ],
        [
         "CFR+, t",
         0.24849849999999998
        ],
        [
         "DCFR, t",
         0.24969799999999998
        ],
        [
         "CFR+, uniform",
         0.3648455
        ]
       ],
       "tone": 1,
       "band": []
      }
     ],
     "sources": [
      "figures/rung3/grades.json"
     ],
     "note": "Every averaging weight graded at the last checkpoint: iteration t weighted by 1 (uniform), t or t²."
    }
   ],
   "cites": [
    {
     "authors": "Brown, N. & Sandholm, T.",
     "year": 2019,
     "title": "Solving Imperfect-Information Games via Discounted Regret Minimization",
     "venue": "AAAI 2019",
     "arxiv": "1809.04040",
     "url": "",
     "cited_in": "src/drawmaha_solver/minidrawmaha/solver/regret_rules.py"
    }
   ],
   "headline": "Linear CFR lowest; CFR+ and DCFR 4× higher",
   "stats": [
    {
     "value": "0.061",
     "label": "Linear CFR at 20M hands, chips per hand"
    },
    {
     "value": "4.1×",
     "label": "CFR+ relative to Linear CFR at 20M hands"
    },
    {
     "value": "0.7%",
     "label": "largest gap between DCFR and CFR+ over 8 checkpoints"
    }
   ],
   "why": [
    "DCFR's discount is indexed by the solver's global iteration, and external sampling updates an information set only on the iterations whose sampled hands reach it: one iteration draws 10 hands per seat among 6,220,050 information sets. An information set idle for g iterations has its negative cumulative regret multiplied by 2^−g, which is exactly zero in float64 from g = 1,075, the state regret matching+ reaches by clipping. The positive factor t^α/(t^α + 1) exceeds 0.99 from iteration 22, 220 hands per seat into training, before most information sets have received a first sample. With rare visits DCFR(α, β) therefore behaves as its limit α → ∞, β → −∞, which Brown and Sandholm identify with CFR+, and both runs were graded on the same linear average. Linear CFR's weight t applies to both signs and has no time scale, so idle iterations change nothing.",
    "Why clipping negative regret costs a factor of 4 under sampling was not isolated. The hypothesis in the repository's notes, untested, is that a clipped total discards the evidence that an action is bad, so a single noisy positive sample returns it to the strategy. One seed per rule: Linear CFR's margin over vanilla CFR (0.061 against 0.086) is not established."
   ],
   "seeds": 1,
   "angle": "regret",
   "from": [
    "root"
   ]
  },
  {
   "id": "rules-deep",
   "title": "DCFR and CFR+ in Deep CFR",
   "method": "Per-sample DCFR and CFR+ weights on Deep CFR's advantage-network regret targets",
   "what": "Deep CFR keeps no cumulative regret: each iteration the advantage network is refit from scratch to the regret samples in a reservoir, and regret matching reads the network's outputs. DCFR and CFR+ were therefore applied per sample. At iteration T a stored sample from iteration s is multiplied by the weight the rule would have given it, selected by that sample's own sign: for DCFR (α = 3/2, β = 0) a positive sample by ∏ k^α/(k^α + 1) over k = s … T − 1 and a negative one by 2^−(T − s); for CFR+, the limit DCFR(∞, −∞), positive samples keep weight 1 and negative ones count only at s = T. The two runs and their linearly weighted control (weight t in the loss) share a 4 × 256 network, 4,000 Adam steps per refit, 10,000 traversals per seat per iteration and seed 0.",
   "result": "At 500k hands per seat the exact average strategy is exploitable for 0.173 chips per hand under linear weighting, 2.870 under per-sample DCFR and 3.092 under per-sample CFR+: 17× and 18× worse. Both worsen with training (DCFR: 1.51 → 2.23 → 2.87 at 100k, 200k, 500k hands) toward uniform random play at 4.84. By iteration 50 the DCFR weights keep at most 4.1% of a seat's negative regret mass and at least 82% of its positive mass (CFR+: 2.1% and 100%), and 31% of the (information set, action) cells whose linearly weighted regret is negative have a positive rescaled sum, up from 8% at iteration 10.",
   "status": "NEGATIVE",
   "date": "2026-10-25",
   "figures": [
    {
     "title": "Per-sample DCFR and CFR+ are 17× and 18× more exploitable than linear weighting at 500k hands, and rising",
     "kind": "line",
     "x": {
      "label": "hands per seat",
      "scale": "log",
      "better": null
     },
     "y": {
      "label": "exploitability, chips per hand (lower is better ↓)",
      "scale": "log",
      "better": "lower"
     },
     "series": [
      {
       "name": "linear weighting (t in the loss)",
       "points": [
        [
         200000,
         0.29391587149594733
        ],
        [
         500000,
         0.17265715939581044
        ],
        [
         1000000,
         0.15244316953226617
        ]
       ],
       "tone": 1,
       "band": []
      },
      {
       "name": "DCFR, per sample",
       "points": [
        [
         100000,
         1.514841062199971
        ],
        [
         200000,
         2.2266281837104143
        ],
        [
         500000,
         2.870114446255985
        ]
       ],
       "tone": 2,
       "band": []
      },
      {
       "name": "CFR+, per sample",
       "points": [
        [
         100000,
         2.539266383481624
        ],
        [
         200000,
         2.8577133318957992
        ],
        [
         500000,
         3.091934670506364
        ]
       ],
       "tone": 3,
       "band": []
      },
      {
       "name": "uniform random play",
       "points": [
        [
         100000,
         4.842406076055198
        ],
        [
         200000,
         4.842406076055198
        ],
        [
         500000,
         4.842406076055198
        ],
        [
         1000000,
         4.842406076055198
        ]
       ],
       "tone": 4,
       "band": []
      }
     ],
     "sources": [
      "figures/rung4/rule_dcfr-256x4.json",
      "figures/rung4/rule_cfrplus-256x4.json",
      "figures/rung4/sweep_256x4.json",
      "figures/rung3/grades.json"
     ],
     "note": "Exact average strategy of a 4 × 256 advantage network, 4,000 Adam steps per refit; one seed per line."
    },
    {
     "title": "By iteration 50, 31% (DCFR) and 33% (CFR+) of the negative-regret cells are fitted as positive",
     "kind": "line",
     "x": {
      "label": "hands per seat",
      "scale": "log",
      "better": null
     },
     "y": {
      "label": "negative-regret cells with a positive rescaled sum, percent (lower is better ↓)",
      "scale": "linear",
      "better": "lower"
     },
     "series": [
      {
       "name": "DCFR, per sample",
       "points": [
        [
         100000,
         8.12113915094179
        ],
        [
         200000,
         15.68798038803844
        ],
        [
         500000,
         31.310283479050277
        ]
       ],
       "tone": 2,
       "band": []
      },
      {
       "name": "CFR+, per sample",
       "points": [
        [
         100000,
         11.074608220372161
        ],
        [
         200000,
         18.112826801856333
        ],
        [
         500000,
         33.17787196424313
        ]
       ],
       "tone": 3,
       "band": []
      }
     ],
     "sources": [
      "figures/rung4/rule_sign_flips.json"
     ],
     "note": "A cell is one (information set, action) pair of the advantage memory whose linearly weighted regret sum is negative; both seats' cells pooled."
    },
    {
     "title": "The per-sample weights keep 4.1% (DCFR) and 2.1% (CFR+) of the negative regret mass by iteration 50",
     "kind": "line",
     "x": {
      "label": "hands per seat",
      "scale": "log",
      "better": null
     },
     "y": {
      "label": "negative regret mass kept after rescaling, percent",
      "scale": "log",
      "better": null
     },
     "series": [
      {
       "name": "DCFR, per sample",
       "points": [
        [
         100000,
         21.553003344330243
        ],
        [
         200000,
         10.799745595298413
        ],
        [
         500000,
         4.067543147564753
        ]
       ],
       "tone": 2,
       "band": []
      },
      {
       "name": "CFR+, per sample",
       "points": [
        [
         100000,
         9.98180860629514
        ],
        [
         200000,
         5.002722507410992
        ],
        [
         500000,
         2.0588758291800566
        ]
       ],
       "tone": 3,
       "band": []
      }
     ],
     "sources": [
      "figures/rung4/rule_sign_flips.json"
     ],
     "note": "Seat 0's advantage memory; seat 1's shares are within 2.1 percentage points. Positive mass kept at iteration 50: 82% under DCFR, 100% under CFR+."
    }
   ],
   "cites": [
    {
     "authors": "Brown, N. & Sandholm, T.",
     "year": 2019,
     "title": "Solving Imperfect-Information Games via Discounted Regret Minimization",
     "venue": "AAAI 2019",
     "arxiv": "1809.04040",
     "url": "",
     "cited_in": "src/drawmaha_solver/deepcfr/train.py"
    },
    {
     "authors": "Brown, N., Lerer, A., Gross, S. & Sandholm, T.",
     "year": 2019,
     "title": "Deep Counterfactual Regret Minimization",
     "venue": "ICML 2019",
     "arxiv": "1811.00164",
     "url": "",
     "cited_in": "src/drawmaha_solver/deepcfr/fit.py"
    }
   ],
   "headline": "Per-sample DCFR and CFR+ 17× and 18× higher than linear weighting at 500k hands",
   "stats": [
    {
     "value": "17×",
     "label": "per-sample DCFR against linear weighting at 500k hands"
    },
    {
     "value": "4.1%",
     "label": "negative regret mass DCFR's weights keep at iteration 50"
    },
    {
     "value": "31%",
     "label": "negative-regret cells fitted as positive at iteration 50"
    }
   ],
   "why": [
    "Tabular DCFR and CFR+ test the sign of a cumulative regret. Deep CFR stores none, so the per-sample form tests each sample's sign, and a sample's sign is not its cell's: an action whose expected regret is negative still draws positive samples on favourable deals. Discounting its negative samples and keeping its positive ones biases the fitted mean upward, and regret matching plays every action whose fitted regret is positive. The share of sign-reversed cells grows with each iteration, as the exploitability does. Linear weighting has no such bias because the weight t ignores the sample's sign, which makes it exactly a sample weight in the regression.",
    "The result is about the per-sample approximation. A faithful DCFR or CFR+ needs a cumulative regret to test, which Deep CFR would have to learn or store per cell. No ablation isolates the sign reversals as the only cause of the rising exploitability, and each arm is one seed."
   ],
   "seeds": 1,
   "angle": "regret",
   "from": [
    "rules-tabular"
   ]
  },
  {
   "id": "pot-targets",
   "title": "Pot-normalised regret targets",
   "method": "Deep CFR advantage regression on regret targets divided by pot^k, k ∈ {0, 1/2, 1}",
   "what": "Deep CFR's advantage network regresses sampled counterfactual regrets under a squared-error loss weighted by the iteration t. Before each refit every regret sample was divided by pot^k, the pot being the chips in the middle at the decision the sample was drawn at: k = 0 (raw chips), k = 1/2 (√pot) and k = 1 (pot). The network's outputs go to regret matching without being multiplied back. Three runs differ only in k: a 4 × 256 network, 16,000 Adam steps per refit at learning rate 0.0005, gradient norm clipped at 1, 10,000 traversals per seat per iteration, seed 0. A fourth run, k = 0 at learning rate 0.001, shows how far a different fit setting moves the same grade.",
   "result": "At 2M hands per seat the exact average strategy is exploitable for 0.115 chips per hand on raw targets, 0.086 with ÷ √pot and 0.084 with ÷ pot: 25% and 27% lower. At 1M hands the reductions are 19% and 14%, and at 100k hands the order is reversed (k = 1/2: 0.879, k = 0: 0.643). The two divisors are not separated: √pot is lower by 6% at 1M hands and pot by 2% at 2M. Run on to 20M hands, k = 1 stops improving at 0.068 (0.0679 at 10M, 0.0685 at 20M). The k = 0 run was stopped at 5M hands at 0.108, 6% below its 2M grade, where k = 1 is at 0.071, 34% lower. Doubling the learning rate on raw targets gives 0.104 at 2M hands, 10% below the control.",
   "status": "WIN",
   "date": "2026-11-02",
   "figures": [
    {
     "title": "Dividing regret targets by √pot or pot cuts exploitability 25% and 27% at 2M hands",
     "kind": "line",
     "x": {
      "label": "hands per seat",
      "scale": "log",
      "better": null
     },
     "y": {
      "label": "exploitability, chips per hand (lower is better ↓)",
      "scale": "log",
      "better": "lower"
     },
     "series": [
      {
       "name": "k = 0, raw chips",
       "points": [
        [
         100000,
         0.6433313391143642
        ],
        [
         200000,
         0.32996534399837363
        ],
        [
         500000,
         0.1689715152589439
        ],
        [
         1000000,
         0.13263566598115867
        ],
        [
         2000000,
         0.11518245608024391
        ]
       ],
       "tone": 1,
       "band": []
      },
      {
       "name": "k = 1, ÷ pot",
       "points": [
        [
         1000000,
         0.11430134293237773
        ],
        [
         2000000,
         0.08410113120064683
        ]
       ],
       "tone": 2,
       "band": []
      },
      {
       "name": "k = 0 at learning rate 0.001",
       "points": [
        [
         100000,
         0.8504550436146967
        ],
        [
         1000000,
         0.12745008084937604
        ],
        [
         2000000,
         0.10356515515611497
        ]
       ],
       "tone": 3,
       "band": []
      },
      {
       "name": "k = 1/2, ÷ √pot",
       "points": [
        [
         100000,
         0.8789584517648137
        ],
        [
         1000000,
         0.10766176493349805
        ],
        [
         2000000,
         0.08591359915074376
        ]
       ],
       "tone": 4,
       "band": []
      }
     ],
     "sources": [
      "figures/rung4/sweep_256x4-s16000-lr5e-4.json",
      "figures/rung4/pot_0.5-256x4-s16000-lr5e-4.json",
      "figures/rung4/pot_1-256x4-s16000-lr5e-4.json",
      "figures/rung4/sweep_256x4-s16000.json"
     ],
     "note": "Exact average strategy; one seed per line; learning rate 0.0005 unless named. The k = 1 run has no graded mark before 1M hands."
    },
    {
     "title": "With ÷ pot the plateau is 0.068 from 10M hands; raw targets end at 0.108 at 5M",
     "kind": "line",
     "x": {
      "label": "hands per seat",
      "scale": "log",
      "better": null
     },
     "y": {
      "label": "exploitability, chips per hand (lower is better ↓)",
      "scale": "linear",
      "better": "lower"
     },
     "series": [
      {
       "name": "k = 0, raw chips",
       "points": [
        [
         1000000,
         0.13263566598115867
        ],
        [
         2000000,
         0.11518245608024391
        ],
        [
         5000000,
         0.10794019398465793
        ]
       ],
       "tone": 1,
       "band": []
      },
      {
       "name": "k = 1, ÷ pot",
       "points": [
        [
         1000000,
         0.11430134293237773
        ],
        [
         2000000,
         0.08410113120064683
        ],
        [
         5000000,
         0.07085751332065443
        ],
        [
         10000000,
         0.06794094806968877
        ],
        [
         20000000,
         0.06846696311352235
        ]
       ],
       "tone": 2,
       "band": []
      }
     ],
     "sources": [
      "figures/rung4/sweep_256x4-s16000-lr5e-4.json",
      "figures/rung4/pot_1-256x4-s16000-lr5e-4.json"
     ],
     "note": "The two runs continued past 2M hands, on a linear exploitability axis. The k = 0 run was stopped at 5M hands and the k = 1/2 run at 2M."
    }
   ],
   "cites": [
    {
     "authors": "Brown, N., Lerer, A., Gross, S. & Sandholm, T.",
     "year": 2019,
     "title": "Deep Counterfactual Regret Minimization",
     "venue": "ICML 2019",
     "arxiv": "1811.00164",
     "url": "",
     "cited_in": "src/drawmaha_solver/deepcfr/fit.py"
    }
   ],
   "headline": "25 to 27% lower at 2M hands, one seed per arm",
   "stats": [
    {
     "value": "−25%",
     "label": "k = 1/2 against raw targets at 2M hands"
    },
    {
     "value": "−27%",
     "label": "k = 1 against raw targets at 2M hands"
    },
    {
     "value": "0.068",
     "label": "k = 1 at 20M hands; raw targets end at 0.108 at 5M"
    }
   ],
   "why": [
    "The divisor does not change the algorithm. The pot at a decision is fixed by the betting history, which is part of the information set, so every sample at an information set I is divided by one positive constant and the regression target becomes E[r | I] / pot(I)^k. Regret matching normalises the positive part of a row (argmax when none is positive), so the scaled regrets give the same strategy as the raw ones. What changes is where the squared-error loss spends the network's capacity. A regret is a difference of chip payoffs and grows with the pot, so a relative error ε at I costs about (ε · pot(I))² per sample and raw targets weight I by visit frequency × pot²: the 52-chip all-in pot counts 676× the 2-chip ante pot at equal frequency. Dividing by pot^k leaves pot^(2 − 2k): 26× at k = 1/2, a weight proportional to the chips an error there costs (a heuristic), and equal weight on relative error at every pot size at k = 1.",
    "One committed measurement is consistent with this: on raw targets at 5M hands, round 1 and the draw (28,130 of the 6,220,050 information sets, the decisions a hand makes at its smallest pots) account for 0.057 of the network's 0.108 chips per hand, against 0.017 of the LCFR table's 0.061 at 20M hands, while round 2 is nearly level (0.051 against 0.044). The same decomposition of a pot-normalised run is not in the repository. Also not established: that regret magnitude scales with the pot is the code's premise, unmeasured; each arm is one seed; and the gradient-norm clip is not invariant to target scale while Adam's step is, so dividing targets by up to 52 changes how often the clip binds. A raw-target run with a looser clip would separate the two effects and has not been run, and neither divisor has been run at learning rate 0.001."
   ],
   "seeds": 1,
   "angle": "regret",
   "from": [
    "size-sweep"
   ]
  },
  {
   "id": "rtcfr",
   "title": "RTCFR+ reward transformation",
   "method": "RTCFR+ reward transformation (Meng et al. 2023, Eq. 7–8) in tabular external-sampling MCCFR, over CFR+ and Linear CFR regret updates",
   "what": "RTCFR+ adds μ·(x − r) to each player's loss, where x(I, a) is the player's own reach probability of the sequence (I, a) and r the same under a reference strategy. The perturbed game has a unique equilibrium to which CFR+'s current strategy converges, and resetting the reference to the current strategy moves that equilibrium toward a Nash equilibrium of the original game. Here the term (named friction in the code) is subtracted from the traverser's action values inside tabular external-sampling MCCFR, the reference starts uniform and is reset every 10,000 hands per seat, and cumulative regret is kept across resets. Runs: μ = 0 and 10 to 1M hands, μ = 1 and 100 to 500k, μ = 0.1 to 50k, over CFR+ and Linear CFR with 10 traversals per seat per iteration and CFR+ with 100. The current strategy and the linearly weighted average were both graded by exact best response; one seed per run.",
   "result": "At 1M hands the current strategy at μ = 10 is 1.9 to 3.7% less exploitable than its μ = 0 control in all 3 pairs of runs (CFR+, 10 traversals per iteration: 1.074 → 1.043; CFR+, 100 traversals per iteration: 1.091 → 1.051; Linear CFR, 10 traversals per iteration: 0.768 → 0.753), after being 5 to 11% more exploitable at 50k hands. The linear average moves by at most 0.8% for CFR+ and is 7% worse for Linear CFR. μ = 100 raises the current strategy's exploitability by 22% (CFR+) and 56% (Linear CFR) at 500k hands, and μ = 0.1 and 1 stay within 0.8% of the control wherever they were graded. Without the transformation the current strategy is already less exploitable than the linear average at every graded mark, by 31% (CFR+) and 32% (Linear CFR) at 1M hands; the same order holds at all 49 graded marks of every run.",
   "status": "NULL",
   "date": "2026-11-09",
   "figures": [
    {
     "title": "At μ = 10 the current strategy is 5 to 11% more exploitable than its control at 50k hands and 1.9 to 3.7% less at 1M",
     "kind": "line",
     "x": {
      "label": "hands per seat",
      "scale": "log",
      "better": null
     },
     "y": {
      "label": "current strategy's exploitability ÷ its μ = 0 control (lower is better ↓)",
      "scale": "linear",
      "better": "lower"
     },
     "series": [
      {
       "name": "μ = 0 control",
       "points": [
        [
         50000,
         1.0
        ],
        [
         100000,
         1.0
        ],
        [
         250000,
         1.0
        ],
        [
         500000,
         1.0
        ],
        [
         1000000,
         1.0
        ]
       ],
       "tone": 1,
       "band": []
      },
      {
       "name": "CFR+, 10 traversals",
       "points": [
        [
         50000,
         1.0476030246729817
        ],
        [
         100000,
         1.0248033804189804
        ],
        [
         250000,
         1.0117660468420053
        ],
        [
         500000,
         0.9881892598323235
        ],
        [
         1000000,
         0.9715892506558549
        ]
       ],
       "tone": 2,
       "band": []
      },
      {
       "name": "Linear CFR, 10 traversals",
       "points": [
        [
         50000,
         1.1146468160888934
        ],
        [
         100000,
         1.079902448796324
        ],
        [
         250000,
         1.060879041273922
        ],
        [
         500000,
         1.0910312430182485
        ],
        [
         1000000,
         0.9805299653210164
        ]
       ],
       "tone": 3,
       "band": []
      },
      {
       "name": "CFR+, 100 traversals",
       "points": [
        [
         50000,
         1.0494385352914042
        ],
        [
         100000,
         1.0176185499635713
        ],
        [
         250000,
         0.999696994083897
        ],
        [
         500000,
         1.0043531517349593
        ],
        [
         1000000,
         0.9630120175615128
        ]
       ],
       "tone": 4,
       "band": []
      }
     ],
     "sources": [
      "figures/rung3/friction_mini.jsonl"
     ],
     "note": "Each line is one μ = 10 run divided by the μ = 0 run of the same regret update and the same traversals per seat per iteration; one seed each."
    },
    {
     "title": "CFR+'s current strategy is below its linear average at every mark: 31% lower at 1M hands without the transformation, 33% with μ = 10",
     "kind": "line",
     "x": {
      "label": "hands per seat",
      "scale": "log",
      "better": null
     },
     "y": {
      "label": "exploitability, chips per hand (lower is better ↓)",
      "scale": "log",
      "better": "lower"
     },
     "series": [
      {
       "name": "current strategy, μ = 0",
       "points": [
        [
         50000,
         3.5517268959295873
        ],
        [
         100000,
         3.2509838120613503
        ],
        [
         250000,
         2.5997235419862417
        ],
        [
         500000,
         1.8008132370632826
        ],
        [
         1000000,
         1.0736841309465013
        ]
       ],
       "tone": 1,
       "band": []
      },
      {
       "name": "current strategy, μ = 10",
       "points": [
        [
         50000,
         3.7207998389882166
        ],
        [
         100000,
         3.3316192002878555
        ],
        [
         250000,
         2.6303120109575158
        ],
        [
         500000,
         1.7795442998298157
        ],
        [
         1000000,
         1.043179960227394
        ]
       ],
       "tone": 2,
       "band": []
      },
      {
       "name": "linear average, μ = 0",
       "points": [
        [
         50000,
         3.7356591304923175
        ],
        [
         100000,
         3.417605395721135
        ],
        [
         250000,
         2.9387484921647653
        ],
        [
         500000,
         2.333622478692331
        ],
        [
         1000000,
         1.5643887958807077
        ]
       ],
       "tone": 3,
       "band": []
      },
      {
       "name": "linear average, μ = 10",
       "points": [
        [
         50000,
         3.9205683871690127
        ],
        [
         100000,
         3.5577799505608265
        ],
        [
         250000,
         3.002654376742573
        ],
        [
         500000,
         2.348595071065766
        ],
        [
         1000000,
         1.5518714019797173
        ]
       ],
       "tone": 4,
       "band": []
      }
     ],
     "sources": [
      "figures/rung3/friction_mini.jsonl"
     ],
     "note": "CFR+ with 10 traversals per seat per iteration; both strategies of each run graded by exact best response."
    },
    {
     "title": "μ = 100 raises the current strategy's exploitability 22% under CFR+ and 56% under Linear CFR at 500k hands",
     "kind": "bars",
     "x": {
      "label": "transformation strength μ",
      "scale": "band",
      "better": null
     },
     "y": {
      "label": "exploitability, chips per hand (lower is better ↓)",
      "scale": "linear",
      "better": "lower"
     },
     "series": [
      {
       "name": "CFR+",
       "points": [
        [
         "μ = 0",
         1.8008132370632826
        ],
        [
         "μ = 1",
         1.7892240350990598
        ],
        [
         "μ = 10",
         1.7795442998298157
        ],
        [
         "μ = 100",
         2.2050062895255187
        ]
       ],
       "tone": 2,
       "band": []
      },
      {
       "name": "Linear CFR",
       "points": [
        [
         "μ = 0",
         1.386015778439032
        ],
        [
         "μ = 1",
         1.389492853859736
        ],
        [
         "μ = 10",
         1.5121865175932423
        ],
        [
         "μ = 100",
         2.157896653195825
        ]
       ],
       "tone": 3,
       "band": []
      }
     ],
     "sources": [
      "figures/rung3/friction_mini.jsonl"
     ],
     "note": "Current strategy at 500k hands per seat, 10 traversals per seat per iteration."
    }
   ],
   "cites": [
    {
     "authors": "Meng, L., Zhang, Y., Ge, Z., Yang, S., Ding, T., Li, W., Yang, T., An, B. & Gao, Y.",
     "year": 2023,
     "title": "Efficient Last-iterate Convergence Algorithms in Solving Games",
     "venue": "arXiv preprint",
     "arxiv": "2308.11256",
     "url": "",
     "cited_in": "src/drawmaha_solver/minidrawmaha/solver/friction.py"
    }
   ],
   "headline": "Current strategy 2 to 4% lower at 1M hands, one seed; linear average no better",
   "stats": [
    {
     "value": "−3.7 to −1.9%",
     "label": "current strategy at μ = 10 against its control, 1M hands"
    },
    {
     "value": "+5 to +11%",
     "label": "the same at 50k hands"
    },
    {
     "value": "−31%",
     "label": "CFR+'s current strategy against its linear average at 1M hands, μ = 0"
    }
   ],
   "why": [
    "The transformation exists to make the current strategy converge where unperturbed CFR guarantees it only for the average. Its price is bias: each perturbed equilibrium is pulled toward the reference, which starts uniform, and the bias dominates early and at large μ (μ = 100 throughout, μ = 10 at 50k hands). In these runs there was little for it to repair, since the unperturbed current strategy is below its own linear average at every mark. One departure from the paper bears on μ: under external sampling the payoff accumulated at an information set I carries the opponent and chance reach π_−i(I) in expectation, and the term is added undivided on each visit, so its effective strength at I is μ·π_−i(I) where the paper applies μ at every information set.",
    "A difference of 2 to 4% rests on one seed per run, and no committed replicate measures seed variance for this solver, so the sign of the effect is not established. The runs also stop at 1M hands, where the tabular comparison of regret updates ran to 20M; the regime the method is designed for, a current strategy that no longer improves on the average, does not occur within 1M hands."
   ],
   "seeds": 1,
   "angle": "regret",
   "from": [
    "rules-tabular"
   ]
  },
  {
   "id": "targeted",
   "title": "Exploitability-targeted sampling",
   "method": "Importance-weighted range play-outs at high-exploitability information sets, added to external-sampling MCCFR",
   "what": "After each iteration's external-sampling traversals (K = 10,000 hands per seat), 500 information sets per seat each receive one extra sampled play-out against the opponent's whole range: the self-public chance sampling of Johanson et al., applied at one information set. The sample is stored at weight K × the information set's arrival probability and the traversals' own samples there at weight 0, so the expected accumulated regret equals plain sampling's. Every 25 iterations the targets are ranked again by the average strategy's one-step best-response gain times the sampling noise per reached information set, over three groupings: single information sets, betting lines, and betting line × hand class. A fourth arm keeps betting lines to round 2, and a control draws its 500 by arrival probability alone. Every arm shares 3 seeds and trains a Linear CFR table in place of the advantage network, so only the sampling differs.",
   "result": "No arm lowered exploitability at 2M hands by more than 1.2%. The best, ranking single information sets, ended at 0.616 against plain sampling's 0.624, lower in 3 of 3 seeds; the control ended at 0.621. At equal training time the best arm reads 2.21 where plain sampling reads 0.62: the play-outs and their ranking took 83% of wall time, and an iteration took 5.1× as long. At the information sets the betting-line arm targeted, the variance of the regret estimate fell 3.3× in round 1, 2.0× at the draw and 2,700× in round 2, and no betting round's exploitability moved by more than 2.1% under any arm.",
   "status": "NULL",
   "date": "2026-12-06",
   "figures": [
    {
     "title": "Every targeting arm ends within 1.2% of plain sampling at 2M hands",
     "kind": "bars",
     "x": {
      "label": "what the extra play-outs are ranked by",
      "scale": "band",
      "better": null
     },
     "y": {
      "label": "exploitability, chips per hand (lower is better ↓)",
      "scale": "linear",
      "better": "lower"
     },
     "series": [
      {
       "name": "plain sampling, same seeds",
       "points": [
        [
         "control",
         0.6235722079937184
        ],
        [
         "information set",
         0.6235722079937184
        ],
        [
         "betting line",
         0.6235722079937184
        ],
        [
         "line × hand class",
         0.6235722079937184
        ],
        [
         "line, round 2 only",
         0.6235722079937184
        ]
       ],
       "tone": 1,
       "band": []
      },
      {
       "name": "with extra play-outs",
       "points": [
        [
         "control",
         0.6205098359912881
        ],
        [
         "information set",
         0.6159015404553624
        ],
        [
         "betting line",
         0.6181056978290708
        ],
        [
         "line × hand class",
         0.6210043434802418
        ],
        [
         "line, round 2 only",
         0.6218876237595321
        ]
       ],
       "tone": 2,
       "band": []
      }
     ],
     "sources": [
      "figures/rung4/targeting/table-none-s0.json",
      "figures/rung4/targeting/table-none-s1.json",
      "figures/rung4/targeting/table-none-s2.json",
      "figures/rung4/targeting/table-random-s0.json",
      "figures/rung4/targeting/table-random-s1.json",
      "figures/rung4/targeting/table-random-s2.json",
      "figures/rung4/targeting/table-infoset-s0.json",
      "figures/rung4/targeting/table-infoset-s1.json",
      "figures/rung4/targeting/table-infoset-s2.json",
      "figures/rung4/targeting/table-line-s0.json",
      "figures/rung4/targeting/table-line-s1.json",
      "figures/rung4/targeting/table-line-s2.json",
      "figures/rung4/targeting/table-line_class-s0.json",
      "figures/rung4/targeting/table-line_class-s1.json",
      "figures/rung4/targeting/table-line_class-s2.json",
      "figures/rung4/targeting/table-line_r2-s0.json",
      "figures/rung4/targeting/table-line_r2-s1.json",
      "figures/rung4/targeting/table-line_r2-s2.json"
     ],
     "note": "Mean of 3 seeds at 2M hands per seat. The control draws its information sets by arrival probability, with no ranking."
    },
    {
     "title": "At the targeted information sets the variance of the regret estimate fell 3.3× in round 1, 2.0× at the draw and 2,700× in round 2",
     "kind": "bars",
     "x": {
      "label": "betting round of the targeted information sets",
      "scale": "band",
      "better": null
     },
     "y": {
      "label": "variance of plain sampling's regret estimate ÷ the play-out's (higher is better ↑)",
      "scale": "log",
      "better": "higher"
     },
     "series": [
      {
       "name": "betting line",
       "points": [
        [
         "round 1",
         3.3116040313757433
        ],
        [
         "draw",
         2.001654984551786
        ],
        [
         "round 2",
         2732.6732823286407
        ]
       ],
       "tone": 2,
       "band": []
      },
      {
       "name": "line × hand class",
       "points": [
        [
         "round 1",
         3.3407732202321854
        ],
        [
         "draw",
         2.519480205779669
        ],
        [
         "round 2",
         7806.762489135364
        ]
       ],
       "tone": 3,
       "band": []
      },
      {
       "name": "control",
       "points": [
        [
         "round 1",
         4.493538744308594
        ],
        [
         "draw",
         3.8900926041007633
        ],
        [
         "round 2",
         3963.613547591716
        ]
       ],
       "tone": 4,
       "band": []
      }
     ],
     "sources": [
      "figures/rung4/targeting/variance-table-line-s0.json",
      "figures/rung4/targeting/variance-table-line_class-s0.json",
      "figures/rung4/targeting/variance-table-random-s0.json"
     ],
     "note": "Inverse of the median of σ_b² ÷ (σ_w² ÷ K·p) at 2M hands on one seed: σ_b² is the variance of one play-out against the opponent's range, σ_w² of one traversal sample, K·p the traversal samples an iteration brings. 16 play-outs per information set. Logarithmic axis."
    },
    {
     "title": "Exploitability by betting round did not follow: round 2 holds 0.371 under betting-line targeting and 0.372 under plain sampling",
     "kind": "bars",
     "x": {
      "label": "betting round",
      "scale": "band",
      "better": null
     },
     "y": {
      "label": "exploitability, chips per hand (lower is better ↓)",
      "scale": "linear",
      "better": "lower"
     },
     "series": [
      {
       "name": "plain sampling",
       "points": [
        [
         "round 1",
         0.19214211958390226
        ],
        [
         "draw",
         0.05986815728756286
        ],
        [
         "round 2",
         0.3715619311222531
        ]
       ],
       "tone": 1,
       "band": []
      },
      {
       "name": "betting line",
       "points": [
        [
         "round 1",
         0.1881925624151488
        ],
        [
         "draw",
         0.05882756249676174
        ],
        [
         "round 2",
         0.37108557291716027
        ]
       ],
       "tone": 2,
       "band": []
      },
      {
       "name": "line × hand class",
       "points": [
        [
         "round 1",
         0.1933662979851499
        ],
        [
         "draw",
         0.0595394288535557
        ],
        [
         "round 2",
         0.3680986166415363
        ]
       ],
       "tone": 3,
       "band": []
      },
      {
       "name": "control",
       "points": [
        [
         "round 1",
         0.19054348591490386
        ],
        [
         "draw",
         0.05899534938653319
        ],
        [
         "round 2",
         0.37097100068985106
        ]
       ],
       "tone": 4,
       "band": []
      }
     ],
     "sources": [
      "figures/rung4/targeting/table-none-s0.json",
      "figures/rung4/targeting/table-none-s1.json",
      "figures/rung4/targeting/table-none-s2.json",
      "figures/rung4/targeting/table-line-s0.json",
      "figures/rung4/targeting/table-line-s1.json",
      "figures/rung4/targeting/table-line-s2.json",
      "figures/rung4/targeting/table-line_class-s0.json",
      "figures/rung4/targeting/table-line_class-s1.json",
      "figures/rung4/targeting/table-line_class-s2.json",
      "figures/rung4/targeting/table-random-s0.json",
      "figures/rung4/targeting/table-random-s1.json",
      "figures/rung4/targeting/table-random-s2.json"
     ],
     "note": "The average strategy's exploitability at 2M hands, split by the betting round of the information sets where a best response gains; mean of 3 seeds. A method's three bars sum to its total."
    }
   ],
   "cites": [
    {
     "authors": "Johanson, M., Bard, N., Lanctot, M., Gibson, R. & Bowling, M.",
     "year": 2012,
     "title": "Efficient Nash Equilibrium Approximation through Monte Carlo Counterfactual Regret Minimization",
     "venue": "AAMAS 2012",
     "arxiv": "",
     "url": "https://poker.cs.ualberta.ca/publications/AAMAS12-pcs.pdf",
     "cited_in": "src/drawmaha_solver/minidrawmaha/solver/boost_target.py"
    }
   ],
   "headline": "No effect at equal hands, higher exploitability at equal training time",
   "stats": [
    {
     "value": "−1.2%",
     "label": "exploitability of the best arm against plain sampling at 2M hands, mean of 3 paired seeds"
    },
    {
     "value": "83%",
     "label": "of training time spent on the extra play-outs and their ranking"
    },
    {
     "value": "2,700×",
     "label": "lower variance of the regret estimate at targeted round-2 information sets (median)"
    }
   ],
   "why": [
    "The extra play-out sums over the opponent's hidden hand, which carries nearly all of the variance of an external-sampling regret sample, and its weight keeps the expected regret unchanged, so it can help only by lowering variance. It did lower it. Under the best arm the variance fell 4.4× in round 1 and 1.8× at the draw; in round 2 it fell 6,000× under the round-2 arm and 4,000× under the unranked control, so the reduction belongs to the play-out and does not depend on the ranking. Exploitability did not follow in any betting round under any arm.",
    "At 2M hands, then, the variance of the regret estimate at the information sets ranked highest by best-response gain and noise is not the binding constraint. The runs do not establish what is. The play-outs reach at most 3.2% of the game's 6.22M information sets over a run, and round 2 alone holds 60% of plain sampling's exploitability across 6.19M of them; the public chance sampling experiment tests the alternative, the number of information sets one play-out updates. The variance measurement is one seed, 16 play-outs on at most 60 information sets per betting round and seat, and no arm was run with a fitted advantage network."
   ],
   "seeds": 3,
   "angle": "sampling",
   "from": [
    "convergence"
   ]
  },
  {
   "id": "pcs",
   "title": "Public chance sampling",
   "method": "Public chance sampling (PCS) play-outs added to external-sampling MCCFR",
   "what": "In public chance sampling one play-out at a public state samples the public randomness once (the second board card, the opponent's replacement cards, the opponent's actions), carries the opponent's whole range, and returns a regret sample for every hand the player could hold there. A public state here is a betting line with the suit pattern of its board. Each iteration, after the K = 10,000 external-sampling traversals per seat, 490 public states per seat are drawn in proportion to arrival probability. Every information set at each is updated from the one shared play-out at weight K × its arrival probability, and the traversals' own samples there are stored at weight 0, so the expected accumulated regret equals plain sampling's. The reference is the same run without the play-outs: the same 3 seeds, a Linear CFR table, 2M hands per seat.",
   "result": "At 2M hands PCS ends at 0.141 against plain sampling's 0.624, 77% lower, in 3 of 3 seeds (0.140, 0.141, 0.142 against 0.625, 0.621, 0.624). A PCS iteration takes 9.0× the wall time of a plain one, so at the training time plain sampling needs for 2M hands PCS reads 0.609: 2% lower on average and lower in 2 of 3 seeds. The two are level at equal training time.",
   "status": "WIN",
   "date": "2026-12-20",
   "figures": [
    {
     "title": "PCS ends at 0.141 against plain sampling's 0.624 at 2M hands, 77% lower in 3 of 3 seeds",
     "kind": "line",
     "x": {
      "label": "hands per seat",
      "scale": "log",
      "better": null
     },
     "y": {
      "label": "exploitability, chips per hand (lower is better ↓)",
      "scale": "log",
      "better": "lower"
     },
     "series": [
      {
       "name": "plain sampling",
       "points": [
        [
         100000.0,
         3.064271595035111
        ],
        [
         200000.0,
         2.6866101243127347
        ],
        [
         500000.0,
         1.847892511145301
        ],
        [
         1000000.0,
         1.1169112390882736
        ],
        [
         2000000.0,
         0.6235722079937184
        ]
       ],
       "tone": 1,
       "band": [
        [
         100000.0,
         3.057018909973245,
         3.0679447657445644
        ],
        [
         200000.0,
         2.6758865231642757,
         2.696104527200073
        ],
        [
         500000.0,
         1.84337886498078,
         1.8526059020391275
        ],
        [
         1000000.0,
         1.1136719808358846,
         1.120582794754801
        ],
        [
         2000000.0,
         0.6211320930520833,
         0.6252345992618447
        ]
       ]
      },
      {
       "name": "public chance sampling",
       "points": [
        [
         100000.0,
         1.2198179830808595
        ],
        [
         200000.0,
         0.6415522482073984
        ],
        [
         500000.0,
         0.29917454785845704
        ],
        [
         1000000.0,
         0.2010759734541011
        ],
        [
         2000000.0,
         0.14078218423526237
        ]
       ],
       "tone": 2,
       "band": [
        [
         100000.0,
         1.181723068044346,
         1.242500224039977
        ],
        [
         200000.0,
         0.6153003768073865,
         0.6561915308171562
        ],
        [
         500000.0,
         0.29184261915631876,
         0.30402905703693994
        ],
        [
         1000000.0,
         0.19898594043626802,
         0.2022865002758376
        ],
        [
         2000000.0,
         0.13965578540002516,
         0.14154351302802246
        ]
       ]
      }
     ],
     "sources": [
      "figures/rung4/pcs/table-none-s0.json",
      "figures/rung4/pcs/table-none-s1.json",
      "figures/rung4/pcs/table-none-s2.json",
      "figures/rung4/pcs/table-pcs-s0.json",
      "figures/rung4/pcs/table-pcs-s1.json",
      "figures/rung4/pcs/table-pcs-s2.json"
     ],
     "note": "Mean of 3 seeds; the shaded range spans the seeds, which differ by at most 7% at any mark. Hands count the traversals, which both methods share; both axes are logarithmic."
    },
    {
     "title": "At equal training time the two are level: PCS reads 0.609 against 0.624 at the 26 minutes plain sampling takes to reach 2M hands",
     "kind": "line",
     "x": {
      "label": "training time, minutes",
      "scale": "log",
      "better": null
     },
     "y": {
      "label": "exploitability, chips per hand (lower is better ↓)",
      "scale": "log",
      "better": "lower"
     },
     "series": [
      {
       "name": "plain sampling",
       "points": [
        [
         1.4057777777777778,
         3.064271595035111
        ],
        [
         2.7602999999999995,
         2.6866101243127347
        ],
        [
         6.782616666666667,
         1.847892511145301
        ],
        [
         13.23038888888889,
         1.1169112390882736
        ],
        [
         26.351566666666667,
         0.6235722079937184
        ]
       ],
       "tone": 1,
       "band": [
        [
         1.4057777777777778,
         3.057018909973245,
         3.0679447657445644
        ],
        [
         2.7602999999999995,
         2.6758865231642757,
         2.696104527200073
        ],
        [
         6.782616666666667,
         1.84337886498078,
         1.8526059020391275
        ],
        [
         13.23038888888889,
         1.1136719808358846,
         1.120582794754801
        ],
        [
         26.351566666666667,
         0.6211320930520833,
         0.6252345992618447
        ]
       ]
      },
      {
       "name": "public chance sampling",
       "points": [
        [
         12.911605555555555,
         1.2198179830808595
        ],
        [
         23.887694444444445,
         0.6415522482073984
        ],
        [
         59.01661111111111,
         0.29917454785845704
        ],
        [
         117.00527777777778,
         0.2010759734541011
        ],
        [
         236.68536111111112,
         0.14078218423526237
        ]
       ],
       "tone": 2,
       "band": [
        [
         12.911605555555555,
         1.181723068044346,
         1.242500224039977
        ],
        [
         23.887694444444445,
         0.6153003768073865,
         0.6561915308171562
        ],
        [
         59.01661111111111,
         0.29184261915631876,
         0.30402905703693994
        ],
        [
         117.00527777777778,
         0.19898594043626802,
         0.2022865002758376
        ],
        [
         236.68536111111112,
         0.13965578540002516,
         0.14154351302802246
        ]
       ]
      }
     ],
     "sources": [
      "figures/rung4/pcs/table-none-s0.json",
      "figures/rung4/pcs/table-none-s1.json",
      "figures/rung4/pcs/table-none-s2.json",
      "figures/rung4/pcs/table-pcs-s0.json",
      "figures/rung4/pcs/table-pcs-s1.json",
      "figures/rung4/pcs/table-pcs-s2.json",
      "figures/rung4/pcs-verdict/verdict-table.json"
     ],
     "note": "The same 5 marks as over hands, each placed at the seeds' mean training time, play-outs included. The reading at equal time interpolates log exploitability between a seed's two nearest marks."
    },
    {
     "title": "The reduction is in every betting round: 81% in round 1, 83% at the draw, 75% in round 2",
     "kind": "bars",
     "x": {
      "label": "betting round",
      "scale": "band",
      "better": null
     },
     "y": {
      "label": "exploitability, chips per hand (lower is better ↓)",
      "scale": "linear",
      "better": "lower"
     },
     "series": [
      {
       "name": "plain sampling",
       "points": [
        [
         "round 1",
         0.19214211958390226
        ],
        [
         "draw",
         0.05986815728756286
        ],
        [
         "round 2",
         0.3715619311222531
        ]
       ],
       "tone": 1,
       "band": []
      },
      {
       "name": "public chance sampling",
       "points": [
        [
         "round 1",
         0.036605923999745216
        ],
        [
         "draw",
         0.010406063929343285
        ],
        [
         "round 2",
         0.09377019630617389
        ]
       ],
       "tone": 2,
       "band": []
      }
     ],
     "sources": [
      "figures/rung4/pcs/table-none-s0.json",
      "figures/rung4/pcs/table-none-s1.json",
      "figures/rung4/pcs/table-none-s2.json",
      "figures/rung4/pcs/table-pcs-s0.json",
      "figures/rung4/pcs/table-pcs-s1.json",
      "figures/rung4/pcs/table-pcs-s2.json"
     ],
     "note": "The average strategy's exploitability at 2M hands, split by the betting round of the information sets where a best response gains; mean of 3 seeds. A method's three bars sum to its total."
    }
   ],
   "cites": [
    {
     "authors": "Johanson, M., Bard, N., Lanctot, M., Gibson, R. & Bowling, M.",
     "year": 2012,
     "title": "Efficient Nash Equilibrium Approximation through Monte Carlo Counterfactual Regret Minimization",
     "venue": "AAMAS 2012",
     "arxiv": "",
     "url": "https://poker.cs.ualberta.ca/publications/AAMAS12-pcs.pdf",
     "cited_in": "src/drawmaha_solver/deepcfr/targeting.py"
    }
   ],
   "headline": "Lower exploitability at equal hands, level at equal training time",
   "stats": [
    {
     "value": "−77%",
     "label": "exploitability against plain sampling at 2M hands, 0.141 against 0.624, 3 seeds"
    },
    {
     "value": "9.0×",
     "label": "wall time of a PCS iteration relative to a plain one"
    },
    {
     "value": "9.7×",
     "label": "fewer hands to reach plain sampling's 2M-hand exploitability, the break-even cost multiple"
    }
   ],
   "why": [
    "Johanson et al. order the chance-sampling variants along two steps: summing over the opponent's private cards lowers the variance of each update, and carrying a vector of the player's own hands makes more updates per play-out. The targeted experiment took the first step alone and exploitability did not move. PCS takes both, and exploitability fell in every betting round. Each iteration it added 1.55M regret samples to the traversals' 0.27M, one for every hand at the drawn public states, where a traversal updates only the hand it was dealt. The samples within a public state share one board card and one opponent line, so they are correlated, and each is unbiased. The result indicates that at 2M hands the table is limited by how many information sets receive an update.",
    "The cost decides the equal-time result. PCS reaches plain sampling's 2M-hand exploitability after 207,000 hands, 9.7× fewer, and one of its iterations costs 9.0× a plain one. Not established: PCS's curve flattens sooner than plain sampling's (30% against 44% lower from 1M to 2M hands), so the break-even multiple should shrink with longer training, and no run past 2M hands measures it. The public states are drawn by arrival probability with no ranking, and the play-outs supplement the external-sampling traversals; PCS as the only sampler was not run."
   ],
   "seeds": 3,
   "angle": "sampling",
   "from": [
    "targeted"
   ]
  },
  {
   "id": "baselines",
   "title": "Baseline keying by bucket",
   "method": "VR-MCCFR control variates in external-sampling MCCFR: four bucket keys, two update rules",
   "what": "A VR-MCCFR baseline b replaces the return û sampled at a chance or opponent node with Σₒ qₒ·bₒ + (û − b_sampled), which is unbiased for any b fixed before the draw. Mini-drawmaha is too large for one b per history, so b is stored per bucket. Four keys were compared under frozen strategies of Linear CFR runs: the opponent's information set and action (decision nodes only); public node × each seat's hand class × outcome (every sampled node), a hand class being the category of the hole cards alone and with the board; the first at decisions with the second at chance nodes; and public node × the traverser's exact hole cards and discard × outcome. Each store was warmed on 20,000 walks per seat, then 400 deals were re-walked 16 times each with and without it. Both hands are fixed in a re-walk, so the variance of an information set's regret across re-walks is the part sampled below it.",
   "result": "Upper bound: by the law of total variance, 95–98% of a sampled regret's variance in round 1 and the draw is sampled below the traverser's information set, where a baseline acts, and 5–45% in round 2 (45% at 100k hands, 12% at 2M hands, 5% at 20M hands). Of that removable part, at the 100k-hand strategy with a running-mean update, the opponent-information-set key leaves 102 / 101 / 92% in round 1 / draw / round 2, the hand-class key 102 / 93 / 51%, their combination 112 / 107 / 92% and the exact-hand key 184 / 175 / 100%. Warming the hand-class store on 80,000 and 200,000 walks brings it to 93 / 86 / 47% and 91 / 85 / 45%. Under the exponentially decaying average of Schmid et al. (α = 0.5) the same key leaves 181% and 170% in round 1 and the draw; across the three strategies the two keys that use hand classes read 1.7–1.9× the plain variance there. At the 2M- and 20M-hand strategies, after the same 20,000 walks, every key leaves at least 101% in round 1 and the draw, and the hand-class key leaves 90% and 95% in round 2.",
   "status": "SETTLED",
   "date": "2026-12-20",
   "figures": [
    {
     "title": "The hand-class key leaves 51% of round 2's removable variance; the exact-hand key leaves 184% of round 1's",
     "kind": "bars",
     "x": {
      "label": "stage of the hand whose regret is sampled",
      "scale": "band",
      "better": null
     },
     "y": {
      "label": "variance left below the information set, % of the plain walk's (lower is better ↓)",
      "scale": "linear",
      "better": "lower"
     },
     "series": [
      {
       "name": "opponent information set",
       "points": [
        [
         "round 1",
         101.94415388516553
        ],
        [
         "draw",
         101.06597796571968
        ],
        [
         "round 2",
         92.15212381282045
        ]
       ],
       "tone": 1,
       "band": []
      },
      {
       "name": "public node × hand class",
       "points": [
        [
         "round 1",
         101.55317093865352
        ],
        [
         "draw",
         93.49095081182178
        ],
        [
         "round 2",
         51.19428566169948
        ]
       ],
       "tone": 2,
       "band": []
      },
      {
       "name": "information set at decisions, class at chance",
       "points": [
        [
         "round 1",
         112.05390292451148
        ],
        [
         "draw",
         107.44893482205387
        ],
        [
         "round 2",
         92.15212381282045
        ]
       ],
       "tone": 3,
       "band": []
      },
      {
       "name": "exact own hand",
       "points": [
        [
         "round 1",
         184.3866898921595
        ],
        [
         "draw",
         175.40760254153676
        ],
        [
         "round 2",
         100.25865632852747
        ]
       ],
       "tone": 4,
       "band": []
      }
     ],
     "sources": [
      "figures/rung3/vr/schemes-mean-t10-100k-hands.json",
      "figures/rung3/vr/schemes-hero-t10-100k-hands.json"
     ],
     "note": "100% is the walk with no baseline. Frozen strategy at 100k hands, running-mean update, 20,000 warm-up walks per seat, 400 deals re-walked 16 times."
    },
    {
     "title": "95–98% of a sampled regret's variance in round 1 and the draw is removable by a baseline; in round 2, 5–45%",
     "kind": "bars",
     "x": {
      "label": "stage of the hand whose regret is sampled",
      "scale": "band",
      "better": null
     },
     "y": {
      "label": "share of the sampled regret's variance sampled below the information set, %",
      "scale": "linear",
      "better": null
     },
     "series": [
      {
       "name": "strategy at 100k hands",
       "points": [
        [
         "round 1",
         96.26901169242447
        ],
        [
         "draw",
         97.5434106044623
        ],
        [
         "round 2",
         44.93233999250242
        ]
       ],
       "tone": 1,
       "band": []
      },
      {
       "name": "strategy at 2M hands",
       "points": [
        [
         "round 1",
         96.54009900415642
        ],
        [
         "draw",
         98.16214504567644
        ],
        [
         "round 2",
         11.797518523835148
        ]
       ],
       "tone": 3,
       "band": []
      },
      {
       "name": "strategy at 20M hands",
       "points": [
        [
         "round 1",
         95.48856500736294
        ],
        [
         "draw",
         98.43349958952666
        ],
        [
         "round 2",
         4.689675237698284
        ]
       ],
       "tone": 4,
       "band": []
      }
     ],
     "sources": [
      "figures/rung3/vr/ceiling-t10-100k-hands.json",
      "figures/rung3/vr/ceiling-t200-2m-hands.json",
      "figures/rung3/vr/ceiling-lcfr-20m-hands.json"
     ],
     "note": "Var(r) − Var over opponent hands of E[r | hand], as a share of Var(r): the upper bound for any baseline. 40 information sets per stage per seat drawn by arrival, 16 play-outs each."
    },
    {
     "title": "Hand-class key: the α = 0.5 decay leaves 181% of round 1's variance, the running mean 91% after 200,000 walks",
     "kind": "bars",
     "x": {
      "label": "stage of the hand whose regret is sampled",
      "scale": "band",
      "better": null
     },
     "y": {
      "label": "variance left below the information set, % of the plain walk's (lower is better ↓)",
      "scale": "linear",
      "better": "lower"
     },
     "series": [
      {
       "name": "decaying average, 20,000 walks",
       "points": [
        [
         "round 1",
         180.79556567162803
        ],
        [
         "draw",
         169.95438166043778
        ],
        [
         "round 2",
         57.470375435500344
        ]
       ],
       "tone": 1,
       "band": []
      },
      {
       "name": "running mean, 20,000 walks",
       "points": [
        [
         "round 1",
         101.55317093865352
        ],
        [
         "draw",
         93.49095081182178
        ],
        [
         "round 2",
         51.19428566169948
        ]
       ],
       "tone": 2,
       "band": []
      },
      {
       "name": "running mean, 80,000 walks",
       "points": [
        [
         "round 1",
         93.21746484520355
        ],
        [
         "draw",
         86.04698153910618
        ],
        [
         "round 2",
         46.618495666562865
        ]
       ],
       "tone": 3,
       "band": []
      },
      {
       "name": "running mean, 200,000 walks",
       "points": [
        [
         "round 1",
         91.22564352342488
        ],
        [
         "draw",
         84.5905538148821
        ],
        [
         "round 2",
         45.229419195788076
        ]
       ],
       "tone": 4,
       "band": []
      }
     ],
     "sources": [
      "figures/rung3/vr/schemes-t10-100k-hands.json",
      "figures/rung3/vr/schemes-mean-t10-100k-hands.json",
      "figures/rung3/vr/schemes-mean-warm80000-t10-100k-hands.json",
      "figures/rung3/vr/schemes-mean-warm200000-t10-100k-hands.json"
     ],
     "note": "Same frozen strategy and deals as the first figure; walks are warm-up walks per seat. 100% is no baseline."
    }
   ],
   "cites": [
    {
     "authors": "Schmid, M., Burch, N., Lanctot, M., Moravčík, M., Kadlec, R. & Bowling, M.",
     "year": 2019,
     "title": "Variance Reduction in Monte Carlo Counterfactual Regret Minimization (VR-MCCFR) for Extensive Form Games using Baselines",
     "venue": "AAAI 2019",
     "arxiv": "1809.03057",
     "url": "",
     "cited_in": "src/drawmaha_solver/minidrawmaha/solver/baseline.py"
    }
   ],
   "headline": "Keyed by hand class, 51% of round 2's removable variance is left; keyed by exact hand, 184% of round 1's",
   "stats": [
    {
     "value": "95–98%",
     "label": "of a sampled regret's variance is removable in round 1 and the draw"
    },
    {
     "value": "5–45%",
     "label": "is removable in round 2, where the opponent's hidden hand holds the rest"
    },
    {
     "value": "1.7–1.9×",
     "label": "the plain variance under the α = 0.5 decay with hand-class buckets, round 1 and draw"
    }
   ],
   "why": [
    "The key trades resolution against samples per bucket: a bucket's stored mean is itself an estimate and the correction adds its error back, so a key removes variance only where its buckets predict the return and are visited often enough. The exact-hand key resolves what a card does to the traverser's hand and has far more positions than the warm-up has samples, so it adds variance. The opponent-information-set key is exact about the opponent and keeps nothing at chance nodes; in round 1 the opponent's action carries 0–1% of the variance, against 13–16% for the board card and 7–10% for the traverser's replacement card (each sampled alone; they interact and do not sum to the removable share). In round 2 the opponent's action is the only node left to sample and the opponent's hidden hand holds the rest.",
    "The α = 0.5 decay suits a per-history baseline, where successive samples at a position estimate one value. In a bucket pooling many hands, half of b is the last sample of an unrelated hand and subtracting it adds that sample's variance; the running mean averages it out and improves as the store fills. The hand-class key names no seat, so both seats' walks wrote opposite-sign values to a chance position and its mean was pulled toward zero; storing chips to seat 0 and negating for seat 1 moves the 80,000-walk reading from 93 / 86 / 47% to 86 / 83 / 47%. A store trained for 500k hands reads 84–85% of the plain run's variance in round 1. The frozen-strategy measurements use one seed's strategies."
   ],
   "seeds": 1,
   "angle": "variance",
   "from": [
    "targeted"
   ]
  },
  {
   "id": "vr-mccfr",
   "title": "VR-MCCFR, tabular",
   "method": "VR-MCCFR with a class-keyed running-mean baseline in external-sampling Linear CFR",
   "what": "External-sampling MCCFR with Linear CFR weighting on the full mini-drawmaha table, 10,000 walks per seat per iteration, with and without the baseline keyed by public node × each seat's hand class × outcome. The store is a running mean, updated between iterations so every walk of an iteration reads the same b. The 3 seeds are paired: the baseline reads the random stream and does not consume it, so both runs are dealt the same hands. The average strategy is graded by exact best response at 8 marks to 2M hands per seat.",
   "result": "At equal hands the baselined run is lower in every seed from 50k hands on: 4.3% at 50k, 10.1% at 100k, 15.5% at 200k, 16.9% at 500k, 12.9% at 1M, 8.7% at 2M. At 1M hands that is 0.972 against 1.117 chips per hand, at 2M hands 0.569 against 0.624. A baselined iteration takes 1.21× the time of a plain one. In the training time plain sampling needs for 1M hands the baselined run completes 829,600 hands, where its interpolated exploitability is 1.7% higher, in 3 of 3 seeds.",
   "status": "WIN",
   "date": "2026-12-21",
   "figures": [
    {
     "title": "The class-keyed baseline lowers exploitability 13% at 1M hands and 9% at 2M",
     "kind": "line",
     "x": {
      "label": "hands per seat",
      "scale": "log",
      "better": null
     },
     "y": {
      "label": "exploitability, chips per hand (lower is better ↓)",
      "scale": "log",
      "better": "lower"
     },
     "series": [
      {
       "name": "external-sampling LCFR",
       "points": [
        [
         10000,
         4.952059832365951
        ],
        [
         20000,
         4.499427855971217
        ],
        [
         50000,
         3.5046368268903496
        ],
        [
         100000,
         3.064271595035111
        ],
        [
         200000,
         2.6866101243127347
        ],
        [
         500000,
         1.847892511145301
        ],
        [
         1000000,
         1.1169112390882736
        ],
        [
         2000000,
         0.6235722079937184
        ]
       ],
       "tone": 1,
       "band": [
        [
         10000,
         4.9163282904674785,
         5.006183245266965
        ],
        [
         20000,
         4.421805603513121,
         4.5849054251033605
        ],
        [
         50000,
         3.4901139317763312,
         3.513738574151298
        ],
        [
         100000,
         3.057018909973245,
         3.0679447657445644
        ],
        [
         200000,
         2.6758865231642757,
         2.696104527200073
        ],
        [
         500000,
         1.84337886498078,
         1.8526059020391275
        ],
        [
         1000000,
         1.1136719808358846,
         1.120582794754801
        ],
        [
         2000000,
         0.6211320930520833,
         0.6252345992618447
        ]
       ]
      },
      {
       "name": "with the class-keyed baseline",
       "points": [
        [
         10000,
         4.952059832365951
        ],
        [
         20000,
         4.474652205552762
        ],
        [
         50000,
         3.354721033145797
        ],
        [
         100000,
         2.754703403143051
        ],
        [
         200000,
         2.2713974963082872
        ],
        [
         500000,
         1.5350085835985396
        ],
        [
         1000000,
         0.9724925548734595
        ],
        [
         2000000,
         0.5691958995032051
        ]
       ],
       "tone": 2,
       "band": [
        [
         10000,
         4.9163282904674785,
         5.006183245266965
        ],
        [
         20000,
         4.425469642226952,
         4.565868015193603
        ],
        [
         50000,
         3.3483482864299177,
         3.363266456220071
        ],
        [
         100000,
         2.744763995909004,
         2.767594656957013
        ],
        [
         200000,
         2.2629974586341293,
         2.2760738153040188
        ],
        [
         500000,
         1.526558086390207,
         1.5406525021974902
        ],
        [
         1000000,
         0.9706492012220893,
         0.9745168867567414
        ],
        [
         2000000,
         0.5668405115713305,
         0.5713191723733346
        ]
       ]
      }
     ],
     "sources": [
      "figures/rung3/vr/verdict-vr_class.json",
      "figures/rung3/vr/schemes-mean-t10-100k-hands.json"
     ],
     "note": "Mean of 3 paired seeds; the shaded range spans the seeds, which differ by at most 3.7% at any mark. Exact best response to the average strategy."
    },
    {
     "title": "The gain peaks at 17% near 500k hands and falls to 9% at 2M",
     "kind": "line",
     "x": {
      "label": "hands per seat",
      "scale": "log",
      "better": null
     },
     "y": {
      "label": "reduction in exploitability against plain sampling, % (higher is better ↑)",
      "scale": "linear",
      "better": "higher"
     },
     "series": [
      {
       "name": "class-keyed baseline",
       "points": [
        [
         10000,
         0.0
        ],
        [
         20000,
         0.54829797772958
        ],
        [
         50000,
         4.276854781239569
        ],
        [
         100000,
         10.10237083249101
        ],
        [
         200000,
         15.454689061869045
        ],
        [
         500000,
         16.931483685805578
        ],
        [
         1000000,
         12.929268870460833
        ],
        [
         2000000,
         8.71915739985336
        ]
       ],
       "tone": 2,
       "band": [
        [
         10000,
         0.0,
         0.0
        ],
        [
         20000,
         -0.08286295333562026,
         1.3125376367329977
        ],
        [
         50000,
         3.9415783460946736,
         4.706960527401458
        ],
        [
         100000,
         9.78994511704186,
         10.531381803043951
        ],
        [
         200000,
         15.319573004666594,
         15.614502626519213
        ],
        [
         500000,
         16.42236268052505,
         17.38030726010254
        ],
        [
         1000000,
         12.495159838240525,
         13.379965695932292
        ],
        [
         2000000,
         8.324167929090969,
         9.339548348644573
        ]
       ]
      },
      {
       "name": "same, sign-corrected chance positions",
       "points": [
        [
         10000,
         0.0
        ],
        [
         20000,
         0.46083312390396547
        ],
        [
         50000,
         5.663451149230095
        ],
        [
         100000,
         10.702663625961357
        ],
        [
         200000,
         15.976303917807822
        ],
        [
         500000,
         16.732168249617292
        ],
        [
         1000000,
         13.18935820711058
        ],
        [
         2000000,
         8.92359460558323
        ]
       ],
       "tone": 3,
       "band": [
        [
         10000,
         0.0,
         0.0
        ],
        [
         20000,
         0.027500845583978608,
         0.9728770576754949
        ],
        [
         50000,
         5.285212493704797,
         5.9806594699364934
        ],
        [
         100000,
         10.528145556146598,
         11.041609934458428
        ],
        [
         200000,
         15.908778576706897,
         16.067134119114872
        ],
        [
         500000,
         16.538006649948496,
         17.015589129579965
        ],
        [
         1000000,
         12.83467759749798,
         13.743877534606542
        ],
        [
         2000000,
         8.303904178746127,
         9.892816832934113
        ]
       ]
      }
     ],
     "sources": [
      "figures/rung3/vr/verdict-vr_class.json",
      "figures/rung3/vr/folded/verdict-vr_class.json",
      "figures/rung3/vr/schemes-mean-t10-100k-hands.json"
     ],
     "note": "Mean of 3 paired seeds at equal hands; the band is their range."
    },
    {
     "title": "Leduc, a baseline per history: the same walk gains 25–38% from 2,000 hands on",
     "kind": "line",
     "x": {
      "label": "hands per seat",
      "scale": "log",
      "better": null
     },
     "y": {
      "label": "exploitability, chips per hand (lower is better ↓)",
      "scale": "log",
      "better": "lower"
     },
     "series": [
      {
       "name": "external-sampling LCFR",
       "points": [
        [
         1000,
         0.5172210514200107
        ],
        [
         2000,
         0.35907856243789954
        ],
        [
         5000,
         0.2135101623194151
        ],
        [
         10000,
         0.1596576051293886
        ],
        [
         20000,
         0.10207430250297429
        ],
        [
         50000,
         0.064258254987107
        ],
        [
         100000,
         0.0404710953325557
        ],
        [
         200000,
         0.031220941118917527
        ]
       ],
       "tone": 1,
       "band": [
        [
         1000,
         0.4722929511681835,
         0.5939970589624108
        ],
        [
         2000,
         0.3203504294794032,
         0.412703981427912
        ],
        [
         5000,
         0.20954473753452083,
         0.22072190937929448
        ],
        [
         10000,
         0.1266913553463012,
         0.1781938672990792
        ],
        [
         20000,
         0.0906236098799937,
         0.11754081155963039
        ],
        [
         50000,
         0.05714953149023064,
         0.0701559712348983
        ],
        [
         100000,
         0.038110518317833436,
         0.04507346594585396
        ],
        [
         200000,
         0.026355696405420376,
         0.036061432422075844
        ]
       ]
      },
      {
       "name": "with a per-history baseline",
       "points": [
        [
         1000,
         0.5210077950352764
        ],
        [
         2000,
         0.25842886656458997
        ],
        [
         5000,
         0.13796596501268601
        ],
        [
         10000,
         0.0983832891711307
        ],
        [
         20000,
         0.07265102503769434
        ],
        [
         50000,
         0.03938438405728456
        ],
        [
         100000,
         0.03050857777963888
        ],
        [
         200000,
         0.020100049349778243
        ]
       ],
       "tone": 2,
       "band": [
        [
         1000,
         0.3826346120231523,
         0.6549068339632962
        ],
        [
         2000,
         0.22945592785637142,
         0.3100010516073329
        ],
        [
         5000,
         0.11781920192847117,
         0.17736080445749533
        ],
        [
         10000,
         0.08972210312773135,
         0.10361851509278451
        ],
        [
         20000,
         0.057063200085700365,
         0.08191612042526789
        ],
        [
         50000,
         0.03502722450718539,
         0.04362505676683277
        ],
        [
         100000,
         0.02650162607625723,
         0.03403159460179981
        ],
        [
         200000,
         0.019579296377974974,
         0.02064115146714085
        ]
       ]
      }
     ],
     "sources": [
      "figures/rung3/vr/leduc-lcfr-linear-folded.json"
     ],
     "note": "Leduc poker, one walk per seat per iteration, decaying average with α = 0.5; mean of 3 seeds, the band is their range."
    }
   ],
   "cites": [
    {
     "authors": "Schmid, M., Burch, N., Lanctot, M., Moravčík, M., Kadlec, R. & Bowling, M.",
     "year": 2019,
     "title": "Variance Reduction in Monte Carlo Counterfactual Regret Minimization (VR-MCCFR) for Extensive Form Games using Baselines",
     "venue": "AAAI 2019",
     "arxiv": "1809.03057",
     "url": "",
     "cited_in": "src/drawmaha_solver/minidrawmaha/solver/baseline.py"
    }
   ],
   "headline": "Lower exploitability at equal hands, no gain at equal training time",
   "stats": [
    {
     "value": "−13%",
     "label": "exploitability at 1M hands per seat, 3 seeds"
    },
    {
     "value": "−17%",
     "label": "at 500k hands, the largest gain"
    },
    {
     "value": "1.21×",
     "label": "time per iteration against plain sampling"
    }
   ],
   "why": [
    "With an empty store b = 0 and the walk is plain MCCFR, so the first iteration's gain is exactly 0; the gain then grows as the running means fill. In this solver exploitability follows the number of sampled hands, so a per-sample variance cut of share s is worth at most the plain curve read at hands / (1 − s). The repository records the fade after 500k hands without isolating its cause; the removable share in round 2 falling as the strategy trains (Baseline keying by bucket) is consistent with it. In the tabular solver the walk is the whole iteration, so a 1.21× cost per iteration cancels the gain; in Deep CFR the network refit dominates an iteration, which is the setting the next two experiments look at.",
    "Leduc is small enough for the baseline per history that Schmid et al. use. There the same walk gains 25–38% from 2,000 hands on, every seed lower at each of those marks, against 4–17% with hand-class buckets here. The two games differ, so this locates the gap without proving the bucket key is its cause. The sign correction at chance positions shared by both seats matters with a per-history key (before it the Leduc gain was at most 9%) and little with hand classes: 13.2% against 12.9% at 1M hands, 8.9% against 8.7% at 2M."
   ],
   "seeds": 3,
   "angle": "variance",
   "from": [
    "baselines"
   ]
  },
  {
   "id": "vr-targets",
   "title": "Baselined regret targets",
   "method": "VR-MCCFR baseline on the sampled regrets Deep CFR's advantage network is fitted to",
   "what": "Deep CFR fits its advantage network to the sampled regrets its walks store, so a baseline reaches the network through the variance of those targets. At 500k hands of the plain and the baselined tabular runs (3 seeds each), two things were measured. First, the variance of a stored regret by stage, re-walking fixed deals under each run's strategy and, for the baselined run, its trained store. Second, one refit of the advantage network of the Deep CFR runs (4 × 256, 16,000 Adam steps, targets ÷ √pot) on each run's advantage memory (about 14.5M stored regret vectors in the plain run), and on a uniform 25% of it, with the regret-matched strategy graded by exact best response.",
   "result": "Target variance under the trained store is 15–16% lower in round 1, 12–17% in the draw and 9–47% in round 2 across seeds. The refit on the baselined run's memory grades 10–15% lower (0.63–0.66 against 0.70–0.77 chips per hand) and 15–26% lower on 25% of the rows, lower in every seed at both sizes. With the sign-corrected store the variance is 16–21% / 14–19% / 25–41% lower by stage and the refit 4–14% lower on the full memory and 19–26% on 25% of the rows.",
   "status": "WIN",
   "date": "2026-12-21",
   "figures": [
    {
     "title": "Under the trained store a regret target's variance is 15–16% lower in round 1 and 12–17% lower in the draw",
     "kind": "bars",
     "x": {
      "label": "stage of the hand whose regret is sampled",
      "scale": "band",
      "better": null
     },
     "y": {
      "label": "regret-target variance, % of the plain run's (lower is better ↓)",
      "scale": "linear",
      "better": "lower"
     },
     "series": [
      {
       "name": "plain sampling",
       "points": [
        [
         "round 1",
         100.0
        ],
        [
         "draw",
         100.0
        ],
        [
         "round 2",
         100.0
        ]
       ],
       "tone": 1,
       "band": []
      },
      {
       "name": "class-keyed baseline",
       "points": [
        [
         "round 1",
         84.57130302799868
        ],
        [
         "draw",
         84.77540105353441
        ],
        [
         "round 2",
         69.38748071026434
        ]
       ],
       "tone": 2,
       "band": []
      },
      {
       "name": "same, sign-corrected chance positions",
       "points": [
        [
         "round 1",
         81.34985015596295
        ],
        [
         "draw",
         83.8621656290939
        ],
        [
         "round 2",
         69.4413937738318
        ]
       ],
       "tone": 3,
       "band": []
      }
     ],
     "sources": [
      "figures/rung3/vr/labels-s0.json",
      "figures/rung3/vr/labels-s1.json",
      "figures/rung3/vr/labels-s2.json",
      "figures/rung3/vr/labels-folded-s0.json",
      "figures/rung3/vr/labels-folded-s1.json",
      "figures/rung3/vr/labels-folded-s2.json"
     ],
     "note": "Mean of 3 seeds at 500k hands; fixed deals re-walked under each run's own strategy, the baselined runs with their trained stores."
    },
    {
     "title": "One refit on the baselined run's targets grades 10–15% lower, and 15–26% lower on 25% of the rows",
     "kind": "bars",
     "x": {
      "label": "share of the advantage memory the network is fitted to",
      "scale": "band",
      "better": null
     },
     "y": {
      "label": "exploitability, chips per hand (lower is better ↓)",
      "scale": "linear",
      "better": "lower"
     },
     "series": [
      {
       "name": "plain sampling",
       "points": [
        [
         "full memory",
         0.7360886243602112
        ],
        [
         "25% of the rows",
         1.0338878815896841
        ]
       ],
       "tone": 1,
       "band": []
      },
      {
       "name": "class-keyed baseline",
       "points": [
        [
         "full memory",
         0.6514953746461891
        ],
        [
         "25% of the rows",
         0.8367067423690703
        ]
       ],
       "tone": 2,
       "band": []
      },
      {
       "name": "same, sign-corrected chance positions",
       "points": [
        [
         "full memory",
         0.6625116042527416
        ],
        [
         "25% of the rows",
         0.7969153277336928
        ]
       ],
       "tone": 3,
       "band": []
      }
     ],
     "sources": [
      "figures/rung3/vr/labels-s0.json",
      "figures/rung3/vr/labels-s1.json",
      "figures/rung3/vr/labels-s2.json",
      "figures/rung3/vr/labels-folded-s0.json",
      "figures/rung3/vr/labels-folded-s1.json",
      "figures/rung3/vr/labels-folded-s2.json"
     ],
     "note": "Mean of 3 seeds, one refit each; exact best response to the regret-matched strategy of the fitted network."
    }
   ],
   "cites": [
    {
     "authors": "Schmid, M., Burch, N., Lanctot, M., Moravčík, M., Kadlec, R. & Bowling, M.",
     "year": 2019,
     "title": "Variance Reduction in Monte Carlo Counterfactual Regret Minimization (VR-MCCFR) for Extensive Form Games using Baselines",
     "venue": "AAAI 2019",
     "arxiv": "1809.03057",
     "url": "",
     "cited_in": "src/drawmaha_solver/minidrawmaha/solver/baseline.py"
    },
    {
     "authors": "Brown, N., Lerer, A., Gross, S. & Sandholm, T.",
     "year": 2019,
     "title": "Deep Counterfactual Regret Minimization",
     "venue": "ICML 2019",
     "arxiv": "1811.00164",
     "url": "",
     "cited_in": "src/drawmaha_solver/deepcfr/fit.py"
    }
   ],
   "headline": "Target variance 15–16% lower in round 1; one refit 10–15% better, strategies not held fixed",
   "stats": [
    {
     "value": "15–16%",
     "label": "lower regret-target variance in round 1 under the trained store"
    },
    {
     "value": "10–15%",
     "label": "lower exploitability from one refit on the full memory"
    },
    {
     "value": "15–26%",
     "label": "lower from one refit on 25% of the rows"
    }
   ],
   "why": [
    "A squared-error fit converges to the conditional mean of its targets, so target variance is pure estimation noise: with a fixed number of stored samples per information set, a lower-variance target gives a closer fit, and the fewer the samples the more it matters. The larger gain on 25% of the rows in every seed has that shape. The round-2 reading rests on few re-walk visits per information set and varies most across seeds.",
    "What is not established: the two memories come from different runs. At this mark the baselined run's own average strategy is already 17% less exploitable, so the refit compares targets that are both lower in variance and sampled under a different sequence of strategies. A refit on one run's samples with and without the correction was not run, so the result is one refit per seed on tabular-run memories. Deep CFR trained with the baseline from the first iteration (the next experiment) does not show the gain. The sign correction lowers the target variance further in round 1 and does not change the refit's direction."
   ],
   "seeds": 3,
   "angle": "variance",
   "from": [
    "vr-mccfr"
   ]
  },
  {
   "id": "vr-deep",
   "title": "VR-MCCFR in Deep CFR",
   "method": "Deep CFR trained on VR-MCCFR samples, with the class-keyed running-mean baseline",
   "what": "Deep CFR on mini-drawmaha, trained from the first iteration to 1M hands per seat with and without the baseline that won in the tabular solver: public node × each seat's hand class × outcome, a running mean, sign-corrected. The network (4 × 256, 16,000 Adam steps per refit, targets ÷ √pot, 10,000 walks per seat per iteration) is the same in both, and still sees the exact hand: the hand classes key only the baseline. Each of the 3 seeds is run both ways, and the average strategy is graded by exact best response at 200k, 500k and 1M hands.",
   "result": "No gain. At 1M hands the baselined runs grade 0.1068 against 0.1077, 0.1065 against 0.1072, 0.1068 against 0.1066 chips per hand, 0.4% lower on average and lower in 2 of 3 seeds. At 200k and 500k hands they are 0.6% and 0.7% higher. The tabular solver gained 13% from the same baseline at 1M hands.",
   "status": "NULL",
   "date": "2026-12-31",
   "figures": [
    {
     "title": "Deep CFR reaches 0.107 at 1M hands with the baseline and without it",
     "kind": "line",
     "x": {
      "label": "hands per seat",
      "scale": "log",
      "better": null
     },
     "y": {
      "label": "exploitability, chips per hand (lower is better ↓)",
      "scale": "log",
      "better": "lower"
     },
     "series": [
      {
       "name": "Deep CFR",
       "points": [
        [
         200000,
         0.42515230554773
        ],
        [
         500000,
         0.17052146579958571
        ],
        [
         1000000,
         0.10717377206068053
        ]
       ],
       "tone": 1,
       "band": [
        [
         200000,
         0.41861940189805835,
         0.43284109832744555
        ],
        [
         500000,
         0.16895124112257037,
         0.17150394632652094
        ],
        [
         1000000,
         0.10664444789027153,
         0.10766176493349805
        ]
       ]
      },
      {
       "name": "with the class-keyed baseline",
       "points": [
        [
         200000,
         0.4277207082554173
        ],
        [
         500000,
         0.17172685587198147
        ],
        [
         1000000,
         0.10670875886241733
        ]
       ],
       "tone": 2,
       "band": [
        [
         200000,
         0.4240326253052935,
         0.43371719760809846
        ],
        [
         500000,
         0.1691798379040626,
         0.1735834203683707
        ],
        [
         1000000,
         0.10653462560165237,
         0.10682797093330662
        ]
       ]
      }
     ],
     "sources": [
      "figures/rung4/vr/net-none-s0.json",
      "figures/rung4/vr/net-none-s1.json",
      "figures/rung4/vr/net-none-s2.json",
      "figures/rung4/vr/net-vr_class-s0.json",
      "figures/rung4/vr/net-vr_class-s1.json",
      "figures/rung4/vr/net-vr_class-s2.json"
     ],
     "note": "Mean of 3 paired seeds, the band is their range. Exact best response to the average strategy."
    },
    {
     "title": "At 1M hands the same baseline gains 13% in the table and 0.4% in Deep CFR",
     "kind": "line",
     "x": {
      "label": "hands per seat",
      "scale": "log",
      "better": null
     },
     "y": {
      "label": "reduction in exploitability against plain sampling, % (higher is better ↑)",
      "scale": "linear",
      "better": "higher"
     },
     "series": [
      {
       "name": "tabular LCFR",
       "points": [
        [
         200000,
         15.976303917807824
        ],
        [
         500000,
         16.732168249617292
        ],
        [
         1000000,
         13.189358207110581
        ]
       ],
       "tone": 1,
       "band": [
        [
         200000,
         15.908778576706897,
         16.067134119114872
        ],
        [
         500000,
         16.538006649948496,
         17.015589129579965
        ],
        [
         1000000,
         12.83467759749798,
         13.743877534606542
        ]
       ]
      },
      {
       "name": "Deep CFR",
       "points": [
        [
         200000,
         -0.6267704655807468
        ],
        [
         500000,
         -0.717024526199835
        ],
        [
         1000000,
         0.43225614969458387
        ]
       ],
       "tone": 2,
       "band": [
        [
         200000,
         -2.292656450387609,
         2.0350361960056795
        ],
        [
         500000,
         -2.74172549134446,
         1.355134078392306
        ],
        [
         1000000,
         -0.17208869909846047,
         0.834172541904532
        ]
       ]
      }
     ],
     "sources": [
      "figures/rung4/vr/net-none-s0.json",
      "figures/rung4/vr/net-none-s1.json",
      "figures/rung4/vr/net-none-s2.json",
      "figures/rung4/vr/net-vr_class-s0.json",
      "figures/rung4/vr/net-vr_class-s1.json",
      "figures/rung4/vr/net-vr_class-s2.json",
      "figures/rung3/vr/folded/verdict-vr_class.json",
      "figures/rung3/vr/schemes-mean-t10-100k-hands.json"
     ],
     "note": "Mean of 3 paired seeds at equal hands, the band is their range."
    },
    {
     "title": "At 1M hands the network fitted to the average grades 7% lower, the average itself 0.4%",
     "kind": "bars",
     "x": {
      "label": "the strategy graded",
      "scale": "band",
      "better": null
     },
     "y": {
      "label": "exploitability, chips per hand (lower is better ↓)",
      "scale": "linear",
      "better": "lower"
     },
     "series": [
      {
       "name": "Deep CFR",
       "points": [
        [
         "average of every network",
         0.10717377206068053
        ],
        [
         "one network fitted to it (Π)",
         0.15113112639637363
        ]
       ],
       "tone": 1,
       "band": []
      },
      {
       "name": "with the class-keyed baseline",
       "points": [
        [
         "average of every network",
         0.10670875886241733
        ],
        [
         "one network fitted to it (Π)",
         0.14132790008989157
        ]
       ],
       "tone": 2,
       "band": []
      }
     ],
     "sources": [
      "figures/rung4/vr/net-none-s0.json",
      "figures/rung4/vr/net-none-s1.json",
      "figures/rung4/vr/net-none-s2.json",
      "figures/rung4/vr/net-vr_class-s0.json",
      "figures/rung4/vr/net-vr_class-s1.json",
      "figures/rung4/vr/net-vr_class-s2.json"
     ],
     "note": "Mean of 3 seeds. At 500k hands the fitted network is worse with the baseline."
    }
   ],
   "cites": [
    {
     "authors": "Schmid, M., Burch, N., Lanctot, M., Moravčík, M., Kadlec, R. & Bowling, M.",
     "year": 2019,
     "title": "Variance Reduction in Monte Carlo Counterfactual Regret Minimization (VR-MCCFR) for Extensive Form Games using Baselines",
     "venue": "AAAI 2019",
     "arxiv": "1809.03057",
     "url": "",
     "cited_in": "src/drawmaha_solver/minidrawmaha/solver/baseline.py"
    },
    {
     "authors": "Brown, N., Lerer, A., Gross, S. & Sandholm, T.",
     "year": 2019,
     "title": "Deep Counterfactual Regret Minimization",
     "venue": "ICML 2019",
     "arxiv": "1811.00164",
     "url": "",
     "cited_in": "src/drawmaha_solver/deepcfr/fit.py"
    }
   ],
   "headline": "The tabular gain does not carry over: level with plain Deep CFR at equal hands",
   "stats": [
    {
     "value": "−0.4%",
     "label": "exploitability at 1M hands per seat, 3 seeds"
    },
    {
     "value": "2 of 3",
     "label": "seeds lower with the baseline"
    },
    {
     "value": "−13%",
     "label": "the same baseline in the tabular solver, same hands"
    }
   ],
   "why": [
    "A likely reason, not isolated here: at these hand counts sampling noise is not what limits Deep CFR. A table row learns only from its own visits, so a quieter sample helps it directly. The advantage network fits one function to all the stored regrets, which averages much of their noise. What is left is then mostly approximation and optimization error, which a baseline does not touch. The previous experiment points the same way: its refit gained less on the full memory than on a part of it. The hand-class key also removes only part of the variance (Baseline keying by bucket).",
    "The three plain runs lie within 1.0% of each other at 1M hands, so a gain of the tabular size would show. One reading differs: the single network Π fitted to the average is 13.0%, 3.3%, 3.5% lower with the baseline at 1M hands (6.6% on average), but 2.7% higher on average at 500k. That fit adds an error of its own, so this does not settle whether Π gains. Not tested: a finer key, more hands, or a game with more bet sizes."
   ],
   "seeds": 3,
   "angle": "variance",
   "from": [
    "vr-mccfr",
    "vr-targets"
   ]
  }
 ]
}/* content-map:end */;
});
