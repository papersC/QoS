"""Reproduce Fig 2: sweep number of sources from 5 to 30."""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import common_argparser, load_config, out_path, write_csv, ROOT
sys.path.insert(0, str(ROOT))
from src.simulator import run_one


def main():
    ap = common_argparser("Figure: utility/PSNR/delay/FND vs #sources")
    ap.add_argument('--milp', action='store_true')
    args = ap.parse_args()
    cfg = load_config()
    rows = []
    t0 = time.time()
    for ns in [5, 10, 15, 20, 25, 30]:
        for seed in range(1, args.seeds + 1):
            for r in run_one(seed=seed, V=50, num_sources=ns,
                             alpha=cfg['algorithm']['alpha'],
                             delta_kbps=cfg['algorithm']['delta_kbps'],
                             R_min=cfg['traffic']['R_min_kbps'],
                             W_max=cfg['traffic']['W_max_kbps'],
                             run_milp=args.milp,
                             milp_time_limit_s=cfg['milp']['time_limit_s']):
                rows.append(r.as_dict())
        print(f"  num_sources={ns} done ({time.time()-t0:.1f}s)")
    write_csv(out_path(args.out or 'sources_sweep.csv'), rows)


if __name__ == '__main__':
    main()
