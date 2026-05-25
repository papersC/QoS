# AMPL/CPLEX formulation of JARR

`jarr.mod` is the linearised JARR MILP from Sec. 4 of the paper, formatted for
AMPL + CPLEX. The `src/milp.py` PuLP implementation is functionally identical
but uses CBC by default.

## Generating a `.dat` file

```python
from src.topology import generate_topology
from src.modalities import MODALITIES
from src.algorithms import ...
# build G, choose sources, then:
from scripts.export_ampl import write_dat
write_dat(G, sources, 'jarr_seed1.dat')
```

## Running

```bash
ampl jarr.mod jarr_seed1.dat -- \
    -option mipgap=0.001 \
    -option timelimit=600 \
    -option threads=8
```

CPLEX presolve + cuts cuts the wall-clock numbers in Table 4 of the paper to
the values reported there (~80 s for |V|=50 instances on the reference
workstation).
