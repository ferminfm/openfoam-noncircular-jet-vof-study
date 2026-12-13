# Next VOF Atomization Probe Specification

Date: 2026-06-18 local workstation time.

## Recommendation

Do not run another local OpenFOAM VOF atomization case on this workstation as
the next primary-breakup step.

Recommended classification:

```text
BASILISK_PRIMARY_ATOMIZATION_RECOMMENDED
```

If OpenFOAM must remain the solver, the next case should be an HPC OpenFOAM
design task, not a local laptop run.

## Why No Local Physical OpenFOAM Run

The physical water-air matrix shows:

```text
U=40 m/s: We_g ~= 29.63  -> KH/corrugation candidate
U=60 m/s: We_g ~= 66.67  -> breakup-proxy candidate
```

However, a minimally serious near-window mesh is already expensive:

```text
32 x 24 slot cells
external window 20 D_h
U=40 m/s
estimated cells: 1,183,488
selected dt:     1.042e-7 s
3 external convective times: about 19,200 steps
rough clock estimate: about 14.15 h on the previous 4-rank scaling basis
runtime class: not local
```

A 24 x 18 version is local-borderline, but it is likely still below the
resolution needed to interpret primary-breakup morphology after 16 x 12 stayed
connected. Running it would risk spending hours to produce another connected
or ambiguous result.

## If OpenFOAM Must Be Used: HPC Spec

Use this as the OpenFOAM HPC planning target, not a local run:

```text
solver:             interFoam or interIsoFoam after solver-specific review
geometry:           nozzle-coupled rectangular slot with internal duct
slot:               2 mm x 1 mm, D_h = 1.333 mm
fluid properties:   physical water-air first
velocity:           U=40-60 m/s
slot resolution:    48 x 36 minimum, 64 x 48 target
nozzle length:      10-20 D_h
external length:    40-80 D_h
Co target:          <= 0.1 for design
surface outputs:    alpha.water = 0.05, 0.5, 0.95
metrics:            interface-band count, surface area proxy,
                    connected-component proxy, centroid/spread,
                    ligament/detached-volume indicators
```

Expected scale:

```text
48 x 36, 40 D_h external: about 5.3M cells by the estimator
64 x 48, 80 D_h external: about 18.7M cells by the estimator
```

This still would not be validation. It would only be a more credible physical
OpenFOAM VOF morphology attempt.

## Recommended Next Solver Route: Basilisk

Next task concept:

```text
Objective:
Create a Basilisk/liquid-gas rectangular-slot or reduced 2D/3D sheet/jet
primary-breakup probe with AMR near the interface, compute Re/We_g/Oh, and
produce surface/connected-component diagnostics.
```

Why:

- AMR is better matched to interface instability and breakup onset;
- smaller near-nozzle windows can be resolved more efficiently;
- breakup morphology can be explored before committing to HPC OpenFOAM;
- OpenFOAM results already provide geometry-proxy and negative evidence.

## Optional Local Scaled Proxy

A local scaled OpenFOAM KH proxy could be designed, for example:

```text
U=20 m/s
sigma_scale=0.5
rho_g_scale=5
We_g ~= 74.07
slot resolution: 24 x 18 or 32 x 24
external window: 20 D_h
```

This is not recommended as the next primary-atomization route. It would be a
nonphysical instability trigger for visualization or pipeline development only.
If used later, the visible labels must state:

```text
scaled KH proxy; not water-air validation; not resolved atomization
```

## Stop Conditions For Any Future OpenFOAM VOF Probe

Stop or redesign if:

- expected runtime exceeds laptop-smoke scale;
- slot resolution is below the intended morphology claim;
- `We_g` remains below the intended design band;
- morphology remains a connected jet after sufficient near-window time;
- alpha.water boundedness or Courant behavior becomes unreliable;
- interpretation depends on a single threshold or projection artifact;
- the result would be presented as validation or resolved atomization.
