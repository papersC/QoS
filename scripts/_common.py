"""Shared utilities for run scripts."""
import argparse, os, sys, yaml, csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def load_config():
    with open(ROOT / 'config' / 'default.yaml') as f:
        return yaml.safe_load(f)


def out_path(name: str) -> Path:
    p = ROOT / 'data' / 'raw' / name
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def write_csv(path: Path, rows: list) -> None:
    if not rows:
        return
    keys = list(rows[0].keys())
    with open(path, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    print(f"  wrote {path} ({len(rows)} rows)")


def common_argparser(description: str) -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=description)
    ap.add_argument('--seeds', type=int, default=30, help='number of seeded runs')
    ap.add_argument('--out', type=str, default=None, help='output CSV filename')
    return ap
