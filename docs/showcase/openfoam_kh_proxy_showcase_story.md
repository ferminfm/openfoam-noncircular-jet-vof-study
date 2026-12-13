# OpenFOAM KH Proxy Showcase Story

## Public Story

This project turns a rectangular-slot OpenFOAM VOF jet study into a disciplined
scientific-computing case study: a sequence of bounded CPU/MPI `interFoam` runs
showed that local 1-atm water-air cases remained connected, a high-density gas
hp20/U=12 proxy produced stronger Kelvin-Helmholtz-like deformation, and an
alpha.water=0.5 surface topology audit confirmed that the result is connected
deformation rather than validated atomization.

## Technical Story

The branch started as a geometry-proxy target: extract time-dependent
cross-section metrics from non-circular liquid-air VOF jets. The workflow then
progressed through domain-length tests, local quasi-steady window detection,
velocity/nondimensional audits, refined and nozzle-coupled cases, and finally a
high-density ambient-gas proxy. The strongest OpenFOAM case is hp20/U=12:
liquid inlet velocity 12 m/s, gas density 20 times the baseline air value, and
estimated aerodynamic Weber number `We_g ~= 53.3333`.

## Exact Result Classification

```text
HIGH_PRESSURE_KH_DEFORMED_BUT_NOT_BREAKUP
HP20_U12_SMALL_ARTIFACT_COMPONENTS
```

## What Changed From Earlier Runs

Earlier local VOF runs were stable but too smooth because liquid Weber number
alone was not the controlling story. The gas-side/aerodynamic Weber number was
weak at 1-atm air density, so the surrounding gas did not strongly force
Kelvin-Helmholtz-like interface deformation. Increasing ambient gas density in
hp20/U=12 created a scaled high-pressure proxy and produced visibly stronger
connected waviness.

## Why It Is Still Not Atomization

The topology audit parsed the actual `postProcessing/alphaSurfaces/*/alpha05.vtp`
files, not boundary VTP exports. Across 25 alpha.water=0.5 frames, the largest
connected surface component remained at least 97.9% of all surface faces. Small
or outlet-adjacent disconnected pieces appeared intermittently, but no
persistent detached alpha.water=0.5 components were found.

## Why This Project Is Valuable

- Parameter design: nondimensional regime matrix and mesh/runtime estimates.
- Solver setup: bounded CPU/MPI OpenFOAM templates and run discipline.
- Postprocessing: alpha.water slice metrics and surface extraction.
- Topology analysis: VTP parsing and connected-component classification.
- Caveated decisions: visual evidence is checked against metrics before claims.
- Reproducible packaging: raw outputs stay outside Git; compact summaries remain
  reviewable.
