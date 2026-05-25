"""Reproduce Table 6: priority-weighted utility for various (rho_P, f_H)."""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import common_argparser, load_config, out_path, write_csv, ROOT
sys.path.insert(0, str(ROOT))
from src.simulator import run_one


def main():
    ap = common_argparser("Table 6 -- priority mix sensitivity")
    args = ap.parse_args()
    cfg = load_config()
    rows = []
    t0 = time.time()
    for rho_P in [1, 2, 3, 5, 7]:
        for f_H in [0.1, 0.3, 0.5, 0.7, 0.9]:
            for seed in range(1, args.seeds + 1):
                for r in run_one(seed=seed, V=50, num_sources=20,
                                 alpha=cfg['algorithm']['alpha'],
                                 delta_kbps=cfg['algorithm']['delta_kbps'],
                                 high_priority_fraction=f_H,
                                 priorities=(1, rho_P)):
                    d = r.as_dict()
                    d.update({'rho_P': rho_P, 'f_H': f_H})
                    rows.append(d)
            print(f"  rho_P={rho_P} f_H={f_H} done ({time.time()-t0:.1f}s)")
    write_csv(out_path(args.out or 'priority_mix.csv'), rows)


if __name__ == '__main__':
    main()
