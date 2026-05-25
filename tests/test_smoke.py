"""End-to-end smoke test: build a small topology, run all methods, sanity-check."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from src.simulator import run_one


def test_smoke_runs():
    results = run_one(seed=1, V=20, T=2, avg_degree=5, num_sources=8,
                      run_milp=True, milp_time_limit_s=30.0)
    methods = {r.method for r in results}
    assert methods == {'hq_dmvs', 'mrra_sp', 'mrra_pc', 'milp'}, methods
    for r in results:
        assert r.metrics.utility >= 0
        assert 0.0 <= r.metrics.pdr <= 1.0
        assert r.metrics.delay_ms >= 0
        assert r.metrics.fnd_s > 0
    hq = next(r for r in results if r.method == 'hq_dmvs')
    sp = next(r for r in results if r.method == 'mrra_sp')
    # HQ-DMVS should not be worse than MRRA-SP on utility for this small instance
    assert hq.metrics.utility >= sp.metrics.utility * 0.9


def test_disjointness():
    """Routing returned by hq_dmvs_r must have node-disjoint intermediates."""
    from src.topology import generate_topology, select_sources
    from src.algorithms import hq_dmvs_r
    import numpy as np
    G = generate_topology(V=30, T=2, avg_degree=6, seed=7)
    rng = np.random.default_rng(7)
    srcs = select_sources(G, 10, rng)
    res = hq_dmvs_r(G, srcs, G.graph['sinks'])
    seen = set()
    for s, path in res.paths.items():
        intermediates = set(path[1:-1])
        assert seen.isdisjoint(intermediates), f"shared intermediates between paths: {seen & intermediates}"
        seen |= intermediates


if __name__ == '__main__':
    test_smoke_runs()
    test_disjointness()
    print("OK")
