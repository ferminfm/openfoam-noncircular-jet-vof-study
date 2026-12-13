# OpenFOAM Atomization Parameter Design Rationale

Date: 2026-06-18 local workstation time.

## Purpose

This document explains why the local OpenFOAM VOF branch produced connected
deformation and waviness but not primary breakup, and why the next decision
must be made from nondimensional and compute-budget estimates before running
another case.

This is a design note only. It is not validation, production CFD, DNS/LES, or
experimental agreement.

## Why U=8 Stayed Connected

The strongest local VOF run was the nozzle-coupled, perturbed U=8 case:

```text
classification: KH_PROBE_DEFORMED_BUT_NOT_BREAKUP
cells:         661,248
slot cells:    16 x 12
U:             8 m/s
```

It produced visible connected deformation, but no ligaments, detached liquid
volumes, droplets, or credible primary-breakup morphology. The result is
consistent with the nondimensional audit:

```text
liquid Weber number at U=8:       We_l ~= 1185
aerodynamic Weber number at U=8:  We_g ~= 1.19
```

The liquid Weber number is large because it uses liquid density. For a jet in
still gas, wind-induced or Kelvin-Helmholtz-type breakup is also governed by
the gas inertia relative to surface tension. With air density near
`1 kg/m^3`, the gas/aerodynamic Weber number at U=8 is small.

## Why Liquid Weber Alone Was Misleading

The earlier velocity escalation correctly raised `We_l`, but the visual result
remained connected. This is not surprising:

- `We_l` measures liquid inertia relative to surface tension.
- Wind-induced/KH deformation depends strongly on gas density and relative
  gas-liquid speed.
- In still air, the relevant aerodynamic forcing is weak at U=8 to U=16 for
  this hydraulic diameter.

Therefore a case can have `We_l > 1000` and still be a smooth or only wavy
connected VOF jet on a laptop-scale mesh.

## Aerodynamic Weber Number

This design uses:

```text
We_g = rho_g U_rel^2 D_h / sigma
```

with the verified current template values:

```text
D_h   = 1.333333e-3 m
rho_g = 1 kg/m^3
sigma = 0.072 N/m
```

Heuristic design bands used here:

| `We_g` | Interpretation |
| --- | --- |
| `< 10` | likely weak wind-induced breakup response |
| `10-30` | KH/corrugation candidate |
| `30-80` | breakup-proxy candidate |
| `>= 80` | aggressive atomization-proxy candidate |

These are design bands, not validation thresholds.

Using real air density `rho_g=1.2 kg/m^3` would multiply `We_g` by 1.2. That
does not change the conclusion for U=8 to U=20.

## Why Still-Air U=8-U=16 Is Too Weak

With the verified repo properties:

| U (m/s) | `We_g` | Band |
| ---: | ---: | --- |
| 8 | 1.19 | weak response |
| 12 | 2.67 | weak response |
| 16 | 4.74 | weak response |
| 20 | 7.41 | weak response |
| 30 | 16.67 | KH/corrugation candidate |
| 40 | 29.63 | KH/corrugation candidate |
| 60 | 66.67 | breakup-proxy candidate |

The local U=8 result should therefore be interpreted as stable higher-We liquid
VOF deformation, not as evidence that OpenFOAM resolved atomization and failed
physically.

## Why The Near-Nozzle Window Matters

The previous domain-length studies were useful for geometry histories and
local quasi-steady metrics. Primary breakup is different: the important region
is near the exit, where shear-layer growth, perturbation amplification,
curvature, and surface tension interact.

A smaller near-nozzle window is more relevant than another long downstream
domain if the objective is first interface instability. Long domains help
stationarity and penetration histories; they do not fix insufficient
aerodynamic forcing or insufficient interface resolution.

## Mesh And Surface Diagnostics

The strongest local OpenFOAM case used 16 x 12 slot cells. That was enough to
see connected deformation, but not enough to make a robust breakup claim.

The next credible OpenFOAM primary-breakup attempt would need:

- at least 32 x 24 cells across the slot for a minimum serious local/HPC
  candidate;
- 48 x 36 or 64 x 48 for an HPC-grade attempt;
- surface extraction at alpha.water levels such as 0.05, 0.5, and 0.95;
- interface-band, surface-area, connected-component, and threshold-sensitivity
  diagnostics;
- time-step sensitivity and alpha boundedness checks.

## Scaled Proxy Versus Physical Atomization

Reducing surface tension or increasing gas density can push `We_g` into KH or
breakup-proxy bands at lower liquid velocity. That may be useful for pipeline
development or a clearly labeled instability demo, but it changes the physical
problem.

Scaled proxy and physical atomization are therefore separate decisions:

- scaled local proxy: possible as a nonphysical visualization/method probe;
- physical water-air primary breakup: requires much higher velocity and much
  greater mesh/runtime budget;
- Basilisk/liquid-gas: better next route for AMR interface-breakup exploration;
- HPC OpenFOAM: possible only as a separately scoped high-cost plan.
