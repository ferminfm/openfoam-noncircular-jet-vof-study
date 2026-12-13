# Rectangular-Slot Local-Window Strengthening Assessment

Run date: 2026-06-17 local workstation time.

## Decision Gate

The prior local-window report classified the 0.15 m and 0.20 m data as:

```text
local_geometry_proxy_ready=true
source_metric_fixture_ready=true
global_stationarity=false
ideal_overlay_fit_ready=false
```

It also recommended that any further solver work should test local-window
repeatability or improved physics, not chase a longer domain by default. The
conditional gate therefore justified one targeted strengthening run:

```text
template: cases/rect_slot_jet_vof_x020_template
run label: rect_slot_x020_t012
ranks: 12
endTime: 0.12
writeInterval: 0.002
```

This remains a coarse OpenFOAM VOF rectangular-slot jet geometry proxy. It is
not validated atomization, production CFD, DNS/LES-quality breakup,
experimental agreement, or global statistical stationarity.

## Solver Run

Output root:

```text
stack-validation/20260612-openfoam-noncircular-jet-vof/rect_slot_x020_t012_20260617-031036_r12
```

Run command:

```bash
CASE_TEMPLATE_DIR=cases/rect_slot_jet_vof_x020_template \
RUN_LABEL=rect_slot_x020_t012 \
SOURCE_ID=rect_slot_x020_t012 \
RUN_KIND=strengthening_geometry_data \
END_TIME=0.12 \
WRITE_INTERVAL=0.002 \
RANKS=12 \
TIMEOUT_SECONDS=2400 \
bash scripts/run_rect_slot_geometry_data.sh
```

The wrapper completed `blockMesh`, `checkMesh`, `decomposePar`,
`interFoam -parallel`, `reconstructPar`, `foamToVTK -fields "(alpha.water)"`,
and slice metric extraction.

## Mesh And Runtime

```text
mesh: 136,800 hexahedral cells
checkMesh: Mesh OK
ranks: 12
endTime reached: 0.12 s
wall time: 390.47 s
solver clock time from log: about 328 s
output footprint: about 3.1G outside Git
VTK frames: 61
metric rows: 18,300
```

## Stability

Final solver log values:

```text
max Courant Number: 0.13019
max Interface Courant Number: 0.113377
cumulative continuity error: 5.15256e-05
final min(alpha.water): -5.01994e-06
final max(alpha.water): 1
```

The run remained numerically bounded for this development purpose.

## Global/Trailing Detector Result

The trailing-window detector still classifies the run as:

```text
NOT_READY_TRANSIENT_ONLY
```

Reason:

```text
outlet_active_time: about 0.110 s
latest z_max_alpha_positive: 0.199666671455 m
latest outlet active: true
```

By `t=0.12`, the liquid has reached the outlet. This blocks any global
stationarity or downstream interpretation. It does not by itself falsify an
earlier bounded local window.

## Sliding Local-Window Result

The strengthening run found a later local proxy-ready window:

```text
case_id: rect_slot_x020_t012
time: 0.0939999967813 to 0.108000002801 s
z: 0.00566666666418 to 0.0256666671485 m
stable_span: 0.0200000004843 m
stable_slices: 31
quality_ok_fraction: 1.0
max stable A(z,t) relative span: 0.076656383797
max stable aspect-ratio relative span: 1.21399687879e-06
max stable centroid drift: 1.9641743794e-08 m
max stable orientation span: 6.36879793126e-07 rad
outlet active in window: false
outlet distance from stable z max: 0.1740000043065 m
global total-area relative change in window: 0.148854019652
global front relative change in window: 0.130434744787
```

This strengthens the local-window interpretation: the near-field geometry
window persists later than the previous 0.20 m run and recovers a full
`0.020 m` local span before outlet activation.

## Comparison

```text
0.15 m r12:
  t=0.0560000017285 to 0.0740000009537 s
  z=0.00566666666418 to 0.0256666671485 m
  stable_span=0.0200000004843 m
  stable_slices=31
  max_area_rel_span=0.0778281213173
  global_stationarity=false

0.20 m t=0.09 r12:
  t=0.0680000036955 to 0.0900000035763 s
  z=0.00566666666418 to 0.0250000003725 m
  stable_span=0.0193333337083 m
  stable_slices=30
  max_area_rel_span=0.0762502332646
  global_stationarity=false

0.20 m t=0.12 r12:
  t=0.0939999967813 to 0.108000002801 s
  z=0.00566666666418 to 0.0256666671485 m
  stable_span=0.0200000004843 m
  stable_slices=31
  max_area_rel_span=0.076656383797
  global_stationarity=false
```

The local window expands relative to the previous 0.20 m `t=0.09` run and is
comparable to the 0.15 m window. The global front is still filling and later
reaches the outlet, so only local proxy readiness is strengthened.

## Final Classification

```text
READY_FOR_LOCAL_GEOMETRY_PROXY_EXPORT
```

The classification is limited to source-metric fixture handoff. It is not
fit-ready, not validated, and not global stationarity.

## The reduced-geometry model And Ideal Explorer

Updated export package:

```text
results/openfoam_rect_slot_local_proxy_metrics.csv
results/openfoam_rect_slot_local_proxy_metadata.json
```

The export includes the 0.15 m corroborating window and the new 0.20 m
strengthening window. Required metadata remain:

```text
source_type=openfoam_vof
physical_validation=false
global_stationarity=false
local_geometry_proxy_ready=true
ideal_overlay_fit_ready=false
post_transient=possible_local_window_only
caveat=not validated atomization and not globally stationary
```

No Ideal Momentum Jet Explorer overlay is exported.

## Next Recommendation

Recommended next step: A, use the current proxy for the reduced-geometry model.

Do not run longer in the same 0.20 m domain just to chase global stationarity;
the strengthening run already shows outlet interaction by about `t=0.110 s`.
Future OpenFOAM work should be a separate numerical/mesh/physics refinement
study or a repeatability check, not a blind longer-time run.
