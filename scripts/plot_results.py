"""Render the paper's figures from data/raw/*.csv into results/figures/."""
import sys, os
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / 'data' / 'raw'
OUT = ROOT / 'results' / 'figures'
OUT.mkdir(parents=True, exist_ok=True)


def _ci(df, by, col):
    g = df.groupby(by)[col]
    mean = g.mean()
    sem  = g.sem() * 1.96
    return mean, sem


def fig_sources():
    p = RAW / 'sources_sweep.csv'
    if not p.exists():
        print(f"  skip (no {p})"); return
    df = pd.read_csv(p)
    fig, axes = plt.subplots(2, 2, figsize=(8, 6))
    metrics = [('utility', 'Aggregate utility'),
               ('psnr_db', 'PSNR (dB)'),
               ('delay_ms', 'End-to-end delay (ms)'),
               ('fnd_s', 'First-node-dies (s)')]
    for ax, (col, title) in zip(axes.flat, metrics):
        for method in ['milp', 'hq_dmvs', 'mrra_pc', 'mrra_sp']:
            sub = df[df['method'] == method]
            if sub.empty: continue
            mean, ci = _ci(sub, 'num_sources', col)
            ax.errorbar(mean.index, mean.values, yerr=ci.values, marker='o',
                        capsize=2, label=method.upper())
        ax.set_xlabel('# sources'); ax.set_ylabel(title)
        ax.grid(True, alpha=0.3); ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(OUT / 'fig_sources.pdf')
    fig.savefig(OUT / 'fig_sources.png', dpi=160)
    print(f"  wrote fig_sources.pdf/png")


def fig_alpha():
    p = RAW / 'alpha_sweep.csv'
    if not p.exists(): print(f"  skip (no {p})"); return
    df = pd.read_csv(p)
    fig, ax = plt.subplots(figsize=(5, 3.5))
    for col, label in [('utility', 'Utility'), ('fnd_s', 'FND')]:
        mean, ci = _ci(df, 'alpha', col)
        normalised = mean / mean.max()
        ax.plot(mean.index, normalised, marker='o', label=label)
    ax.set_xlabel(r'$\alpha$'); ax.set_ylabel('Normalised value')
    ax.grid(True, alpha=0.3); ax.legend()
    fig.tight_layout()
    fig.savefig(OUT / 'fig_alpha.pdf')
    fig.savefig(OUT / 'fig_alpha.png', dpi=160)
    print(f"  wrote fig_alpha.pdf/png")


def fig_scalability():
    p = RAW / 'scalability.csv'
    if not p.exists(): print(f"  skip (no {p})"); return
    df = pd.read_csv(p)
    fig, ax = plt.subplots(figsize=(5, 3.5))
    mean_rt, ci_rt = _ci(df, 'V', 'runtime_ms')
    mean_pdr, ci_pdr = _ci(df, 'V', 'pdr')
    ax.errorbar(mean_rt.index, mean_rt.values, yerr=ci_rt.values, marker='o',
                color='C0', label='Runtime (ms)')
    ax2 = ax.twinx()
    ax2.errorbar(mean_pdr.index, mean_pdr.values * 100, yerr=ci_pdr.values * 100,
                 marker='s', color='C3', label='PDR x100')
    ax.set_xlabel('|V|'); ax.set_ylabel('Runtime (ms)', color='C0')
    ax2.set_ylabel('PDR x100', color='C3')
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT / 'fig_scalability.pdf')
    fig.savefig(OUT / 'fig_scalability.png', dpi=160)
    print(f"  wrote fig_scalability.pdf/png")


if __name__ == '__main__':
    fig_sources()
    fig_alpha()
    fig_scalability()
    print(f"\nAll figures written to {OUT}/")
