"""Reproduce Table 2: summary metrics at |V|=50 with 20 sources."""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import common_argparser, load_config, out_path, write_csv, ROOT
sys.path.insert(0, str(ROOT))
from src.simulator import run_one


def main():
    ap = common_argparser("Table 2 -- summary metrics at |V|=50, 20 sources")
    ap.add_argument('--milp', action='store_true', help='also run MILP (slow)')
    args = ap.parse_args()
    cfg = load_config()
    rows = []
    t0 = time.time()
    for seed in range(1, args.seeds + 1):
        for r in run_one(seed=seed, V=50, T=2, avg_degree=7, num_sources=20,
                         alpha=cfg['algorithm']['alpha'],
                         delta_kbps=cfg['algorithm']['delta_kbps'],
                         R_min=cfg['traffic']['R_min_kbps'],
                         W_max=cfg['traffic']['W_max_kbps'],
                         high_priority_fraction=cfg['traffic']['high_priority_fraction'],
                         priorities=tuple(cfg['traffic']['priorities']),
                         run_milp=args.milp,
                         milp_time_limit_s=cfg['milp']['time_limit_s']):
            rows.append(r.as_dict())
        print(f"  seed {seed}/{args.seeds}  ({time.time()-t0:.1f}s)")
    write_csv(out_path(args.out or 'summary.csv'), rows)


if __name__ == '__main__':
    main()
