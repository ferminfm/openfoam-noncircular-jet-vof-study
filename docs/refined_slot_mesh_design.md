# Refined Rectangular-Slot Mesh Design

Design date: 2026-06-17 local workstation time.

## Purpose

The current 0.20 m rectangular-slot VOF case has been useful as a local
geometry proxy, but its `4 x 3` cell slot is too coarse for any defensible
discussion of atomization-regime morphology. The refined template doubles the
transverse block counts before any `U=8 m/s` smoke is interpreted.

This remains a coarse OpenFOAM VOF development case. It is not validated
atomization, production CFD, DNS/LES-quality breakup, experimental agreement,
or global statistical stationarity.

## Template

```text
cases/rect_slot_jet_vof_x020_refined_template
```

Generated with:

```bash
python3 scripts/make_rect_slot_domain_variant.py \
  --base-template cases/rect_slot_jet_vof_x020_template \
  --output-template cases/rect_slot_jet_vof_x020_refined_template \
  --axial-length 0.20 \
  --axial-cells 300 \
  --x-cell-factor 2 \
  --y-cell-factor 2 \
  --label "x020 refined rectangular-slot" \
  --force
```

## Geometry

The physical geometry is unchanged:

```text
slot width:        0.002 m
slot height:       0.001 m
slot area:         2.0e-6 m^2
wetted perimeter:  0.006 m
hydraulic diameter: 0.001333333333 m
domain length:     0.20 m
domain length / D_h: 150
```

## Mesh Change

```text
baseline x020:
  transverse cells: 24 x 19
  slot cells:       4 x 3
  axial cells:      300
  total cells:      136,800

refined x020:
  transverse cells: 48 x 38
  slot cells:       8 x 6
  axial cells:      300
  expected cells:   547,200
```

The refined cell count is below the runbook stop threshold of about 1M cells.

## Grid Spacing Relative To Hydraulic Diameter

```text
baseline:
  slot dx: 5.000e-4 m, dx / D_h = 0.375
  slot dy: 3.333e-4 m, dy / D_h = 0.250
  axial dz: 6.667e-4 m, dz / D_h = 0.500

refined:
  slot dx: 2.500e-4 m, dx / D_h = 0.1875
  slot dy: 1.667e-4 m, dy / D_h = 0.1250
  axial dz: 6.667e-4 m, dz / D_h = 0.5000
```

The refinement improves the slot-edge representation but still does not
resolve real atomization-scale ligaments or droplets. The axial spacing is
unchanged for bounded laptop smoke tests.

## U=8 Time-Step Planning

For the U=8 m/s target:

```text
Re ~= 10666.7
We ~= 1185.19
Oh ~= 0.00322749
```

Approximate `maxCo=0.3` time-step estimates on the refined slot cells:

```text
dt_x limit: 0.3 * 2.500e-4 / 8 = 9.375e-6 s
dt_y limit: 0.3 * 1.667e-4 / 8 = 6.250e-6 s
dt_z limit: 0.3 * 6.667e-4 / 8 = 2.500e-5 s
```

The U=8 micro-smoke should therefore use `maxDeltaT <= 6.25e-6 s`, or let
OpenFOAM reduce the step through `adjustTimeStep` from a no-larger cap. The
case should be kept to `END_TIME=0.002 s` until boundedness is demonstrated.

## Interpretation Boundary

The refined mesh is required before discussing higher-We morphology because
the baseline inlet has too few cells across the rectangular slot. Even with the
refined mesh, a stable `U=8` smoke is only an atomization-regime proxy
candidate if the alpha field shows credible interface deformation or breakup
indicators. A smooth liquid column at `U=8` remains a higher-We VOF smoke, not
atomization.
