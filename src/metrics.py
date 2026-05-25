"""Per-source and aggregate QoS metrics."""
from __future__ import annotations
import math
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence

import networkx as nx

from .algorithms import RoutingResult, RateResult, SolveResult
from .modalities import psnr_from_rate, psnr_with_loss


@dataclass
class Metrics:
    utility: float
    throughput_kbps: float
    acceptance_rate: float
    delay_ms: float
    jitter_ms: float
    pdr: float
    psnr_db: float
    bw_util_pct: float
    fnd_s: float
    runtime_ms: float


# ---------------------------------------------------------------------------
# Hop-level delay model: per-edge delay = frame_time + propagation
# ---------------------------------------------------------------------------

def edge_delay_ms(G: nx.DiGraph, u: int, v: int, frame_bytes: int = 1500) -> float:
    L_kbps = G[u][v]['L_kbps']
    tx_ms = (frame_bytes * 8 * 1000.0) / (L_kbps * 1000.0)        # ms
    prop_ms = (G[u][v]['d_m'] / 3e8) * 1000.0                      # negligible
    return tx_ms + prop_ms


def path_delay_ms(G: nx.DiGraph, path: List[int]) -> float:
    return sum(edge_delay_ms(G, u, v) for u, v in zip(path, path[1:]))


# ---------------------------------------------------------------------------
# Packet delivery ratio approximation -- product of per-link PER
# ---------------------------------------------------------------------------

def link_per(L_kbps: float, load_kbps: float) -> float:
    """Rough PER model: zero at low load, rises sharply as load approaches L."""
    util = max(0.0, min(load_kbps / max(L_kbps, 1e-9), 1.0))
    if util < 0.7:
        return 0.001
    return 0.001 + 0.10 * ((util - 0.7) / 0.3) ** 2


def path_pdr(G: nx.DiGraph, path: List[int], load_kbps: float) -> float:
    pdr = 1.0
    for u, v in zip(path, path[1:]):
        L = G[u][v]['L_kbps']
        pdr *= (1.0 - link_per(L, load_kbps))
    return pdr


# ---------------------------------------------------------------------------
# Network lifetime (first-node-dies, seconds)
# ---------------------------------------------------------------------------

def first_node_dies_s(G: nx.DiGraph, routing: RoutingResult, rates: Dict[int, float]) -> float:
    energy = G.graph['energy']
    drain_per_s = {n: 0.0 for n in G.nodes}      # J/s
    for s, path in routing.paths.items():
        r = rates.get(s, 0.0)
        for u, v in zip(path, path[1:]):
            # transmitter on u
            drain_per_s[u] += G[u][v]['e_tx_J_bit'] * r * 1000.0
            # receiver on v (every internal/sink node)
            drain_per_s[v] += energy.rx_cost_J_per_bit * r * 1000.0
    fnd = math.inf
    for n in G.nodes:
        if drain_per_s[n] <= 0:
            continue
        budget = G.nodes[n]['E_init'] - energy.E_min_J
        if budget <= 0:
            continue
        fnd = min(fnd, budget / drain_per_s[n])
    return float('inf') if fnd == math.inf else fnd


# ---------------------------------------------------------------------------
# Aggregate metrics for one solve result
# ---------------------------------------------------------------------------

def aggregate(G: nx.DiGraph, sources: Sequence, sinks: Sequence[int],
              result: SolveResult, runtime_s: float = 0.0,
              beta_db: float = 15.0) -> Metrics:
    rates = result.rates.rates_kbps
    paths = result.routing.paths
    n_total = len(sources)
    n_admitted = len(rates)
    throughput = sum(rates.values())

    delays, jitters, pdrs, psnrs = [], [], [], []
    for s, r in rates.items():
        path = paths[s]
        d = path_delay_ms(G, path)
        delays.append(d)
        jitters.append(d * 0.15)        # rough jitter model
        pdr = path_pdr(G, path, r)
        pdrs.append(pdr)
        psnrs.append(psnr_with_loss(r, pdr, beta_db))

    delay = sum(delays) / max(len(delays), 1)
    jitter = sum(jitters) / max(len(jitters), 1)
    pdr_mean = sum(pdrs) / max(len(pdrs), 1) if pdrs else 0.0
    psnr_mean = sum(psnrs) / max(len(psnrs), 1) if psnrs else 0.0

    # Bandwidth utilisation
    total_used = 0.0
    total_cap = 0.0
    for u, v in G.edges:
        cap = G[u][v]['L_kbps']
        total_cap += cap
    for s, r in rates.items():
        for u, v in zip(paths[s], paths[s][1:]):
            total_used += r
    bw_util = 100.0 * total_used / max(total_cap, 1e-9)

    fnd = first_node_dies_s(G, result.routing, rates)

    return Metrics(
        utility=result.utility,
        throughput_kbps=throughput,
        acceptance_rate=n_admitted / max(n_total, 1),
        delay_ms=delay,
        jitter_ms=jitter,
        pdr=pdr_mean,
        psnr_db=psnr_mean,
        bw_util_pct=bw_util,
        fnd_s=fnd if fnd != float('inf') else 1e9,
        runtime_ms=runtime_s * 1000.0,
    )
