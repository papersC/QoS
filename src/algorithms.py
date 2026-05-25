"""HQ-DMVS routing/rate algorithms and MRRA-SP / MRRA-PC baselines.

The objective is the priority-weighted utility
    U = sum_i z_i * P_i * [U_min + (r_i - R_min) * U_step]
"""
from __future__ import annotations
import heapq
import math
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

import networkx as nx


# ---------------------------------------------------------------------------
# Result types
# ---------------------------------------------------------------------------

@dataclass
class RoutingResult:
    paths: Dict[int, List[int]]            # source_id -> path (list of node ids)
    admitted: List[int]                    # admitted source ids
    deferred: List[int]                    # rejected source ids
    intermediate_used: set                 # set of intermediate-relay node ids


@dataclass
class RateResult:
    rates_kbps: Dict[int, float]           # source_id -> assigned rate (kbps)
    iterations: int


@dataclass
class SolveResult:
    routing: RoutingResult
    rates: RateResult
    utility: float


# ---------------------------------------------------------------------------
# Residual-weight link metric (eqn. 4)
# ---------------------------------------------------------------------------

def link_weight(G: nx.DiGraph, u: int, v: int, residual_flow: Dict[Tuple[int, int], float],
                E_residual: Dict[int, float], alpha: float,
                L_max: float, E_max: float, E_min: float) -> float:
    L = G[u][v]['L_kbps']
    used = residual_flow.get((u, v), 0.0)
    bw_slack = max(L - used, 0.0) / max(L_max, 1e-9)
    e_slack = (min(E_residual.get(u, 0.0), E_residual.get(v, 0.0)) - E_min) / max(E_max - E_min, 1e-9)
    e_slack = max(min(e_slack, 1.0), 0.0)
    return alpha * bw_slack + (1.0 - alpha) * e_slack


# ---------------------------------------------------------------------------
# Widest-bottleneck path (max-min, Dijkstra-style with max-heap)
# ---------------------------------------------------------------------------

def widest_bottleneck_path(G: nx.DiGraph, src: int, sinks: Sequence[int],
                           weight_fn) -> Optional[List[int]]:
    """Return the path src -> any sink that maximises the minimum link weight."""
    if src not in G or G.out_degree(src) == 0:
        return None
    best: Dict[int, float] = {src: math.inf}
    prev: Dict[int, int] = {}
    # max-heap via negation
    heap: List[Tuple[float, int]] = [(-math.inf, src)]
    visited = set()
    sinks_set = set(sinks)
    target_reached = None

    while heap:
        neg_bn, u = heapq.heappop(heap)
        if u in visited:
            continue
        visited.add(u)
        if u in sinks_set:
            target_reached = u
            break
        cur_bn = -neg_bn
        for v in G.successors(u):
            if v in visited:
                continue
            w = weight_fn(u, v)
            if w <= 0.0:
                continue
            new_bn = min(cur_bn, w)
            if new_bn > best.get(v, -math.inf):
                best[v] = new_bn
                prev[v] = u
                heapq.heappush(heap, (-new_bn, v))

    if target_reached is None:
        return None
    path = [target_reached]
    while path[-1] != src:
        path.append(prev[path[-1]])
    path.reverse()
    return path


# ---------------------------------------------------------------------------
# HQ-DMVS-R : disjoint multipath routing (Alg. 1)
# ---------------------------------------------------------------------------

