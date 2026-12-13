# Rectangular-Slot Long-Domain Stationarity Assessment

Run date: 2026-06-17 local workstation time.

## Scope

This assessment covers the first 150 mm axial-domain rectangular-slot VOF proxy
run:

```text
CASE_TEMPLATE_DIR=cases/rect_slot_jet_vof_long_template
RUN_LABEL=rect_slot_long
SOURCE_ID=rect_slot_long_0075
RUN_KIND=long_geometry_data
END_TIME=0.075
WRITE_INTERVAL=0.002
RANKS=4
bash scripts/run_rect_slot_geometry_data.sh
```

Output root:

```text
stack-validation/20260612-openfoam-noncircular-jet-vof/rect_slot_long_20260617-010444_r4
```

This remains a coarse OpenFOAM VOF geometry proxy. It is not validated
atomization, production CFD, DNS/LES-quality breakup, experimental agreement,
or statistically stationary spray data.

## Domain And Mesh

```text
solver: interFoam, OpenFOAM v2406
execution: CPU/MPI only
axial length: 0.15 m
axial cells: 225
mesh: 102,600 hexahedral cells
points: 113,000
faces: 317,931
checkMesh: Mesh OK
max aspect ratio: 2
max non-orthogonality: 0
max skewness: 2.498e-13
```

The long template preserves the transverse mesh, rectangular-slot inlet, phase
properties, surface tension, boundary condition types, and approximate axial
spacing used by the 40 mm and 100 mm cases.

## 4-Rank Runtime And Stability

```text
ranks: 4
endTime reached by solver: 0.075 s
latest written metric time: 0.0740000009537 s
end-to-end wall time: 274.81 s
solver clock time from log: about 243 s
final max Courant Number: 0.130356
final max Interface Courant Number: 0.115707
final cumulative continuity error: 9.76394e-06
final min(alpha.water): -5.4437e-06
final max(alpha.water): 1
output footprint: about 1.5G outside Git
```

The run completed `blockMesh`, `checkMesh`, `decomposePar`, `interFoam
-parallel`, `reconstructPar`, `foamToVTK`, and metric extraction.

## Field Export And Metrics

`foamToVTK -fields "(alpha.water)" -time "0:"` wrote 38 regular output
frames:

```text
0, 0.002, ..., 0.074
```

The metric CSV contains:

```text
rows: 8,550
times: 38
axial slices per time: 225
```

Small repo summaries:

```text
results/rect_slot_long_0075_geometry_summary.csv
results/rect_slot_long_0075_station_history.csv
results/rect_slot_long_0075_summary.json
results/rect_slot_long_stationarity_summary.csv
results/rect_slot_long_stationarity_summary.json
results/rect_slot_long_representative_histories.csv
```

## Comparison To 100 mm Run

The 100 mm case at `t=0.05 s` reached `z_max_alpha_positive≈0.09033 m` while
the outlet was at `z≈0.09967 m`. It was classified `NOT_READY_TRANSIENT_ONLY`
because it was still filling the domain.

The 150 mm case at the latest written frame reached:

```text
time: 0.0740000009537 s
outlet z: 0.149666666985 m
outlet active time: none observed
z_max_alpha_positive: 0.133000001311 m
z_max_ok: 0.131000004709 m
ok slices: 165 / 225
alpha-positive slices: 200 / 225
total area proxy: 4.43955639953e-04
```

Outlet contamination is delayed enough for local geometry-window detection, but
the front is still advancing and the total area proxy is still increasing.

## Objective Detector Result

Detector:

```text
scripts/detect_stationarity_window.py
```

Classification:

```text
POSSIBLE_LOCAL_QUASI_STEADY_WINDOW
```

Candidate window:

```text
time range: 0.0560000017285 to 0.0740000009537 s
stable z range: 0.00566666666418 to 0.0256666671485 m
stable slices: 31
stable span: 0.02000000048432 m
outlet active in window: false
max stable area relative span: 0.07785246534612544
max stable aspect relative span: 2.3516159475042e-06
max stable centroid drift: 2.529429405922289e-08 m
```

Why it is not `READY_FOR_LONGER_STATIONARITY_RUN`:

```text
total area relative change over window: 0.32132313989344635
front relative change over window: 0.21428572400237048
```

The detector found a stable local geometry interval near the inlet/mid-inlet
region, but the overall domain is still transient. Rows should not be marked
`post_transient=true`.

## Geometry-History Findings

Representative late-frame behavior:

```text
z ~ 0.005 m: area and aspect ratio flat.
z ~ 0.015 m: area and aspect ratio flat.
z ~ 0.025 m: area mixed; aspect ratio flat.
z ~ 0.035 m: area and aspect ratio flat in the compact trend summary.
z ~ 0.050 m: area decreasing and aspect ratio mixed.
z >= 0.075 m: recently reached or weak signal; not mature.
z >= 0.145 m: no meaningful liquid signal yet.
```

Total area proxy over the last four written frames:

```text
0.068 s: 4.07964823604e-04
0.070 s: 4.19961972139e-04
0.072 s: 4.31958821548e-04
0.074 s: 4.43955639953e-04
```

This monotonic growth is incompatible with a global stationarity claim.

## 12-Rank Timing Check

A duplicate 12-rank timing run completed:

```text
stack-validation/20260612-openfoam-noncircular-jet-vof/rect_slot_long_20260617-011026_r12
```

Summary:

```text
ranks: 12
end-to-end wall time: 181.22 s
solver clock time from log: about 148 s
final max Courant Number: 0.130311
final max Interface Courant Number: 0.115764
final cumulative continuity error: 1.20245e-05
final min(alpha.water): -5.44359e-06
final max(alpha.water): 1
metric rows: 8,550
VTK frames: 38
output footprint: about 1.5G outside Git
```

Twelve ranks remain faster for wall time on this mesh, but they consume more
aggregate CPU time. Use 12 ranks for repeated bounded development runs when the
workstation is idle; keep 4 ranks for first-pass changes.

## Next Recommended Run

Recommended next step: option B, a longer domain again.

The 150 mm domain avoids outlet activation through the latest written frame,
but the front is already near `z=0.133 m` by `t=0.074 s`. A longer run in the
same domain would likely approach outlet contamination quickly. Add a 200 mm
axial-domain variant before attempting a longer stationarity-oriented run:

```text
axial length: 0.20 m
axial cells: about 300
target first run: END_TIME=0.09 WRITE_INTERVAL=0.002 RANKS=4
```

Keep Ideal Momentum Jet Explorer overlay export opt-in and blocked until a
follow-up run shows a stable averaging window with front/outlet behavior under
control.
