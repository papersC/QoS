"""Reproduce Table 5: effect of average node degree."""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import common_argparser, load_config, out_path, write_csv, ROOT
sys.path.insert(0, str(ROOT))
from src.simulator import run_one


def main():
    ap = common_argparser("Table 5 -- effect of average node degree")
    args = ap.parse_args()
    cfg = load_config()
    rows = []
    t0 = time.time()
    for deg in [3, 5, 7, 10, 13]:
        for seed in range(1, args.seeds + 1):
            for r in run_one(seed=seed, V=50, avg_degree=deg, num_sources=20,
                             alpha=cfg['algorithm']['alpha'],
                             delta_kbps=cfg['algorithm']['delta_kbps']):
                rows.append(r.as_dict())
        print(f"  deg={deg} done ({time.time()-t0:.1f}s)")
    write_csv(out_path(args.out or 'density.csv'), rows)


if __name__ == '__main__':
    main()
