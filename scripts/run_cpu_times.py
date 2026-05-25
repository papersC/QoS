"""Reproduce Table 4: CPU times for solving the MILP at various |V|."""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import common_argparser, load_config, out_path, write_csv, ROOT
sys.path.insert(0, str(ROOT))
from src.topology import generate_topology, select_sources
from src.milp import solve_jarr
import numpy as np


def main():
    ap = common_argparser("Table 4 -- MILP CPU times")
    args = ap.parse_args()
    cfg = load_config()
    rows = []
    for V in [20, 30, 40, 50]:
        for seed in range(1, args.seeds + 1):
            G = generate_topology(V=V, T=2, avg_degree=min(7, V//3), seed=seed)
            rng = np.random.default_rng(seed)
            srcs = select_sources(G, min(V // 2, 20), rng)
            res = solve_jarr(G, srcs, G.graph['sinks'],
                             R_min=cfg['traffic']['R_min_kbps'],
                             W_max=cfg['traffic']['W_max_kbps'],
                             time_limit_s=cfg['milp']['time_limit_s'])
            rows.append({'V': V, 'E': len(G.edges), 'avg_deg': len(G.edges)/V,
                         'seed': seed, 'status': res.status,
                         'utility': res.utility, 'time_s': res.runtime_s})
            print(f"  V={V} seed={seed}  {res.status}  util={res.utility:.2f}  t={res.runtime_s:.2f}s")
    write_csv(out_path(args.out or 'cpu_times.csv'), rows)


if __name__ == '__main__':
    main()