def hq_dmvs_r(G: nx.DiGraph,
              sources: Sequence[Tuple[int, int]],   # (node_id, priority)
              sinks: Sequence[int],
              alpha: float = 0.6,
              E_residual: Optional[Dict[int, float]] = None) -> RoutingResult:
    paths: Dict[int, List[int]] = {}
    admitted: List[int] = []
    deferred: List[int] = []
    used_intermediates: set = set()
    residual_flow: Dict[Tuple[int, int], float] = {}

    if E_residual is None:
        E_residual = {n: G.nodes[n].get('E_init', 10.0) for n in G.nodes}
    E_min = G.graph['energy'].E_min_J
    L_max = max((G[u][v]['L_kbps'] for u, v in G.edges), default=1.0)
    E_max = max(E_residual.values()) if E_residual else 1.0

    # Sort sources by decreasing priority (stable so ties keep insertion order)
    ordered = sorted(sources, key=lambda sp: -sp[1])

    for src, _prio in ordered:
        # Build a residual view excluding already-used intermediate relays
        def weight_fn(u, v, _src=src):
            # forbid going through used intermediates (but allow the source itself
            # to leave, and allow the sink to be reached)
            if (u != _src and u in used_intermediates) or v in used_intermediates:
                return 0.0
            if E_residual.get(u, 0.0) < E_min or E_residual.get(v, 0.0) < E_min:
                return 0.0
            return link_weight(G, u, v, residual_flow, E_residual, alpha, L_max, E_max, E_min)

        path = widest_bottleneck_path(G, src, sinks, weight_fn)
        if path is None or len(path) < 2:
            deferred.append(src)
            continue
        paths[src] = path
        admitted.append(src)
        for v in path[1:-1]:
            used_intermediates.add(v)

    return RoutingResult(paths=paths, admitted=admitted, deferred=deferred,
                         intermediate_used=used_intermediates)


# ---------------------------------------------------------------------------
# HQ-DMVS-A : priority-driven greedy rate assignment (Alg. 2)
# ---------------------------------------------------------------------------

def hq_dmvs_a(G: nx.DiGraph, routing: RoutingResult,
              priorities: Dict[int, int],
              R_min: float = 100.0, W_max: float = 1024.0, delta: float = 32.0,
              C_node: Optional[Dict[int, float]] = None) -> RateResult:
    if C_node is None:
        C_node = {n: G.nodes[n].get('C_kbps', float('inf')) for n in G.nodes}
    rates = {s: R_min for s in routing.admitted}
    link_used = {(u, v): 0.0 for u, v in G.edges}
    node_used = {n: 0.0 for n in G.nodes}

    # Initial admission load
    for s in routing.admitted:
        for u, v in zip(routing.paths[s], routing.paths[s][1:]):
            link_used[(u, v)] += R_min
            node_used[u] += R_min

    # Drop sources whose initial admission already infeasible
    feasible: List[int] = []
    for s in list(routing.admitted):
        path = routing.paths[s]
        ok = all(link_used[(u, v)] <= G[u][v]['L_kbps'] for u, v in zip(path, path[1:])) \
             and all(node_used[u] <= C_node[u] for u in path[:-1])
        if ok:
            feasible.append(s)
        else:
            # unwind
            for u, v in zip(path, path[1:]):
                link_used[(u, v)] -= R_min
                node_used[u] -= R_min
            rates.pop(s, None)
    routing.admitted = feasible

    def slack(s: int) -> float:
        path = routing.paths[s]
        lk = min(G[u][v]['L_kbps'] - link_used[(u, v)] for u, v in zip(path, path[1:]))
        nd = min(C_node[u] - node_used[u] for u in path[:-1])
        return min(W_max - rates[s], lk, nd)

    iterations = 0
    while True:
        iterations += 1
        deltas = [(priorities.get(s, 1) * slack(s), s) for s in routing.admitted]
        if not deltas:
            break
        deltas.sort(reverse=True)
        score, s_star = deltas[0]
        if score <= 0:
            break
        step = min(delta, slack(s_star))
        if step <= 0:
            break
        rates[s_star] += step
        for u, v in zip(routing.paths[s_star], routing.paths[s_star][1:]):
            link_used[(u, v)] += step
            node_used[u] += step
        if all(rates[s] >= W_max for s in routing.admitted):
            break
        if iterations > 20000:
            break  # safety
    return RateResult(rates_kbps=rates, iterations=iterations)


# ---------------------------------------------------------------------------
# Utility (eqn. 1)
# ---------------------------------------------------------------------------

def compute_utility(rates: Dict[int, float], priorities: Dict[int, int],
                    R_min: float, U_min: float, U_step: float) -> float:
    return sum(priorities.get(s, 1) * (U_min + (r - R_min) * U_step)
               for s, r in rates.items())


