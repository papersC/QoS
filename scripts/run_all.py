"""Run every reproduction script in sequence."""
import argparse, subprocess, sys
from pathlib import Path

SCRIPTS = ['run_summary.py', 'run_sources.py', 'run_density.py',
           'run_priority.py', 'run_alpha.py', 'run_scalability.py']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seeds', type=int, default=30)
    ap.add_argument('--milp', action='store_true', help='include MILP runs')
    args = ap.parse_args()
    root = Path(__file__).resolve().parent
    for s in SCRIPTS:
        cmd = [sys.executable, str(root / s), '--seeds', str(args.seeds)]
        if args.milp and s in {'run_summary.py', 'run_sources.py'}:
            cmd.append('--milp')
        print('\n==>', ' '.join(cmd))
        subprocess.check_call(cmd)
    if args.milp:
        subprocess.check_call([sys.executable, str(root / 'run_cpu_times.py'), '--seeds', str(args.seeds)])


if __name__ == '__main__':
    main()
