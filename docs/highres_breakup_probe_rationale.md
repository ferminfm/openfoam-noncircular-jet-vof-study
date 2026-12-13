# High-Resolution Breakup-Proxy Probe Rationale

Date: 2026-06-17 local workstation time.

## Why The Previous U=8 Visual Was Diagnostic

The refined U=8 visual package used projected `alpha.water` fields:

```text
projected max alpha.water
alpha.water=0.5 contour silhouette
alpha.water~=0.95 liquid-rich contour
```

Those views are useful for explaining the VOF phase fraction, but they are not
a reconstructed 3D free surface. The two clean panels are `z-x` and `z-y`
projections of finite-volume data, so thin contours can look like lines or
silhouettes rather than cells or a fluid surface.

The gas phase is present implicitly as:

```text
alpha.air = 1 - alpha.water
```

but it was intentionally drawn as background, not as gas particles or a
separate gas surface.

## Why Smooth U=8 Is Stable But Not Breakup

The previous refined U=8 smoke reached:

```text
Re ~= 10666.7
We ~= 1185.19
slot resolution = 8 x 6 cells
classification = U8_STABLE_BUT_NOT_BREAKUP
```

The run was numerically bounded, but the liquid front remained compact and
smooth. It did not show credible ligament formation, fragmentation, detached
liquid structures, or droplet-like breakup proxies.

The older rougher visuals are therefore not evidence of atomization by
themselves. They may have included coarse-grid sampling texture rather than
physically meaningful breakup morphology.

## Why Velocity Alone Is Not Enough

Increasing inlet velocity raises Reynolds and Weber numbers, but high
nondimensional numbers do not make a VOF result interpretable if:

- the slot has too few cells across its width and height;
- the inlet is perfectly smooth and laminar;
- the interface remains dominated by numerical diffusion or grid imprinting;
- the run is only an early-front smoke with no downstream morphology evidence.

For this project, `U=8 m/s` reaches the internal breakup-proxy staging band, but
mesh and morphology evidence must still support any breakup-proxy classification.

## Why Higher Transverse Resolution Is The Next OpenFOAM Test

The next OpenFOAM test increases the slot resolution from:

```text
8 x 6 cells
```

to:

```text
16 x 12 cells
```

while shortening the axial domain to keep the case laptop-scale. This tests
whether the smoother U=8 behavior was a consequence of under-resolved inlet and
interface geometry. A mild deterministic inlet perturbation is also introduced
with OpenFOAM's built-in `turbulentInlet` boundary condition, but it is used only
as a morphology trigger. It is not a turbulence validation method.

The expected outcome is still a bounded high-We morphology probe, not validated
atomization, not resolved spray breakup, not production CFD, not experimental
agreement, and not global stationarity.
