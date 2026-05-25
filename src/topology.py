"""Random geometric graph topology + first-order radio energy model.

Reproduces Sec. 6.1 of the paper:
  - nodes placed uniformly at random in a 1000x1000 m^2 square
  - log-distance path loss with eta=3.0, log-normal shadowing sigma=4 dB
  - link capacity = Shannon rate clipped to [1, 11] Mbps
  - Heinzelman first-order radio: e_tx + eps_amp * d^2, e_rx
"""
from __future__ import annotations
import math
from dataclasses import dataclass
from typing import Dict, Iterable, List, Tuple

import networkx as nx
import numpy as np


@dataclass
class PHYParams:
    eta: float = 3.0
    shadowing_sigma_db: float = 4.0
    phy_max_mbps: float = 11.0
    phy_min_mbps: float = 1.0
    # Reference path-loss at d0 = 1 m, derived for f = 2.4 GHz
    pl0_db: float = 40.0
    tx_power_dbm: float = 15.0
    noise_floor_dbm: float = -95.0
    bandwidth_hz: float = 20e6


@dataclass
class EnergyParams:
    e_tx_nj_per_bit: float = 50.0
    e_rx_nj_per_bit: float = 50.0
    eps_amp_pj_per_bit_per_m2: float = 10.0
    E_init_J: float = 10.0
    E_min_frac: float = 0.1

    @property
    def E_min_J(self) -> float:
        return self.E_min_frac * self.E_init_J

    def tx_cost_J_per_bit(self, d_m: float) -> float:
        return (self.e_tx_nj_per_bit * 1e-9) + (self.eps_amp_pj_per_bit_per_m2 * 1e-12) * (d_m ** 2)

    @property
    def rx_cost_J_per_bit(self) -> float:
        return self.e_rx_nj_per_bit * 1e-9


def _range_for_avg_degree(V: int, area_m: float, target_avg_deg: float) -> float:
    """Pick the transmission range so a uniform RGG has the requested mean degree."""
    density = V / (area_m ** 2)
    return math.sqrt(target_avg_deg / (math.pi * density))


def _link_capacity_mbps(d_m: float, phy: PHYParams, rng: np.random.Generator) -> float:
    pl_db = phy.pl0_db + 10.0 * phy.eta * math.log10(max(d_m, 1.0))
    pl_db += rng.normal(0.0, phy.shadowing_sigma_db)
    rx_power_dbm = phy.tx_power_dbm - pl_db
    snr_db = rx_power_dbm - phy.noise_floor_dbm
    snr_lin = 10 ** (snr_db / 10.0)
    shannon_bps = phy.bandwidth_hz * math.log2(1.0 + max(snr_lin, 1e-6))
    return float(np.clip(shannon_bps / 1e6, phy.phy_min_mbps, phy.phy_max_mbps))


def generate_topology(
    V: int,
    T: int = 2,
    avg_degree: float = 7.0,
    area_m: float = 1000.0,
    seed: int = 1,
    phy: PHYParams | None = None,
    energy: EnergyParams | None = None,
    max_attempts: int = 50,
) -> nx.DiGraph:
    """Generate a random geometric graph with PHY/energy metadata.

    Returns a directed NetworkX graph G with node attributes:
      pos    : (x, y) in metres
      E_init : initial energy in J
      C_kbps : node forwarding capacity in kbps (sum of incident link caps capped at PHY)
      role   : 'source' | 'relay' | 'sink'
    and edge attributes:
      d_m       : distance in metres
      L_kbps    : link capacity in kbps
      e_tx_J_bit: per-bit Tx cost on this edge
    """
    phy = phy or PHYParams()
    energy = energy or EnergyParams()
    rng = np.random.default_rng(seed)
    r = _range_for_avg_degree(V, area_m, avg_degree)

    for attempt in range(max_attempts):
        positions = rng.uniform(0.0, area_m, size=(V, 2))
        G = nx.DiGraph()
        for i, (x, y) in enumerate(positions):
            G.add_node(int(i), pos=(float(x), float(y)),
                       E_init=energy.E_init_J, role='relay')

        for i in range(V):
            xi, yi = positions[i]
            for j in range(V):
                if i == j:
                    continue
                d = math.hypot(positions[j, 0] - xi, positions[j, 1] - yi)
                if d <= r:
                    cap_mbps = _link_capacity_mbps(d, phy, rng)
                    L_kbps = cap_mbps * 1000.0
                    G.add_edge(int(i), int(j),
                               d_m=float(d),
                               L_kbps=float(L_kbps),
                               e_tx_J_bit=float(energy.tx_cost_J_per_bit(d)))

        # Reject disconnected topologies; pick sinks as nodes with most outgoing edges
        if nx.is_weakly_connected(G):
            break
    else:
        raise RuntimeError(f"Could not generate a connected RGG after {max_attempts} attempts")

    # Sinks: top-T nodes by out-degree
    sinks = sorted(G.nodes, key=lambda n: -G.out_degree(n))[:T]
    for s in sinks:
        G.nodes[s]['role'] = 'sink'

    # Node forwarding capacity = max outgoing link capacity (clipped to PHY)
    for n in G.nodes:
        out_caps = [G[n][m]['L_kbps'] for m in G.successors(n)]
        G.nodes[n]['C_kbps'] = max(out_caps) if out_caps else phy.phy_min_mbps * 1000.0

    G.graph['sinks'] = sinks
    G.graph['avg_degree'] = avg_degree
    G.graph['V'] = V
    G.graph['T'] = T
    G.graph['area_m'] = area_m
    G.graph['phy'] = phy
    G.graph['energy'] = energy
    G.graph['seed'] = seed
    return G


def select_sources(G: nx.DiGraph, num_sources: int, rng: np.random.Generator,
                   high_priority_fraction: float = 0.30,
                   priorities: Tuple[int, int] = (1, 3)) -> List[Tuple[int, int]]:
    """Select source nodes uniformly at random from non-sink nodes and assign priorities.

    Returns list of (node_id, priority) pairs.
    """
    candidates = [n for n in G.nodes if G.nodes[n]['role'] != 'sink']
    chosen = rng.choice(candidates, size=min(num_sources, len(candidates)), replace=False)
    n_high = int(round(high_priority_fraction * len(chosen)))
    out = []
    for k, node in enumerate(chosen):
        p = priorities[1] if k < n_high else priorities[0]
        out.append((int(node), int(p)))
        G.nodes[int(node)]['role'] = 'source'
        G.nodes[int(node)]['priority'] = int(p)
    return out
