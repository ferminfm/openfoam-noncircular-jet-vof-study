# Refined U=8 Visual Source Selection

Selection date: 2026-06-17 local workstation time.

## Selected Source

```text
stack-validation/20260617-openfoam-refined-u8-visual-upgrade/rect_slot_x020_refined_u8_visual_t006_20260617-195601_r4
```

The selected source is a bounded refined `U=8 m/s` visual-smoke run generated
only because the earlier refined U=8 micro-smoke had too few frames for a
public-preview animation.

The earlier source remains the numerical gate:

```text
stack-validation/20260617-openfoam-refined-slot-u8-micro-smoke/rect_slot_x020_refined_u8_micro_20260617-193011_r4
```

It had 3 `alpha.water` VTU frames and classified as
`U8_STABLE_BUT_NOT_BREAKUP`. That was stable enough to justify one short visual
extension, but not enough to justify stationarity or atomization claims.

## Visual-Smoke Run

```text
template:       generated from cases/rect_slot_jet_vof_x020_refined_template
solver:         interFoam, OpenFOAM v2406
ranks:          4
mesh:           547,200 hexahedral cells
slot cells:     8 x 6
domain:         0.20 m axial length
inlet velocity: 8 m/s
endTime:        0.006 s
writeInterval:  0.001 s
Re:             ~=10666.7
We:             ~=1185.19
classification: U8_STABLE_BUT_NOT_BREAKUP
```

Observed run status:

```text
solver reached:                 t=0.006 s
wall time:                      about 977 s
final max Courant:              about 0.109723
final max interface Courant:    about 0.0907419
cumulative continuity error:    1.30269e-06
alpha.water min/max:            -2.62432e-07 / 1
alpha.water VTU frames:         7
slice-metric rows:              2100
final active axial extent:      z~=0.0497 m
```

The run is still an early morphology probe. It does not show ligament formation,
fragmentation, droplets, or other defensible breakup evidence.

## Fields Available

The visualization uses the `foamToVTK` export of:

```text
alpha.water
```

`alpha.water` is the VOF liquid volume fraction:

```text
alpha.water ~= 1   water-rich cell
alpha.water ~= 0   air-rich cell
0 < alpha.water < 1 interface/mixed cell
```

The gas phase is present implicitly as `1 - alpha.water`. It is not rendered as
separate gas particles. The public-preview render shows gas-dominated space as
the pale background and shows the liquid/interface field through projected
`alpha.water` values.

## Visualization Route

The chosen route is:

```text
Route A partial + Route B/C
```

`vtk` can read the VTU files. A true OpenGL/Vtk iso-surface render was not used
because offscreen rendering attempted to open an X/OpenGL window in this
environment. The final package therefore uses a headless matplotlib route:

- projected max `alpha.water` in the `z-x` and `z-y` planes;
- white `alpha.water=0.5` contour silhouettes as interface-like markers;
- dark `alpha.water~=0.95` liquid-rich contours;
- analysis panels from slice metrics: `A(z,t)`, front history, aspect ratio,
  and centroid drift.

This is clearer and less particle-like than the previous cell-center sample
view, but it is still a diagnostic projection, not a reconstructed 3D fluid
surface.

## Decision

The source is suitable for a public-preview visualization package because it is
bounded, documented, phase-aware, and caveated. It is not suitable for public
atomization, validation, DNS/LES, production CFD, global stationarity, or
experimental-agreement claims.
