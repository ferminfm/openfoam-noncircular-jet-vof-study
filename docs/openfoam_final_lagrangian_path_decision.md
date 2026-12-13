# OpenFOAM Final Lagrangian Path Decision

Date: 2026-06-18 local workstation time.

## Decision

The local OpenFOAM path should now be closed as follows:

```text
OpenFOAM VOF: geometry proxy complete
OpenFOAM vofToLagrangian tutorial: passed
Rectangular-slot VOF-to-Lagrangian extraction: blocked by connected VOF morphology
Primary atomization: Basilisk/liquid-gas or HPC OpenFOAM, not local laptop interFoam
```

## Why

The local `vofToLagrangian` tutorial smoke proved that this OpenFOAM
installation can extract VOF-derived particles and pass them to `sprayFoam`.
However, adapting the same path to the best rectangular-slot VOF output did not
produce particles. The extractor wrote empty cloud fields because the VOF
structure remained connected at the collector.

This is not a package or solver availability blocker. It is a physics/data
blocker: the current rectangular-slot VOF output does not contain detached
liquid regions appropriate for conversion into parcels.

## What To Stop

Stop these local laptop paths:

- more local `interFoam` velocity/mesh escalation for primary atomization;
- repeated `extractEulerianParticles` threshold/plane chasing on the same
  connected VOF output;
- claiming parcel spray metrics from empty or fabricated extracted clouds.

## What Remains Useful

Useful OpenFOAM outputs from this repo:

- alpha.water geometry-proxy metrics;
- local quasi-steady geometry-window analysis;
- surface and projection diagnostics;
- documented negative boundary for laptop-scale primary-breakup attempts;
- a proven tutorial-level `vofToLagrangian`/`sprayFoam` path for future
  post-primary parcel proxy work.

## Future OpenFOAM Options

Only two OpenFOAM follow-ups are worth considering:

1. An explicit rectangular/fan-like `sprayFoam` injector proxy, labeled as an
   injection-assumption study.
2. An HPC OpenFOAM VOF primary-breakup plan with much higher mesh/time budget
   and an extraction function active during the run.

A longer local `sprayFoam` statistical run is not justified until a nonempty
rectangular-slot parcel source exists.

## Primary Atomization Route

For actual primary-breakup morphology, move to:

```text
Basilisk/liquid-gas
```

or require an HPC OpenFOAM plan. This repo should publish the OpenFOAM part as
a disciplined CPU/MPI VOF geometry-proxy and boundary-of-applicability study,
not as atomization validation.
