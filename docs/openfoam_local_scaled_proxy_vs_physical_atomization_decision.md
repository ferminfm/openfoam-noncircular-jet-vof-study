# Local Scaled Proxy Versus Physical Atomization Decision

Date: 2026-06-18 local workstation time.

## Classification

```text
BASILISK_PRIMARY_ATOMIZATION_RECOMMENDED
```

This is the primary next-route decision. If OpenFOAM must be used for physical
primary-breakup morphology, the required path is HPC OpenFOAM, not another
local laptop run.

## Decision Table

| Route | Feasible locally? | Recommended? | Reason |
| --- | --- | --- | --- |
| Local physical U=40 OpenFOAM | Borderline to not local | No | `We_g` reaches only KH/corrugation band and serious mesh/runtime is too costly locally |
| Local physical U=60 OpenFOAM | No | No | Better `We_g`, but time step and serious mesh make it HPC-scale |
| Local scaled KH proxy | Technically possible | No for primary atomization | Nonphysical; useful only as a labeled instability/visualization probe |
| HPC OpenFOAM | Yes in principle | Secondary | Needed if OpenFOAM must remain the physical VOF route |
| Basilisk/liquid-gas | Separate solver route | Yes | Better matched to AMR interface-breakup exploration |

## Why Not LOCAL_PHYSICAL_U40_FEASIBLE

U=40 gives:

```text
We_g ~= 29.63
```

This is only the upper edge of the KH/corrugation heuristic band using the
verified repo gas density. A serious 32 x 24 near-window case is estimated at
about 14 hours for three external convective times on the prior 4-rank scaling
basis. A cheaper 24 x 18 run is borderline and likely not enough to interpret
primary-breakup morphology.

## Why Not LOCAL_SCALED_KH_PROXY_FEASIBLE

A scaled local proxy can be designed, but it would not answer the physical
water-air atomization question. It changes surface tension and/or gas density
to force instability. That is acceptable only as a nonphysical method demo, not
as the next primary-atomization route.

## HPC OpenFOAM Role

HPC OpenFOAM remains a valid research route if the goal is specifically to keep
OpenFOAM VOF:

```text
U=40-60 m/s
48 x 36 or 64 x 48 slot cells
40-80 D_h external window
surface-first diagnostics
sparse full-field output
```

This should be a separate HPC planning task with storage and wall-time budgets.

## Final Recommendation

Do not launch another local OpenFOAM VOF atomization probe. Keep this repo as:

- OpenFOAM VOF geometry-proxy evidence;
- documented local boundary of applicability for primary breakup;
- tutorial-proven post-primary `vofToLagrangian`/`sprayFoam` path;
- parameter design evidence supporting a Basilisk/liquid-gas or HPC pivot.
