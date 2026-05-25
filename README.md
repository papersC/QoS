# QoS-Aware Disjoint Multipath Video Streaming for Healthcare IoT

Reference implementation, MILP, and reproduction scripts for the paper
**"QoS-Aware Disjoint Multipath Video Streaming for Healthcare IoT"** (HQ-DMVS).

## Contents

| Path | Description |
|------|-------------|
| `src/` | HQ-DMVS algorithms, MILP, topology generator, simulator, metrics, stats |
| `scripts/` | One reproduction script per table/figure in the paper |
| `ampl/` | AMPL `.mod` formulation of the JARR MILP for CPLEX |
| `config/default.yaml` | Default parameters used in Sec.~6 of the paper |
| `tests/` | Unit tests (disjointness, MILP feasibility, end-to-end smoke) |
| `data/raw/` | Per-seed CSV logs produced by the reproduction scripts |
| `results/figures/` | Plots produced from the raw CSVs |

## Quick start

```bash
# 1. Install dependencies (Python 3.10+)
pip install -r requirements.txt

# 2. Smoke test (single small instance, ~2 s)
python -m pytest -q tests/

# 3. Reproduce a single figure / table
python scripts/run_summary.py        # Table 2
python scripts/run_sources.py        # Figure showing #sources sweep
python scripts/run_scalability.py    # Scalability of HQ-DMVS

# 4. Reproduce the full paper (seeds 1..30, all configs, ~3 h on a workstation)
python scripts/run_all.py --seeds 30
python scripts/plot_results.py        # writes figures to results/figures/
```

## MILP solver

By default `src/milp.py` uses **PuLP** with the bundled **CBC** solver, which is
open source and adequate up to roughly `|V|=40`. For the larger MILP instances
reported in Table 4 (`|V|=50`), use **CPLEX** via the AMPL formulation in
`ampl/jarr.mod` — see `ampl/README.md` for the command line.

## Reproducing the headline results

| Paper artefact | Script | Approx. runtime |
|----------------|--------|-----------------|
| Table 2 (summary at \|V\|=50) | `scripts/run_summary.py` | 8 min |
| Table 4 (CPU times) | `scripts/run_cpu_times.py` | 60 min (needs CPLEX) |
| Table 5 (density) | `scripts/run_density.py` | 15 min |
| Table 6 (priority mix) | `scripts/run_priority.py` | 20 min |
| Fig 2 (#sources sweep) | `scripts/run_sources.py` | 12 min |
| Fig 3 (alpha-sensitivity, scalability) | `scripts/run_alpha.py` + `scripts/run_scalability.py` | 10 min + 8 min |
| Fig 4 (energy het, burstiness, staleness) | `scripts/run_het_traffic.py` | 25 min |
| Fig 5 (sinks, quantum) | `scripts/run_sinks_quantum.py` | 12 min |

All scripts accept `--seeds N` to reduce / extend the seed pool (default 30,
corresponding to `std::mt19937` seeds 1..30 in the paper).

## Citation

If you use this code, please cite the paper:

```bibtex
@article{ababneh2025hqdmvs,
  title  = {QoS-Aware Disjoint Multipath Video Streaming for Healthcare IoT},
  author = {Ababneh, Nedal and Almi'ani, Khaled},
  year   = {2025}
}
```

## License

MIT (see `LICENSE`).
