"""Exact MILP for the joint admission / routing / rate (JARR) problem.

We use PuLP with the bundled CBC solver. CPLEX users should refer to
ampl/jarr.mod for the parallel AMPL formulation.
"""
from __future__ import annotations
import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

import networkx as nx
import pulp


@dataclass
class MILPResult:
    status: str
    utility: float
    runtime_s: float
    admitted: List[int]
    paths: Dict[int, List[int]]
    rates_kbps: Dict[int, float]
    flows: Dict[Tuple[int, int], float]


def solve_jarr(G: nx.DiGraph,
               sources: Sequence[Tuple[int, int]],
               sinks: Sequence[int],
               *, R_min: float = 100.0, W_max: float = 1024.0,
               U_min: float = 1.0, U_step: Optional[float] = None,
               time_limit_s: float = 600.0, mip_gap: float = 1e-3,
               solver: str = 'cbc') -> MILPResult:
    """Solve the JARR MILP.

    Returns admitted set, paths, per-source rates and flows.
    """
    if U_step is None:
        U_step = 1.0 / max(W_max - R_min, 1e-9)

    V = list(G.nodes)
    E = list(G.edges)
    Vs = [s for s, _ in sources]
    P = {s: p for s, p in sources}
    sink_set = set(sinks)

    energy = G.graph['energy']
    E_init = {n: G.nodes[n].get('E_init', energy.E_init_J) for n in V}
    E_min = energy.E_min_J
    e_rx = energy.rx_cost_J_per_bit
    L = {(u, v): G[u][v]['L_kbps'] for u, v in E}
    C = {n: G.nodes[n].get('C_kbps', max(L.values())) for n in V}
    e_tx_uv = {(u, v): G[u][v]['e_tx_J_bit'] for u, v in E}

    prob = pulp.LpProblem("JARR", pulp.LpMaximize)

    z = {i: pulp.LpVariable(f"z_{i}", cat='Binary') for i in Vs}
    x = {(u, v): pulp.LpVariable(f"x_{u}_{v}", cat='Binary') for u, v in E}
    r = {i: pulp.LpVariable(f"r_{i}", lowBound=0, upBound=W_max) for i in Vs}
    y = {(u, v): pulp.LpVariable(f"y_{u}_{v}", lowBound=0, upBound=L[(u, v)]) for u, v in E}

    # Objective: utility (linearised: u = z*U_min*P + (r - R_min*z)*U_step*P)
    prob += pulp.lpSum(P[i] * U_min * z[i] for i in Vs) \
            + pulp.lpSum(P[i] * U_step * (r[i] - R_min * z[i]) for i in Vs)

    # (c:rate-accept)
    for i in Vs:
        prob += r[i] >= R_min * z[i]
        prob += r[i] <= W_max * z[i]

    # (c:node-disjoint): out-degree <= 1 on non-sink nodes
    for n in V:
        if n in sink_set:
            continue
        prob += pulp.lpSum(x[(n, v)] for v in G.successors(n) if (n, v) in x) <= 1

    # (c:flow): conservation
    for n in V:
        in_flow = pulp.lpSum(y[(u, n)] for u in G.predecessors(n) if (u, n) in y)
        out_flow = pulp.lpSum(y[(n, v)] for v in G.successors(n) if (n, v) in y)
        if n in sink_set:
            prob += out_flow == 0
        else:
            r_in = r[n] if n in Vs else 0
            prob += out_flow == r_in + in_flow

    # (c:linkcap) is already encoded via the upper bound on y, but also tied to x
    for u, v in E:
        prob += y[(u, v)] <= L[(u, v)] * x[(u, v)]

    # (c:nodecap)
    for n in V:
        if G.out_degree(n) > 0:
            prob += pulp.lpSum(y[(n, v)] for v in G.successors(n) if (n, v) in y) <= C[n]

    # (c:connect): admitted source must have an outgoing edge
    for i in Vs:
        prob += pulp.lpSum(x[(i, v)] for v in G.successors(i) if (i, v) in x) >= z[i]

    # (c:energy): per-second residual energy bound
    # E_i >= E_min + e_rx * sum_in y_ji + sum_out e_tx_uv * y_ij
    # since y is per-second bit-rate (kbps), convert: bits per second = y_kbps * 1000
    for n in V:
        in_y = pulp.lpSum(y[(u, n)] for u in G.predecessors(n) if (u, n) in y)
        out_y = pulp.lpSum(e_tx_uv[(n, v)] * y[(n, v)] for v in G.successors(n) if (n, v) in y)
        # Convert kbps to bits/s by *1000
        prob += E_init[n] >= E_min + 1000.0 * e_rx * in_y + 1000.0 * out_y

    # Solve
    if solver == 'cbc':
        solver_obj = pulp.PULP_CBC_CMD(timeLimit=time_limit_s, gapRel=mip_gap, msg=False)
    elif solver == 'cplex':
        solver_obj = pulp.CPLEX_CMD(timeLimit=time_limit_s, gapRel=mip_gap, msg=False)
    else:
        raise ValueError(f"unknown solver {solver}")

    t0 = time.time()
    status_code = prob.solve(solver_obj)
    runtime = time.time() - t0
    status = pulp.LpStatus[status_code]

    admitted = [i for i in Vs if z[i].value() and z[i].value() > 0.5]
    rates = {i: float(r[i].value() or 0.0) for i in admitted}
    flows = {(u, v): float(y[(u, v)].value() or 0.0) for u, v in E
             if y[(u, v)].value() and y[(u, v)].value() > 1e-6}

    # Reconstruct paths from x
    paths: Dict[int, List[int]] = {}
    for i in admitted:
        # find a chain of selected edges from i to a sink
        path = [i]
        cur = i
        guard = 0
        while cur not in sink_set and guard < len(V):
            guard += 1
            nxt = None
            for v in G.successors(cur):
                if (cur, v) in x and x[(cur, v)].value() and x[(cur, v)].value() > 0.5:
                    nxt = v
                    break
            if nxt is None:
                break
            path.append(nxt)
            cur = nxt
        if cur in sink_set:
            paths[i] = path

    util = pulp.value(prob.objective) or 0.0
    return MILPResult(status=status, utility=float(util), runtime_s=runtime,
                      admitted=admitted, paths=paths, rates_kbps=rates, flows=flows)
