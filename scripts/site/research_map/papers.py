"""The papers the map cites, one record each, so an experiment in any area prints the same reference.

Each reference was checked against the paper itself on 2026-12-23: authors,
title and identifier on the arXiv abstract page, the venue on that page's
journal reference or, where arXiv gives none, on Crossref or the proceedings'
own PDF. `cited_in` names a source file whose docstring makes the same
citation; an area module that leans on another file's citation swaps it with
`dataclasses.replace`. VR-MCCFR's is empty: the module that cites it,
`minidrawmaha/solver/baseline.py`, arrives with the VR-MCCFR change and is
not in this tree yet.
"""

from __future__ import annotations

from .schema import Citation

DEEP_CFR = Citation(
    authors="Brown, N., Lerer, A., Gross, S. & Sandholm, T.",
    year=2019,
    title="Deep Counterfactual Regret Minimization",
    venue="ICML 2019",
    arxiv="1811.00164",
    cited_in="src/drawmaha_solver/deepcfr/fit.py",
)

# Linear CFR and DCFR are both this paper's; CFR+ enters the repo through it as DCFR(∞, −∞, 2).
DISCOUNTED_CFR = Citation(
    authors="Brown, N. & Sandholm, T.",
    year=2019,
    title="Solving Imperfect-Information Games via Discounted Regret Minimization",
    venue="AAAI 2019",
    arxiv="1809.04040",
    cited_in="src/drawmaha_solver/minidrawmaha/solver/regret_rules.py",
)

SINGLE_DEEP_CFR = Citation(
    authors="Steinberger, E.",
    year=2019,
    title="Single Deep Counterfactual Regret Minimization",
    venue="arXiv preprint",
    arxiv="1901.07621",
    cited_in="src/drawmaha_solver/deepcfr/average.py",
)

RTCFR = Citation(
    authors="Meng, L., Zhang, Y., Ge, Z., Yang, S., Ding, T., Li, W., Yang, T., An, B. & Gao, Y.",
    year=2023,
    title="Efficient Last-iterate Convergence Algorithms in Solving Games",
    venue="arXiv preprint",
    arxiv="2308.11256",
    cited_in="src/drawmaha_solver/minidrawmaha/solver/friction.py",
)

# No arXiv listing; read at the University of Alberta poker group's copy of the proceedings paper.
PUBLIC_CHANCE_SAMPLING = Citation(
    authors="Johanson, M., Bard, N., Lanctot, M., Gibson, R. & Bowling, M.",
    year=2012,
    title="Efficient Nash Equilibrium Approximation through Monte Carlo Counterfactual Regret Minimization",
    venue="AAMAS 2012",
    url="https://poker.cs.ualberta.ca/publications/AAMAS12-pcs.pdf",
    cited_in="src/drawmaha_solver/deepcfr/targeting.py",
)

VR_MCCFR = Citation(
    authors="Schmid, M., Burch, N., Lanctot, M., Moravčík, M., Kadlec, R. & Bowling, M.",
    year=2019,
    title="Variance Reduction in Monte Carlo Counterfactual Regret Minimization (VR-MCCFR) for Extensive Form Games using Baselines",
    venue="AAAI 2019",
    arxiv="1809.03057",
)
