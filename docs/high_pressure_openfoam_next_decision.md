# High-Pressure OpenFOAM Next Decision

Date: 2026-06-18 local workstation time.

## Recommendation

```text
D. stop local OpenFOAM and move primary atomization to Basilisk
```

Secondary OpenFOAM-specific condition:

```text
F. require HPC before further OpenFOAM VOF atomization work
```

## Reason

The high-pressure U=12, 20x-gas-density case was a fair local scaled proxy test:

- it raised aerodynamic Weber to approximately `We_g ~= 53.33`;
- it reused the mesh and perturbation method from the previously run
  nozzle-coupled U=8 KH case;
- it ran to `t=0.012 s` with acceptable Courant behavior and alpha bounds;
- it produced alpha.water surfaces and morphology metrics.

Despite this, the morphology remained a connected deformed jet. The visible
result is useful as a scaled KH morphology probe, but it still does not show
ligaments, detached liquid volumes, droplets, or credible primary breakup.

## Why Not Extend Slightly Longer

The alpha-positive front reaches the outlet by approximately `t=0.006 s`, so a
longer run on the same domain would mostly extend outlet-contaminated dynamics.
It would not cleanly answer the primary-breakup question.

## Why Not Keep Escalating Locally

The local OpenFOAM sequence has now tested:

- exit-boundary VOF geometry runs;
- refined U=8;
- high-resolution U=8;
- nozzle-coupled U=8;
- perturbed nozzle-coupled KH U=8;
- scaled high-density U=12 at `We_g ~= 53.33`.

The strongest result remains connected deformation. This is a useful boundary
of applicability for this workstation-scale `interFoam` branch.

## What Remains Useful

Keep this result as:

- a high-density gas VOF KH proxy;
- evidence that aerodynamic Weber matters more than liquid Weber alone for this
  morphology target;
- a surface/metric postprocessing workflow demonstration;
- a negative/limiting result for local OpenFOAM primary atomization;
- support for moving primary-breakup morphology to Basilisk/liquid-gas or HPC.

## Future Routes

For OpenFOAM, do not run another local laptop escalation unless the objective is
explicitly a labeled nonphysical proxy or postprocessing demo. A physical
OpenFOAM VOF primary-breakup attempt should be an HPC planning task with:

```text
U = 40-60 m/s physical water-air
48 x 36 or 64 x 48 slot cells
40-80 D_h external window
sparse full-field output
surface-first diagnostics
connected-component and detached-volume metrics
```

For local primary-breakup exploration, use Basilisk/liquid-gas with AMR near the
interface.
