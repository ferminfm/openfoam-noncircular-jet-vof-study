# OpenFOAM Atomization-Regime Parameter Matrix

Date: 2026-06-18 local workstation time.

## Generated Files

The parameter calculator is:

```text
scripts/design_openfoam_atomization_parameters.py
```

Generated compact results:

```text
results/openfoam_atomization_parameter_matrix.csv
results/openfoam_atomization_parameter_matrix.json
results/openfoam_atomization_mesh_runtime_matrix.csv
results/openfoam_atomization_mesh_runtime_matrix.json
results/openfoam_atomization_design_summary.json
```

No OpenFOAM solver or mesh generation command was run.

## Verified Baseline

The current nozzle-coupled KH template uses:

```text
slot width:     0.002 m
slot height:    0.001 m
D_h:            0.001333333 m
rho_l:          1000 kg/m^3
mu_l:           0.001 Pa s
rho_g:          1 kg/m^3
mu_g:           1.48e-5 Pa s
sigma:          0.072 N/m
```

The common real-air value `rho_g=1.2 kg/m^3` would increase aerodynamic Weber
numbers by 20%. The decision is unchanged.

## Physical Water-Air Velocity Matrix

Heuristic `We_g` bands are design aids only; they are not validation criteria.

| U (m/s) | Re_l | We_l | We_g | Heuristic `We_g` band |
| ---: | ---: | ---: | ---: | --- |
| 8 | 10666.7 | 1185.2 | 1.19 | likely weak wind-induced response |
| 12 | 16000.0 | 2666.7 | 2.67 | likely weak wind-induced response |
| 16 | 21333.3 | 4740.7 | 4.74 | likely weak wind-induced response |
| 20 | 26666.7 | 7407.4 | 7.41 | likely weak wind-induced response |
| 30 | 40000.0 | 16666.7 | 16.67 | KH/corrugation candidate |
| 40 | 53333.3 | 29629.6 | 29.63 | KH/corrugation candidate |
| 60 | 80000.0 | 66666.7 | 66.67 | breakup-proxy candidate |
| 80 | 106666.7 | 118518.5 | 118.52 | aggressive atomization-proxy candidate |

The key insight is that U=8 looked high-We only when judged by liquid density.
For wind-induced/KH forcing in still air, U=8 to U=20 remains weak by the
gas-density Weber estimate.

## Scaled Proxy Examples

Scaled cases are not water-air validation. They are only possible instability
or visualization probes.

| U (m/s) | sigma scale | rho_g scale | We_g | Band |
| ---: | ---: | ---: | ---: | --- |
| 20 | 0.5 | 5 | 74.07 | breakup-proxy candidate |
| 20 | 0.25 | 5 | 148.15 | aggressive atomization-proxy candidate |
| 30 | 1.0 | 5 | 83.33 | aggressive atomization-proxy candidate |
| 30 | 0.5 | 5 | 166.67 | aggressive atomization-proxy candidate |
| 40 | 1.0 | 5 | 148.15 | aggressive atomization-proxy candidate |

These settings deliberately alter the physical problem. They may be useful for
testing analysis scripts and surface diagnostics, but not for claiming
atomization of the original water-air rectangular slot.

## Mesh And Runtime Estimates

Estimates are scaled from the prior 661,248-cell KH/nozzle-coupled run:

```text
base cells:        661,248
base slot cells:   16 x 12
base endTime:      0.004 s
base maxDeltaT:    3.125e-6 s
base solver clock: 1898 s on 4 ranks
```

The estimator uses:

```text
dt_conv  = 0.1 * dx_min / U
dt_sigma = 0.25 * sqrt(rho_l * dx_min^3 / sigma)
dt       = min(dt_conv, dt_sigma)
```

Representative physical U=40 estimates:

| Slot cells | External window | Cells | dt (s) | Steps for 3 ext times | Rough 3-ext clock | Class |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 24 x 18 | 20 D_h | 665,712 | 1.389e-7 | 14,399 | 5.97 h | local borderline |
| 32 x 24 | 20 D_h | 1,183,488 | 1.042e-7 | 19,200 | 14.15 h | not local |
| 48 x 36 | 40 D_h | 5,289,408 | 6.944e-8 | 57,599 | 189.78 h | HPC |
| 64 x 48 | 80 D_h at U=60 | 18,742,272 | 3.472e-8 | 153,599 | 1793.22 h | HPC |

The numbers are not benchmark predictions. They are scaling estimates. They
show that a serious physical U=40/U=60 OpenFOAM VOF attempt quickly leaves
the comfortable laptop-smoke regime.

## Candidate Family Comparison

| Family | Result |
| --- | --- |
| A: physical water-air local U=40 | Aerodynamic Weber reaches KH/corrugation band, but 32 x 24 near-window is not local by runtime scaling; 24 x 18 is borderline and still likely under-resolved. |
| B: physical water-air HPC U=40-U=60 | Best OpenFOAM route if OpenFOAM must be used for primary breakup; requires 48 x 36 or higher, sparse output, and HPC planning. |
| C: scaled local KH proxy | Can force high `We_g` cheaply in nondimensional terms but remains nonphysical; not recommended as the next primary-atomization route. |
| D: Basilisk/liquid-gas | Recommended primary atomization route because AMR/interface-focused workflow is better matched to first breakup morphology. |
| E: stop local OpenFOAM primary atomization | Recommended for laptop OpenFOAM; keep VOF geometry proxy and sprayFoam post-primary proxy evidence. |

## Caveat

This matrix is a scoping tool. It does not prove that any proposed case will
produce breakup, and it does not validate atomization. It explains why the
previous U=8 local OpenFOAM results were connected and why the next primary
breakup work should not be another blind local velocity escalation.
