import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import numpy as np
from src.topology import generate_topology, select_sources


def test_generate_connected():
    G = generate_topology(V=30, T=2, avg_degree=6, seed=1)
    assert G.number_of_nodes() == 30
    assert G.graph['sinks']
    assert len(G.graph['sinks']) == 2
    avg_out = sum(d for _, d in G.out_degree()) / 30
    assert 3 < avg_out < 12, f"avg out-degree {avg_out} not near target 6"


def test_select_sources_priorities():
    G = generate_topology(V=30, T=2, avg_degree=6, seed=2)
    rng = np.random.default_rng(2)
    srcs = select_sources(G, 12, rng, high_priority_fraction=0.30, priorities=(1, 3))
    assert len(srcs) == 12
    priorities = [p for _, p in srcs]
    n_high = sum(1 for p in priorities if p == 3)
    assert 3 <= n_high <= 5, n_high
    assert all(G.nodes[s]['role'] == 'source' for s, _ in srcs)
