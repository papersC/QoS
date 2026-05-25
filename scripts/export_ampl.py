"""Dump a topology + source set as an AMPL .dat file matching ampl/jarr.mod."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def write_dat(G, sources, path, *, R_min=100.0, W_max=1024.0, U_min=1.0, U_step=None):
    sinks = G.graph['sinks']
    energy = G.graph['energy']
    if U_step is None:
        U_step = 1.0 / (W_max - R_min)
    with open(path, 'w') as f:
        f.write(f"set V := {' '.join(str(n) for n in G.nodes)};\n")
        f.write(f"set Vs := {' '.join(str(s) for s,_ in sources)};\n")
        f.write(f"set T := {' '.join(str(t) for t in sinks)};\n")
        f.write("set E :=\n")
        for u, v in G.edges:
            f.write(f"  ({u},{v})\n")
        f.write(";\n\n")
        f.write("param P :=\n")
        for s, p in sources:
            f.write(f"  {s} {p}\n")
        f.write(";\n\n")
        f.write("param Linkcap :=\n")
        for u, v in G.edges:
            f.write(f"  {u} {v} {G[u][v]['L_kbps']:.3f}\n")
        f.write(";\n\n")
        f.write("param Nodecap :=\n")
        for n in G.nodes:
            f.write(f"  {n} {G.nodes[n].get('C_kbps', 11000):.3f}\n")
        f.write(";\n\n")
        f.write("param E_init :=\n")
        for n in G.nodes:
            f.write(f"  {n} {G.nodes[n].get('E_init', energy.E_init_J):.4f}\n")
        f.write(";\n\n")
        f.write(f"param E_min  := {energy.E_min_J:.4f};\n")
        f.write(f"param e_rx   := {energy.rx_cost_J_per_bit:.6e};\n\n")
        f.write("param e_tx :=\n")
        for u, v in G.edges:
            f.write(f"  {u} {v} {G[u][v]['e_tx_J_bit']:.6e}\n")
        f.write(";\n\n")
        f.write(f"param Rmin   := {R_min};\n")
        f.write(f"param Wmax   := {W_max};\n")
        f.write(f"param Umin   := {U_min};\n")
        f.write(f"param Ustep  := {U_step};\n")


if __name__ == '__main__':
    import argparse, numpy as np
    from src.topology import generate_topology, select_sources
    ap = argparse.ArgumentParser()
    ap.add_argument('--V', type=int, default=20)
    ap.add_argument('--seed', type=int, default=1)
    ap.add_argument('--num-sources', type=int, default=8)
    ap.add_argument('--out', type=str, default='jarr.dat')
    args = ap.parse_args()
    G = generate_topology(V=args.V, T=2, avg_degree=6, seed=args.seed)
    rng = np.random.default_rng(args.seed)
    srcs = select_sources(G, args.num_sources, rng)
    write_dat(G, srcs, args.out)
    print(f"wrote {args.out}  (V={args.V}, E={len(G.edges)}, |Vs|={len(srcs)})")
