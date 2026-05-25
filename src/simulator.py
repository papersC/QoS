"""Convenience driver: build topology, choose sources, solve with each method."""
from __future__ import annotations
import time
from dataclasses import dataclass, asdict
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

from .topology import generate_topology, select_sources, PHYParams, EnergyParams
from .algorithms import solve_hq_dmvs, solve_baseline
from .milp import solve_jarr
from .metrics import aggregate, Metrics


@dataclass
class RunResult:
    method: str
    seed: int
    V: int
    num_sources: int
    alpha: float
    delta_kbps: float
    metrics: Metrics

    def as_dict(self) -> Dict:
        out = {'method': self.method, 'seed': self.seed, 'V': self.V,
               'num_sources': self.num_sources, 'alpha': self.alpha,
               'delta_kbps': self.delta_kbps}
        out.update(asdict(self.metrics))
        return out


def run_one(*, seed: int, V: int = 50, T: int = 2, avg_degree: float = 7.0,
            num_sources: int = 20, alpha: float = 0.6, delta_kbps: float = 32.0,
            R_min: float = 100.0, W_max: float = 1024.0,
            methods: Sequence[str] = ('hq_dmvs', 'mrra_pc', 'mrra_sp'),
            run_milp: bool = False, milp_time_limit_s: float = 60.0,
            high_priority_fraction: float = 0.30,
            priorities: Tuple[int, int] = (1, 3)) -> List[RunResult]:
    G = generate_topology(V=V, T=T, avg_degree=avg_degree, seed=seed)
    rng = np.random.default_rng(seed)
    sources = select_sources(G, num_sources, rng,
                             high_priority_fraction=high_priority_fraction,
                             priorities=priorities)
    sinks = G.graph['sinks']
    results: List[RunResult] = []

    if 'hq_dmvs' in methods:
        t0 = time.time()
        sr = solve_hq_dmvs(G, sources, sinks, alpha=alpha,
                           R_min=R_min, W_max=W_max, delta=delta_kbps)
        rt = time.time() - t0
        m = aggregate(G, sources, sinks, sr, runtime_s=rt)
        results.append(RunResult('hq_dmvs', seed, V, num_sources, alpha, delta_kbps, m))

    if 'mrra_sp' in methods:
        t0 = time.time()
        sr = solve_baseline(G, sources, sinks, 'mrra_sp',
                            R_min=R_min, W_max=W_max, delta=delta_kbps)
        rt = time.time() - t0
        m = aggregate(G, sources, sinks, sr, runtime_s=rt)
        results.append(RunResult('mrra_sp', seed, V, num_sources, alpha, delta_kbps, m))

    if 'mrra_pc' in methods:
        t0 = time.time()
        sr = solve_baseline(G, sources, sinks, 'mrra_pc',
                            R_min=R_min, W_max=W_max, delta=delta_kbps)
        rt = time.time() - t0
        m = aggregate(G, sources, sinks, sr, runtime_s=rt)
        results.append(RunResult('mrra_pc', seed, V, num_sources, alpha, delta_kbps, m))

    if run_milp:
        milp_res = solve_jarr(G, sources, sinks, R_min=R_min, W_max=W_max,
                              time_limit_s=milp_time_limit_s)
        # Wrap MILP result into the same shape as the heuristic SolveResult
        from .algorithms import RoutingResult, RateResult, SolveResult
        routing = RoutingResult(paths=milp_res.paths, admitted=milp_res.admitted,
                                deferred=[], intermediate_used=set())
        rates = RateResult(rates_kbps=milp_res.rates_kbps, iterations=0)
        sr = SolveResult(routing=routing, rates=rates, utility=milp_res.utility)
        m = aggregate(G, sources, sinks, sr, runtime_s=milp_res.runtime_s)
        results.append(RunResult('milp', seed, V, num_sources, alpha, delta_kbps, m))

    return results
