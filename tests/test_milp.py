import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import numpy as np
from src.topology import generate_topology, select_sources
from src.milp import solve_jarr
from src.algorithms import solve_hq_dmvs


def test_milp_dominates_heuristic_small():
    """On a small instance the MILP should be at least as good as HQ-DMVS."""
    G = generate_topology(V=18, T=2, avg_degree=5, seed=4)
    rng = np.random.default_rng(4)
    srcs = select_sources(G, 6, rng)
    hq = solve_hq_dmvs(G, srcs, G.graph['sinks'])
    milp = solve_jarr(G, srcs, G.graph['sinks'], time_limit_s=30.0)
    assert milp.utility >= hq.utility - 1e-3, f"MILP {milp.utility} < HQ {hq.utility}"
