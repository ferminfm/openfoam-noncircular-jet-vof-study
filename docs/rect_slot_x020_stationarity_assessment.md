# Rectangular-Slot 0.20 m Stationarity Assessment

Run date: 2026-06-17 local workstation time.

## Scope

This assessment covers the 0.20 m axial-domain rectangular-slot VOF proxy run:

```text
CASE_TEMPLATE_DIR=cases/rect_slot_jet_vof_x020_template
RUN_LABEL=rect_slot_x020
SOURCE_ID=rect_slot_x020_009
RUN_KIND=x020_geometry_data
END_TIME=0.09
WRITE_INTERVAL=0.002
RANKS=4
bash scripts/run_rect_slot_geometry_data.sh
```

Output root:

```text
stack-validation/20260612-openfoam-noncircular-jet-vof/rect_slot_x020_20260617-020811_r4
```

This remains a coarse OpenFOAM VOF geometry proxy. It is not validated
atomization, production CFD, DNS/LES-quality breakup, experimental agreement,
or statistically stationary spray data.

## Domain And Mesh

```text
solver: interFoam, OpenFOAM v2406
execution: CPU/MPI only
axial length: 0.20 m
axial cells: 300
mesh: 136,800 hexahedral cells
points: 150,500
faces: 423,756
checkMesh: Mesh OK
max aspect ratio: 2
max non-orthogonality: 0
max skewness: 3.33067e-13
```

The template preserves the rectangular-slot inlet, transverse mesh, approximate
axial spacing, phase properties, surface tension, boundary condition types, and
conservative numerical settings used by the shorter cases.

## 4-Rank Runtime And Stability

```text
ranks: 4
endTime reached by solver: 0.09 s
latest written metric time: 0.0900000035763 s
end-to-end wall time: 663.63 s
solver clock time from log: about 614 s
final max Courant Number: 0.130279
final max Interface Courant Number: 0.115765
final cumulative continuity error: 1.53183e-05
final min(alpha.water): -5.34054e-06
final max(alpha.water): 1
output footprint: about 2.3G outside Git
```

The run completed `blockMesh`, `checkMesh`, `decomposePar`, `interFoam
-parallel`, `reconstructPar`, `foamToVTK`, and metric extraction.

## Field Export And Metrics

`foamToVTK -fields "(alpha.water)" -time "0:"` wrote 46 frames:

```text
0, 0.002, ..., 0.09
```

The metric CSV contains:

```text
rows: 13,800
times: 46
axial slices per time: 300
```

Small repo summaries:

```text
results/rect_slot_x020_009_geometry_summary.csv
results/rect_slot_x020_009_station_history.csv
results/rect_slot_x020_009_summary.json
results/rect_slot_x020_stationarity_summary.csv
results/rect_slot_x020_stationarity_summary.json
results/rect_slot_x020_representative_histories.csv
```

## Geometry-History Findings

Latest written frame:

```text
time: 0.0900000035763 s
outlet z: 0.199666671455 m
outlet active time: none observed
z_max_alpha_positive: 0.162333332002 m
z_max_ok: 0.159666664898 m
ok slices: 191 / 300
alpha-positive slices: 244 / 300
total area proxy: 5.39917914769e-04
```

Representative compact trends over the last four frames:

```text
z ~ 0.005 m: area and aspect ratio flat.
z ~ 0.015 m: area and aspect ratio flat.
z ~ 0.025 m: area mixed; aspect ratio flat.
z ~ 0.035 m: area and aspect ratio flat.
z ~ 0.050 m: area increasing; aspect ratio mixed.
z >= 0.075 m: recently reached or weak/mixed signal.
z >= 0.175 m: no meaningful liquid signal yet.
```

Total area proxy over the last four written frames:

```text
0.084 s: 5.03936864621e-04
0.086 s: 5.15930869234e-04
0.088 s: 5.27924643445e-04
0.090 s: 5.39917914769e-04
```

The global domain remains filling.

## Detector Result

Detector:

```text
scripts/detect_stationarity_window.py
```

Classification:

```text
NOT_READY_TRANSIENT_ONLY
```

Best late window:

```text
time range: 0.0680000036955 to 0.0900000035763 s
stable z range: 0.00566666666418 to 0.0250000003725 m
stable slices: 30
stable span: 0.01933333370832 m
outlet active in window: false
max stable area relative span: 0.07615353710983722
max stable aspect relative span: 7.813950922453402e-07
max stable centroid drift: 5.415047952283175e-09 m
```

Why it remains not ready:

```text
configured minimum stable span: 0.020 m
observed stable span: 0.01933333370832 m
total area relative change over window: 0.32344229271711067
front relative change over window: 0.20066888701211055
```

The case is not globally stationary and does not meet the older `0.020 m`
local-span threshold. A later local-window audit treats this as a brittle
one-axial-interval cutoff and classifies the same bounded near-field window as
local geometry-proxy ready under a `0.015 m` local fixture policy. Rows still
must not be marked `post_transient=true`; use
`post_transient=possible_local_window_only`.

## Comparison To 0.15 m Run

The 0.15 m run produced a `POSSIBLE_LOCAL_QUASI_STEADY_WINDOW` over
`t≈0.056-0.074 s` and `z≈0.0057-0.0257 m`, with 31 stable slices and a
`0.0200 m` stable span. It was still globally transient because total area and
front extent changed strongly.

The 0.20 m run delayed outlet interaction further, but did not enlarge the
stable local geometry interval. Its best span is slightly shorter and remains
near the inlet/mid-inlet region. This suggests the immediate limiter is not
outlet contamination; it is local metric stability and continuing global fill.

Comparison table:

```text
results/domain_sequence_comparison.csv
```

## 12-Rank Timing Check

A duplicate 12-rank timing run completed:

```text
stack-validation/20260612-openfoam-noncircular-jet-vof/rect_slot_x020_20260617-022104_r12
```

Summary:

```text
ranks: 12
end-to-end wall time: 555.69 s
solver clock time from log: about 483 s
final max Courant Number: 0.130235
final max Interface Courant Number: 0.11585
final cumulative continuity error: 1.83184e-05
final min(alpha.water): -5.3426e-06
final max(alpha.water): 1
metric rows: 13,800
VTK frames: 46
output footprint: about 2.4G outside Git
```

Twelve ranks are only modestly faster for wall time on this 0.20 m case and
use much more aggregate CPU. Prefer 4 ranks for first-pass case changes and use
12 ranks only when the workstation is idle and wall time matters.

## Handoff Status

the reduced-geometry model can use the 0.20 m CSV as a source-metric fixture and parser stress
test. After the refined local-window audit, the preferred metadata are:

```text
source_type=openfoam_vof
physical_validation=false
global_stationarity=false
local_geometry_proxy_ready=true
post_transient=possible_local_window_only
stationarity_window_id=rect_slot_x020_009_near_mid_field_0p068_0p090
usable_z_min=0.00566666666418
usable_z_max=0.0250000003725
fit_readiness=local_geometry_proxy_only
```

Do not export an Ideal Momentum Jet Explorer fit overlay from this run. Any
future overlay should be opt-in and clearly labeled as a coarse VOF proxy.

## Next Recommended Run

Do not make the next step another longer-domain run by default. The 0.20 m
case delayed outlet contamination, but the detector did not recover a larger
stable local window. Next recommended work:

```text
review local-window detector thresholds and slice metrics;
consider longer sampling in the same 0.20 m domain only for local proxy history;
avoid global stationarity language until total area/front diagnostics flatten.
```
