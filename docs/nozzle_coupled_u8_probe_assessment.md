# Nozzle-Coupled U=8 VOF Probe Assessment

Date: 2026-06-17 local workstation time.

## Classification

```text
NOZZLE_U8_DEFORMED_BUT_NOT_BREAKUP
```

The nozzle-coupled U=8 smoke completed and improved the setup relative to the
previous exit-boundary jet: the liquid is initialized in a short internal duct,
passes through a wall-bounded aperture, and enters a still-air external domain.
The interface shows mild connected widening and a rounded front downstream of
the exit, but it does not show ligaments, detached volumes, droplets,
fragmentation, validated atomization, resolved breakup, DNS/LES-quality physics,
production CFD, experimental agreement, or global stationarity.

## Case And Output

Template:

```text
cases/rect_slot_nozzle_coupled_vof_template
```

Run output:

```text
stack-validation/20260617-openfoam-nozzle-coupled-vof-probe/nozzle_coupled_u8_smoke_20260617-222917_r4
```

Settings:

```text
solver:           interFoam, OpenFOAM v2406
ranks:            4
U:                8 m/s
nozzle length:    0.015 m
external length:  0.060 m
slot cells:       16 x 12
endTime:          0.002 s
writeInterval:    0.0005 s
maxDeltaT:        3.125e-06 s
```

## Mesh And Initialization

`blockMesh`, `checkMesh`, and `setFields` succeeded.

```text
cells:                 661,248 hexahedra
points:                684,983
faces:                 2,007,192
boundary patches:      5
max aspect ratio:      8
max non-orthogonality: 0
max skewness:          8.32667e-14
checkMesh:             Mesh OK
setFields duct cells:  4,608
```

The initialized water-rich duct occupies the internal 2 mm x 1 mm slot section
from `z=-0.015 m` to the exit plane. The external domain starts as air.

## Solver Stability

The bounded smoke reached the requested final time:

```text
final time:                     0.002 s
solver execution time:          747.42 s
solver clock time:              747 s
final max Courant:              0.102274
peak max Courant:               0.150563
final max interface Courant:    0.0877924
peak max interface Courant:     0.101795
final cumulative continuity:    -1.11153e-07
final alpha.water min/max:      -1.65566e-09 / 1
minimum alpha.water seen:       -1.74752e-06
```

The alpha undershoot stayed small enough for a bounded smoke interpretation.
It is still reported explicitly because this is not a validated atomization
simulation.

## Surface And Metrics

Postprocessing succeeded:

```text
VTU alpha.water frames:          5
slice metric rows:               570
surface outputs:                 alpha.water = 0.05, 0.5, 0.95
final alpha.water=0.5 cells:      19,760
```

The `postProcess` surface extraction emitted the same sampledSurfaces warning
seen in the previous high-resolution task, but it wrote `.vtp` surface files
and the morphology analyzer read them. Treat this as a useful surface diagnostic
route, not a final polished free-surface rendering pipeline.

Compact diagnostics:

```text
stack-validation/20260617-openfoam-nozzle-coupled-vof-probe/diagnostics_nozzle_coupled_u8
```

## Morphology Findings

Final-frame diagnostics:

```text
final active z range:             -0.0146875 to 0.0190 m
final liquid-rich z range:        -0.0146875 to 0.0150 m
final external active cells:       26,556
final external liquid-rich cells:  4,400
final interface-band cells:        1,608
projected liquid components:       1
max metric aspect ratio:           2.318
```

The corrected contact sheet shows a connected jet emerging from the internal
duct. The downstream front is mildly rounded and the `z-y` projection widens
relative to the rectangular duct. That is a genuine nozzle-coupled morphology
change, but it remains smooth and connected.

## Comparison To Previous Exit-Boundary U=8

The previous high-resolution U=8 exit-boundary case was classified as:

```text
HIGHRES_U8_PERTURBED_BUT_SMOOTH
```

The nozzle-coupled case improves the physical setup by moving the imposed feed
upstream of the visible jet exit and adding walls plus a face plate. It does
not yet create a breakup-proxy morphology. The evidence supports only mild
connected deformation/spreading.

## Next Decision

Recommended next step:

```text
B. add controlled inlet perturbation inside the nozzle
```

Do not run a long nozzle-coupled case yet. A longer smooth run would mainly add
cost unless the inlet or nozzle setup introduces a defensible morphology trigger.
If a bounded perturbed nozzle-coupled U=8 case remains smooth, the next branch
should be either a tightly bounded U=12 micro-smoke or moving atomization work
to a Basilisk/liquid-gas or HPC route.
