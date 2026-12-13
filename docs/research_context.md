# Research Context

## Target Problem

The long-term target is a statistically stationary non-circular liquid-air jet
or spray geometry dataset. The scientific quantity of interest is not a single
image of breakup, but post-transient geometry statistics over axial stations:

- cross-section liquid area `A(z)`,
- equivalent radius,
- transverse centroid,
- major/minor extents and aspect ratio,
- principal-axis orientation,
- spread or uncertainty over a time window.

These metrics can later be compared with downstream reduced models and the
Ideal Momentum Jet Explorer.

## Honest Local Target

On this laptop-class OpenFOAM setup, the first credible target is a coarse 3D
VOF geometry proxy from a rectangular-slot inlet. It exercises:

- two-phase liquid-air VOF fields,
- surface tension,
- blockMesh-only 3D non-circular geometry,
- serial and small-MPI smoke execution,
- source metric schema design.

It does not establish atomization fidelity, primary-breakup physics, turbulent
LES quality, grid convergence, or agreement with experiment.

## Local Execution Boundaries

- OpenFOAM is treated as CPU/MPI only.
- No sudo, package installation, system OpenFOAM patching, or GPU OpenFOAM
  route is part of this project.
- Raw solver outputs stay under
  `stack-validation/20260612-openfoam-noncircular-jet-vof`.
- Git should contain only small source, documentation, scripts, and templates.

## Later Research Steps

1. Confirm a stable short-time VOF run for the rectangular-slot template.
2. Add deterministic sampling of `alpha.water` at axial planes.
3. Convert slice samples or cell data into geometry metrics.
4. Define a post-transient window using time histories and spread criteria.
5. Export time-averaged metrics with uncertainty and caveats.
6. Feed reduced overlays into downstream reduced models and the Ideal Momentum Jet Explorer.
