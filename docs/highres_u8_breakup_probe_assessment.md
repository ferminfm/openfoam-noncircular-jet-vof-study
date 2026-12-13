# High-Resolution U=8 Breakup-Proxy Probe Assessment

Date: 2026-06-17 local workstation time.

## Classification

```text
HIGHRES_U8_PERTURBED_BUT_SMOOTH
```

The 16 x 12 slot-cell U=8 smoke was numerically stable and produced improved
surface/morphology diagnostics, but the interface remained a connected smooth
rectangular jet front. The run does not show credible ligaments, fragmentation,
detached structures, droplets, validated atomization, resolved breakup,
production CFD, DNS/LES-quality physics, experimental agreement, or global
stationarity.

## Selected Case

Template:

```text
cases/rect_slot_jet_vof_x010_highres_template
```

Run output:

```text
stack-validation/20260617-openfoam-highres-breakup-probe/highres_x010_u8_perturbed_smoke_20260617-204838_r4
```

Settings:

```text
solver:             interFoam, OpenFOAM v2406
ranks:              4
domain length:      0.10 m
axial cells:        150
mesh cells:         1,094,400 hexahedra
slot cells:         16 x 12
mean velocity:      U=8 m/s
Re:                 ~=10666.7
We:                 ~=1185.19
deltaT/maxDeltaT:   3.125e-6 / 3.125e-6 s
endTime:            0.002 s
writeInterval:      0.0005 s
inlet perturbation: turbulentInlet, 2% fluctuation scale
```

The `turbulentInlet` boundary condition is deterministic for this local
OpenFOAM implementation and is used here only as a morphology trigger. It is not
a turbulence-validation method.

## Mesh Check

Mesh-check output:

```text
stack-validation/20260617-openfoam-highres-breakup-probe/highres_mesh_check_20260617-204801
```

Mesh statistics:

```text
points:                1,127,819
faces:                 3,316,296
cells:                 1,094,400
cell type:             hexahedra
inletSlot faces:       192
max aspect ratio:      8
max non-orthogonality: 0
max skewness:          2.08062e-13
checkMesh:             Mesh OK
```

The selected mesh stays below the runbook's 1.5M-cell hard threshold. The
0.15 m and 0.20 m 16 x 12 variants were not run because their estimated cell
counts exceed that threshold.

## Solver Stability

The bounded smoke reached the target final time:

```text
final time:                     0.002 s
solver execution time:          1615.61 s
solver clock time:              1777 s
final max Courant:              0.106456
final max interface Courant:    0.0745788
final cumulative continuity:    9.24102e-08
final alpha.water min/max:      -1.60367e-08 / 1
VTU alpha.water frames:         5
slice-metric rows:              750
```

Small negative alpha values remained bounded at numerical-noise scale for this
smoke. The run was expensive but completed within the bounded timeout.

## Surface And Morphology Diagnostics

OpenFOAM `postProcess` surface extraction succeeded with the built-in
`surfaces` function object:

```text
alpha.water = 0.05
alpha.water = 0.5
alpha.water = 0.95
```

Surface outputs were written outside Git under:

```text
stack-validation/20260617-openfoam-highres-breakup-probe/highres_x010_u8_perturbed_smoke_20260617-204838_r4/case/postProcessing/alphaSurfaces
```

Compact diagnostics:

```text
stack-validation/20260617-openfoam-highres-breakup-probe/diagnostics_highres_x010_u8_perturbed
```

Final-frame morphology:

```text
final active z max:              0.0190 m
final liquid-rich z max:         0.01567 m
final interface-band cell count: 1533
final alpha.water=0.5 cells:     19054
projected liquid components:     1
```

The contact sheet shows a connected, smooth rectangular front with mild
interface banding. The earlier projection-bin aliasing issue was corrected; the
final projected connected-component count is 1.

## Breakup-Proxy Assessment

No breakup-proxy classification is justified.

Evidence:

- the liquid-rich region remains connected in both `z-x` and `z-y` projected
  diagnostics;
- the `alpha.water=0.5` surface grows as a smooth front rather than separated
  ligaments or droplets;
- the interface band is present but does not indicate fragmentation;
- the run is only an early-front `0.002 s` smoke, not a statistically developed
  spray or stationarity window.

The result is stronger evidence that the laptop OpenFOAM path is stable for a
bounded high-We morphology probe, but it still does not produce credible breakup
behavior at U=8 on this structured mesh.

## Next Decision

Recommended next step:

```text
B. run U=12 micro-smoke
```

Suggested bounds if the OpenFOAM route is pursued one more step:

```text
template:       cases/rect_slot_jet_vof_x010_highres_template-derived
velocity:       U=12 m/s
maxDeltaT:      about 2.083e-6 s or safer
endTime:        0.001 to 0.0015 s
writeInterval:  0.0005 s
ranks:          4 first
```

Do not run a long high-resolution U=8 case just to fill the domain. The current
bounded U=8 evidence is smooth, so a longer run would mostly add cost unless a
more aggressive, still controlled morphology trigger is introduced.

If a bounded U=12 or better-perturbed case remains smooth, the likely project
decision is:

```text
NEED_BASILISK_OR_HPC_FOR_ATOMIZATION
```

or to keep OpenFOAM as geometry-proxy evidence only.
