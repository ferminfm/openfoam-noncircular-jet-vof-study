# Refined U=8 OpenFOAM Visual Showcase

## Public Title

OpenFOAM Refined Rectangular-Slot VOF Jet - alpha.water Interface and Geometry
Metrics

## Short Caption

CPU/MPI OpenFOAM `interFoam` visualization of a refined rectangular-slot
water-air VOF jet proxy at `U=8 m/s`. The package shows `alpha.water`
phase-fraction projections, interface silhouettes, and geometry metrics. It is
a stable higher-We smoke visualization, not atomization validation.

## Source

```text
stack-validation/20260617-openfoam-refined-u8-visual-upgrade/rect_slot_x020_refined_u8_visual_t006_20260617-195601_r4
```

Source summary:

```text
solver:                 interFoam, OpenFOAM v2406
mesh:                   547,200 hexahedral cells
slot resolution:        8 x 6 cells
velocity:               U=8 m/s
Re:                     ~=10666.7
We:                     ~=1185.19
ranks:                  4
endTime:                0.006 s
alpha.water VTU frames: 7
slice-metric rows:      2100
classification:         U8_STABLE_BUT_NOT_BREAKUP
```

## Method Explanation

This case uses OpenFOAM `interFoam`, an incompressible two-phase Volume of Fluid
solver. The field visualized here is:

```text
alpha.water
```

`alpha.water` is the local water volume fraction:

```text
alpha.water ~= 1   water-rich finite-volume cell
alpha.water ~= 0   air-rich finite-volume cell
0 < alpha.water < 1 VOF interface or mixed cell
```

The air phase is simulated, but the render does not draw gas as particles or a
separate gas surface. Gas-dominated space is shown as the pale background.

## Visual Route

```text
OpenFOAM interFoam
  -> alpha.water
  -> foamToVTK
  -> Python vtk reader
  -> projected max alpha.water fields
  -> alpha.water=0.5 interface silhouettes
  -> slice metrics and ffmpeg MP4s
```

The visual route is not a reconstructed 3D iso-surface. It is a phase-aware
diagnostic projection designed to explain the VOF field and the geometry
metrics without overclaiming the physics.

## Artifacts

Generated media and frames are outside Git:

```text
stack-validation/20260617-openfoam-refined-u8-visual-upgrade
```

Primary artifacts:

```text
openfoam_refined_u8_clean_animation.mp4
openfoam_refined_u8_analysis.mp4
openfoam_refined_u8_composite_showcase.mp4
openfoam_refined_u8_contact_sheet.png
visual_source_selection.md
visual_quality_diagnosis.md
artifact_manifest.txt
render_manifest.json
```

## Metrics Shown

The analysis panels show geometry-proxy metrics derived from thresholded
`alpha.water` slices:

- `A(z,t)` alpha-integrated area proxy;
- active-front and total-alpha-area history;
- current `A(z)` profile;
- aspect ratio and centroid drift.

These are not measured spray properties. They are coarse VOF geometry metrics
used to track a rectangular-slot jet proxy.

## Caveat

This is a refined OpenFOAM VOF rectangular-slot jet proxy. It is not validated
atomization, resolved spray breakup, production CFD, DNS/LES-quality physics,
experimental agreement, or a statistically stationary fully atomized spray.
