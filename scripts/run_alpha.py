"""Reproduce Fig 3a: sensitivity to alpha (utility vs FND trade-off)."""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import common_argparser, load_config, out_path, write_csv, ROOT
sys.path.insert(0, str(ROOT))
from src.simulator import run_one


def main():
    ap = common_argparser("Figure: alpha-sensitivity")
    args = ap.parse_args()
    cfg = load_config()
    rows = []
    t0 = time.time()
    for alpha in [0.0, 0.2, 0.4, 0.6, 0.8, 1.0]:
        for seed in range(1, args.seeds + 1):
            for r in run_one(seed=seed, V=50, num_sources=20, alpha=alpha,
                             methods=('hq_dmvs',),
                             delta_kbps=cfg['algorithm']['delta_kbps'],
                             R_min=cfg['traffic']['R_min_kbps'],
                             W_max=cfg['traffic']['W_max_kbps']):
                rows.append(r.as_dict())
        print(f"  alpha={alpha} done ({time.time()-t0:.1f}s)")
    write_csv(out_path(args.out or 'alpha_sweep.csv'), rows)


if __name__ == '__main__':
    main()
