###############################################################################
# JARR  --  Joint Admission / Routing / Rate MILP for HQ-DMVS
# Use:  ampl jarr.mod  jarr.dat  jarr.run
###############################################################################

set V;                          # all nodes
set Vs within V;                # candidate sources
set T  within V;                # sinks
set E within (V cross V);       # directed edges

param P{Vs} > 0, integer;       # priority
param Linkcap{E}  >= 0;         # link capacity, kbps
param Nodecap{V}  >= 0;         # node forwarding capacity, kbps
param E_init{V}   >= 0;         # initial residual energy, J
param E_min       >= 0;         # minimum reserve, J
param e_rx        >= 0;         # per-bit Rx cost, J/bit
param e_tx{E}     >= 0;         # per-bit Tx cost on edge (constant from topology), J/bit
param Rmin        >= 0;         # minimum admissible rate, kbps
param Wmax        >  Rmin;      # maximum admissible rate, kbps
param Umin        >= 0;
param Ustep       >= 0;

var z{Vs} binary;
var x{E}  binary;
var r{i in Vs} >= 0,        <= Wmax;
var y{(u,v) in E} >= 0,     <= Linkcap[u,v];

maximize Utility:
    sum {i in Vs} ( z[i] * P[i] * Umin )
  + sum {i in Vs} ( P[i] * Ustep * (r[i] - Rmin * z[i]) );

# (c:rate-accept)
subject to RateLow {i in Vs}:  r[i] >= Rmin * z[i];
subject to RateUp  {i in Vs}:  r[i] <= Wmax * z[i];

# (c:node-disjoint) -- out-degree <= 1 on non-sink nodes
subject to OutDeg {n in V diff T}:
    sum {(n,v) in E} x[n,v] <= 1;

# (c:flow) -- conservation
subject to Flow {n in V diff T}:
    sum {(n,v) in E} y[n,v]
      = (if n in Vs then r[n] else 0)
      + sum {(u,n) in E} y[u,n];

# (c:sinkflow)
subject to SinkOut {n in T}:
    sum {(n,v) in E} y[n,v] = 0;

# (c:linkcap)
subject to LinkUsed {(u,v) in E}:
    y[u,v] <= Linkcap[u,v] * x[u,v];

# (c:nodecap)
subject to NodeCap {n in V}:
    sum {(n,v) in E} y[n,v] <= Nodecap[n];

# (c:connect)
subject to Connect {i in Vs}:
    sum {(i,v) in E} x[i,v] >= z[i];

# (c:energy) -- per-second residual energy. Conversion: y in kbps -> bits/s by *1000.
subject to Energy {n in V}:
    E_init[n] >=
      E_min
    + 1000 * e_rx * sum {(u,n) in E} y[u,n]
    + 1000        * sum {(n,v) in E} e_tx[n,v] * y[n,v];
