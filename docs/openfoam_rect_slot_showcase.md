# OpenFOAM Rectangular-Slot Jet Showcase

## Status

This showcase uses the best current existing OpenFOAM output:

```text
stack-validation/20260612-openfoam-noncircular-jet-vof/rect_slot_x020_t012_20260617-031036_r12
```

It is a coarse `interFoam` VOF rectangular-slot jet geometry proxy. It is not
validated atomization, production CFD, DNS/LES-quality breakup, experimental
agreement, or a fully atomized statistically stationary spray.

## Public Title

OpenFOAM Rectangular-Slot VOF Jet Geometry Proxy

## Short Caption

CPU/MPI OpenFOAM `interFoam` demonstration of a coarse rectangular-slot
liquid-air VOF jet proxy. The visualization shows projected `alpha.water`
cell-center diagnostics and slice-based geometry metrics. The local near-field
window is suitable as a clearly labeled reduced-geometry model fixture; global statistical
stationarity and physical validation are not claimed.

## Method In Plain Language

`interFoam` tracks two incompressible phases with a VOF phase fraction. In this
case the exported field is:

```text
alpha.water ~= 1   water-rich cell
alpha.water ~= 0   air-rich cell
0 < alpha.water < 1 interface/mixed cell
```

The air phase is present in the simulation, but the current showcase does not
draw air as a separate gas surface. Air-rich cells appear as the background;
the plotted marks are water-rich and interface/mixed cell-center samples.

The clean visual is therefore a diagnostic projection, not a reconstructed 3D
fluid surface:

```text
z-x panel: axial coordinate versus slot width
z-y panel: axial coordinate versus slot height
```

Both panels are projections of the same 3D finite-volume cell data.

## Technical Workflow

```text
OpenFOAM interFoam
  -> alpha.water VOF field
  -> foamToVTK
  -> slice metrics A(z,t), centroid, aspect ratio, orientation
  -> Python VTK/matplotlib projected cell-center diagnostics
  -> ffmpeg MP4 showcase
```

The render path intentionally avoids installing PyVista, ParaView, or new
packages. It uses the existing Python `vtk`, `matplotlib`, `PIL`, and `ffmpeg`
available on the workstation.

## Source Selection

The selected source is the 0.20 m strengthening run because it has:

- 136,800 hexahedral cells;
- 12 MPI ranks;
- 61 available `alpha.water` VTU frames;
- 18,300 slice-metric rows;
- a documented classification of `READY_FOR_LOCAL_GEOMETRY_PROXY_EXPORT`.

The displayed flow animation is clipped to the local-window-safe range ending
near `t=0.108 s`. The full strengthening run reaches the outlet after that, so
the showcase must not be described as globally stationary.

## Metrics Interpretation

The metrics are geometry proxies extracted from thresholded `alpha.water`
slices:

- `A(z,t)` is an alpha-integrated area proxy, not a measured spray cross
  section;
- centroid drift tracks the center of the thresholded liquid/interface region;
- aspect ratio and orientation summarize the thresholded footprint;
- the local window is an upstream geometry window suitable for source-fixture
  handoff, not global statistical stationarity.

## Visual Artifacts

Generated artifacts are kept outside Git under:

```text
stack-validation/20260612-openfoam-noncircular-jet-vof/openfoam_rect_slot_showcase_overnight
```

The clarified v2 package is generated under:

```text
stack-validation/20260612-openfoam-noncircular-jet-vof/openfoam_rect_slot_showcase_v2_explained
```

Expected files:

```text
openfoam_rect_slot_clean_animation.mp4
openfoam_rect_slot_geometry_analysis.mp4
openfoam_rect_slot_composite_showcase.mp4
openfoam_rect_slot_contact_sheet.png
source_selection.md
render_manifest.json
```

Suggested metadata:

```text
source_type=openfoam_vof
physical_validation=false
global_stationarity=false
local_geometry_proxy_ready=true
ideal_overlay_fit_ready=false
```

## Caveat To Keep Near The Video

This is a coarse OpenFOAM VOF rectangular-slot jet geometry proxy. It is not
validated atomization, not production CFD, not DNS/LES-quality breakup, not
experimental agreement, and not a fully atomized statistically stationary
spray.
