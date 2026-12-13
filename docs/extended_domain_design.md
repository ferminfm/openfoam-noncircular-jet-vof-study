# Extended-Domain Rectangular-Slot Design

## Purpose

The previous 40 mm rectangular-slot VOF case reached the outlet by about
`t=0.024 s` during the `0.03 s` development run. That made downstream
geometry histories boundary-contaminated before any stationarity assessment was
possible. The extended case preserves the same inlet and transverse mesh while
moving the outlet farther downstream.

This remains a coarse OpenFOAM VOF geometry proxy, not validated atomization,
production CFD, DNS/LES, or experimental agreement.

## Template

```text
cases/rect_slot_jet_vof_extended_template
```

The original short template remains unchanged:

```text
cases/rect_slot_jet_vof_template
```

## Domain And Mesh Changes

```text
short axial length: 0.04 m
extended axial length: 0.10 m
length ratio: 2.5
short axial cells: 60
extended axial cells: 150
transverse mesh: unchanged
expected cell count: 68,400 hexahedra
```

The axial cell spacing is kept the same as the short case, approximately
`6.67e-4 m`. This keeps the extension conservative and avoids changing the
near-slot resolution while delaying outlet interaction.

## Boundary Conditions

Boundary condition types are unchanged:

```text
inletSlot: fixed water velocity and alpha.water=1
inletAmbient: open air inlet/outlet behavior
outlet: open total-pressure and inletOutlet alpha behavior
sides: open total-pressure and inletOutlet alpha behavior
```

The only intentional geometry change is the downstream outlet location.

## Runner Use

The geometry-data runner now accepts an explicit template directory and run
label:

```bash
CASE_TEMPLATE_DIR=cases/rect_slot_jet_vof_extended_template \
RUN_LABEL=rect_slot_extended_smoke \
SOURCE_ID=rect_slot_extended_005 \
END_TIME=0.05 WRITE_INTERVAL=0.002 RANKS=4 \
bash scripts/run_rect_slot_geometry_data.sh
```

Raw OpenFOAM time directories, processor directories, VTK output, and logs must
remain under the stack-validation output root, not in Git.

## Risks And Limits

- The outlet can still contaminate late downstream slices if the liquid front
  reaches `z=0.10 m` during longer runs.
- The interface is coarse and alpha-diffusive at this mesh resolution.
- The case is laminar for the bounded development sequence, so it is not a
  turbulence-resolved atomization case.
- The open side boundaries are a pragmatic proxy and may affect entrainment and
  downstream geometry.
- Any future time average must use a documented post-transient window with
  `physical_validation=false` unless a separate validation protocol is added.