# ---------------------------------------------------------------------------
# Baseline: MRRA-SP (shortest-hop path, no disjointness, no energy weight)
# ---------------------------------------------------------------------------

def mrra_sp(G: nx.DiGraph, sources: Sequence[Tuple[int, int]],
            sinks: Sequence[int]) -> RoutingResult:
    paths: Dict[int, List[int]] = {}
    admitted: List[int] = []
    deferred: List[int] = []
    used_intermediates: set = set()
    for src, _prio in sorted(sources, key=lambda sp: -sp[1]):
        best = None
        for sink in sinks:
            try:
                p = nx.shortest_path(G, src, sink)
            except nx.NetworkXNoPath:
                continue
            if best is None or len(p) < len(best):
                best = p
        if best is None:
            deferred.append(src)
            continue
        paths[src] = best
        admitted.append(src)
        for v in best[1:-1]:
            used_intermediates.add(v)
    return RoutingResult(paths=paths, admitted=admitted, deferred=deferred,
                         intermediate_used=used_intermediates)


# ---------------------------------------------------------------------------
# Baseline: MRRA-PC (path-capacity = widest bandwidth path, ignores energy)
# ---------------------------------------------------------------------------

def mrra_pc(G: nx.DiGraph, sources: Sequence[Tuple[int, int]],
            sinks: Sequence[int]) -> RoutingResult:
    paths: Dict[int, List[int]] = {}
    admitted: List[int] = []
    deferred: List[int] = []
    used_intermediates: set = set()
    residual_flow: Dict[Tuple[int, int], float] = {}
    L_max = max((G[u][v]['L_kbps'] for u, v in G.edges), default=1.0)
    for src, _prio in sorted(sources, key=lambda sp: -sp[1]):
        def w(u, v):
            return max(G[u][v]['L_kbps'] - residual_flow.get((u, v), 0.0), 0.0) / L_max
        p = widest_bottleneck_path(G, src, sinks, w)
        if p is None:
            deferred.append(src)
            continue
        paths[src] = p
        admitted.append(src)
        for v in p[1:-1]:
            used_intermediates.add(v)
    return RoutingResult(paths=paths, admitted=admitted, deferred=deferred,
                         intermediate_used=used_intermediates)


# ---------------------------------------------------------------------------
# End-to-end solve helper
# ---------------------------------------------------------------------------

def solve_hq_dmvs(G: nx.DiGraph, sources: Sequence[Tuple[int, int]], sinks: Sequence[int],
                  *, alpha: float = 0.6, R_min: float = 100.0, W_max: float = 1024.0,
                  delta: float = 32.0, U_min: float = 1.0,
                  U_step: Optional[float] = None) -> SolveResult:
    if U_step is None:
        U_step = 1.0 / max(W_max - R_min, 1e-9)
    routing = hq_dmvs_r(G, sources, sinks, alpha=alpha)
    priorities = {s: p for s, p in sources}
    rates = hq_dmvs_a(G, routing, priorities, R_min=R_min, W_max=W_max, delta=delta)
    util = compute_utility(rates.rates_kbps, priorities, R_min, U_min, U_step)
    return SolveResult(routing=routing, rates=rates, utility=util)


def solve_baseline(G: nx.DiGraph, sources: Sequence[Tuple[int, int]], sinks: Sequence[int],
                   baseline: str, *, R_min: float = 100.0, W_max: float = 1024.0,
                   delta: float = 32.0, U_min: float = 1.0,
                   U_step: Optional[float] = None) -> SolveResult:
    if U_step is None:
        U_step = 1.0 / max(W_max - R_min, 1e-9)
    if baseline == 'mrra_sp':
        routing = mrra_sp(G, sources, sinks)
    elif baseline == 'mrra_pc':
        routing = mrra_pc(G, sources, sinks)
    else:
        raise ValueError(f"unknown baseline {baseline}")
    priorities = {s: p for s, p in sources}
    rates = hq_dmvs_a(G, routing, priorities, R_min=R_min, W_max=W_max, delta=delta)
    util = compute_utility(rates.rates_kbps, priorities, R_min, U_min, U_step)
    return SolveResult(routing=routing, rates=rates, utility=util)
