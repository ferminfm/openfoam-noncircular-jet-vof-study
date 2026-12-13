# High-Pressure KH Probe Assessment

Date: 2026-06-18 local workstation time.

## Classification

```text
HIGH_PRESSURE_KH_DEFORMED_BUT_NOT_BREAKUP
```

The U=12, 20x-gas-density nozzle-coupled case produced stronger and longer-lived
surface waviness than the prior U=8 one-atmosphere KH probe, but it still did
not show credible ligaments, detached liquid volumes, droplets, or primary
breakup. This remains a scaled high-density gas VOF KH morphology probe, not
validated atomization.

## Case

```text
template:             cases/rect_slot_nozzle_coupled_hp20_u12_kh_template
run root:             stack-validation/20260618-openfoam-high-pressure-kh-vof-probe/hp20_u12_smoke_20260618-042328_r4
solver:               interFoam, OpenFOAM v2406, CPU/MPI
ranks:                4
mesh:                 661,248 hexahedral cells
slot cells:           16 x 12
nozzle length:        0.015 m
external length:      0.060 m
liquid/nozzle U:      12 m/s
gas density factor:   20
gas rho:              20 kg/m^3 in repo units
gas nu:               7.4e-07 m^2/s
surface tension:      0.072 N/m
outlet velocity:      open boundary; not forced
```

Estimated nondimensional values:

```text
Re_l ~= 16000
We_l ~= 2666.67
We_g ~= 53.33
rho_l/rho_g = 50
```

## Mesh And Setup

The setup check passed:

```text
points:                684,983
faces:                 2,007,192
cells:                 661,248
max aspect ratio:      8
max non-orthogonality: 0
max skewness:          8.32667e-14
checkMesh:             Mesh OK
setFields:             selected 4,608 internal duct cells
```

## Staged Run

Smoke:

```text
endTime:          0.002 s
wall time:        1644.03 s
final max Co:     0.128514
peak max Co:      0.150563
min/max alpha:    -2.25516e-07 / 1
```

Continuation:

```text
target endTime:   0.012 s
wall time:        9077.54 s
```

Combined final stability:

```text
final time:                     0.012 s
combined solver clock estimate: 10708.92 s
peak max Courant:               0.256004
final max Courant:              0.120356
peak max interface Courant:     0.213795
final max interface Courant:    0.120356
min/max alpha.water:            -5.36642e-06 / 1.00001
final cumulative continuity:    -7.74658e-06
```

The run stayed within the configured Courant limit and did not trigger the
severe-unboundedness stop condition. The alpha undershoot/overshoot remains a
documented VOF numerical artifact.

## Postprocessing

```text
VTU alpha.water frames: 25
surface files:          75
slice metric rows:      2,850
surface extraction:     success with known sampledSurfaces warning
contact sheet:          stack-validation/20260618-openfoam-high-pressure-kh-vof-probe/hp20_u12_smoke_20260618-042328_r4/diagnostics_hp20_u12/nozzle_coupled_morphology_contact_sheet.png
```

Compact repo summaries:

```text
results/high_pressure_kh_probe_summary.json
results/high_pressure_kh_morphology_summary.csv
```

## Morphology

The high-density gas proxy produces a visibly wavy, deformed, connected liquid
core. The z-y projection shows asymmetric transverse waviness and several
projected components late in the run. The z-x projection remains largely
connected.

Key diagnostics:

```text
final alpha.water=0.5 surface cells:     85,252
final interface-band cells:              10,691
max interface-band cells:                12,469 at t ~= 0.0055 s
max projected liquid components:         12
max metric aspect ratio:                 3.750
final external active cells:             407,082
```

The multiple projected components are not sufficient evidence of detached 3D
liquid volumes. Visual inspection supports connected deformation/waviness, not
ligament formation or breakup.

## Outlet Interaction

The active alpha-positive front reaches the external outlet by approximately
`t=0.006 s`. Therefore, final downstream slices are outlet-contaminated. The
useful morphology evidence is the near-nozzle and midstream deformation before
and around the first outlet interaction, not a late statistically stationary
spray state.

## Conclusion

The high-density gas proxy successfully tested the intended aerodynamic-Weber
idea and produced stronger connected deformation than the earlier U=8 case. It
still does not support a breakup-proxy or atomization claim.

Do not label this as validated atomization, resolved spray breakup, DNS/LES,
production CFD, experimental agreement, or statistical stationarity.
