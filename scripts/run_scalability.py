"""Reproduce Fig 3b: HQ-DMVS runtime and PDR at |V| up to 200."""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import common_argparser, load_config, out_path, write_csv, ROOT
sys.path.insert(0, str(ROOT))
from src.simulator import run_one


def main():
    ap = common_argparser("Figure: scalability of HQ-DMVS (no MILP)")
    args = ap.parse_args()
    cfg = load_config()
    rows = []
    t0 = time.time()
    for V in [50, 100, 150, 200]:
        for seed in range(1, args.seeds + 1):
            for r in run_one(seed=seed, V=V, num_sources=min(20, V // 3),
                             methods=('hq_dmvs',),
                             alpha=cfg['algorithm']['alpha'],
                             delta_kbps=cfg['algorithm']['delta_kbps'],
                             R_min=cfg['traffic']['R_min_kbps'],
                             W_max=cfg['traffic']['W_max_kbps']):
                rows.append(r.as_dict())
        print(f"  V={V} done ({time.time()-t0:.1f}s)")
    write_csv(out_path(args.out or 'scalability.csv'), rows)


if __name__ == '__main__':
    main()
