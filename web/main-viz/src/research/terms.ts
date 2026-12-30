/** Plain meanings for the words the experiments use. The experiments' own text is never changed; these stand beside it. */

/** One word, what finds it in an experiment's text, and what it means. */
export interface Term { word: string; find: RegExp; means: string }

export const terms: Term[] = [
  { word: 'Exploitability', find: /exploitab/i, means: 'What a perfect opponent wins from the strategy, in chips per hand. At 0 it cannot be beaten.' },
  { word: 'CFR', find: /\bCFR\b/, means: 'Counterfactual regret minimization. A strategy plays itself and shifts toward the actions it regrets not taking.' },
  { word: 'Linear CFR (LCFR)', find: /linear CFR|LCFR/i, means: 'CFR in which round t of training counts t times, so early mistakes fade.' },
  { word: 'Deep CFR', find: /Deep CFR/, means: 'CFR with a neural network in place of the table of regrets.' },
  { word: 'Hands per seat', find: /hands per seat|M hands|k hands/, means: 'How many hands were sampled for each player. This is the training budget.' },
  { word: 'Regret', find: /regret/i, means: 'How much better an action would have done than what the strategy did.' },
  { word: 'Information set', find: /information set/i, means: 'Everything a player can see at one decision: their cards, the board and the betting.' },
  { word: 'Average strategy', find: /average/i, means: 'The strategy averaged over all of training. The average is what settles; the current strategy keeps moving.' },
  { word: 'Traversal', find: /traversal|MCCFR/i, means: 'One sampled walk through the game that collects regrets.' },
  { word: 'Reservoir', find: /reservoir/i, means: 'A fixed-size memory that keeps an even random sample of everything seen.' },
  { word: 'Baseline', find: /baseline/i, means: 'An estimate that is subtracted from a sample and added back on average. The mean stays; the noise shrinks.' },
  { word: 'Seed', find: /\bseeds?\b/i, means: 'One independent run. Three seeds means the run was repeated three times.' },
]
