# Rectangular-Slot Extended 0.05 Assessment

Run date: 2026-06-16 local workstation time.

## Scope

This assessment covers the first bounded extended-domain rectangular-slot VOF
proxy run:

```text
CASE_TEMPLATE_DIR=cases/rect_slot_jet_vof_extended_template
RUN_LABEL=rect_slot_extended_smoke
SOURCE_ID=rect_slot_extended_005
END_TIME=0.05 WRITE_INTERVAL=0.002 RANKS=4
bash scripts/run_rect_slot_geometry_data.sh
```

Output root:

```text
stack-validation/20260612-openfoam-noncircular-jet-vof/rect_slot_extended_smoke_20260616-233400_r4
```

This remains a coarse OpenFOAM VOF geometry proxy. It is not validated
atomization, production CFD, DNS/LES-quality breakup, experimental agreement,
or statistically stationary spray data.

## Domain And Mesh

```text
solver: interFoam, OpenFOAM v2406
execution: CPU/MPI only
short axial length: 0.04 m
extended axial length: 0.10 m
length ratio: 2.5
mesh: 68,400 hexahedral cells
points: 75,500
faces: 212,106
checkMesh: Mesh OK
max aspect ratio: 2
max non-orthogonality: 0
```

The transverse mesh and rectangular-slot inlet are unchanged. The axial cell
spacing is preserved by increasing axial cells from 60 to 150.

## 4-Rank Runtime And Stability

```text
ranks: 4
endTime reached: 0.05 s
end-to-end wall time: 114.67 s
solver clock time from log: about 98 s
final max Courant Number: 0.130476
final max Interface Courant Number: 0.11508
final cumulative continuity error: 3.84334e-07
final min(alpha.water): -5.41716e-06
final max(alpha.water): 1
output footprint: about 685M outside Git
```

The run completed `blockMesh`, `checkMesh`, `decomposePar`, `interFoam
-parallel`, `reconstructPar`, `foamToVTK`, and metric extraction.

## Field Export And Metrics

`foamToVTK -fields "(alpha.water)" -time "0:"` wrote 26 saved frames:

```text
0, 0.002, ..., 0.05
```

The metric CSV contains:

```text
rows: 3,900
times: 26
axial slices per time: 150
```

Small repo summaries:

```text
results/rect_slot_extended_005_geometry_summary.csv
results/rect_slot_extended_005_station_history.csv
results/rect_slot_extended_005_summary.json
```

## Geometry-History Findings

The extended domain delayed outlet interaction. At the final frame:

```text
time: 0.05 s
outlet z: 0.0996666662395 m
outlet active time: none observed
z_max_alpha_positive: 0.0903333351016 m
z_max_ok: 0.0883333347738 m
ok slices: 125 / 150
alpha-positive slices: 136 / 150
total area proxy: 2.99997960417e-04
```

The short-domain `0.03 s` run had outlet activation by about `t=0.024 s`.
The extended run therefore moves outlet contamination later and keeps `t=0.05`
pre-outlet for this bounded development case.

Representative station trends over the last four frames:

```text
z ~ 0.005 m: area and aspect ratio flat.
z ~ 0.015 m: area and aspect ratio flat.
z ~ 0.025 m: area mixed; aspect ratio flat.
z ~ 0.035 m: area increasing; aspect ratio mixed.
z ~ 0.050 m: area and aspect ratio mixed.
z ~ 0.075 m: recently reached front; mixed and not mature.
z >= 0.095 m: no meaningful liquid signal yet.
```

The total area proxy is still increasing over the last four frames:

```text
0.044 s: 2.63998599636e-04
0.046 s: 2.75998404808e-04
0.048 s: 2.87998221048e-04
0.050 s: 2.99997960417e-04
```

## Stationarity Classification

Classification:

```text
NOT_READY_TRANSIENT_ONLY
```

Rationale:

- Outlet contamination is delayed, which fixes the short-domain failure mode
  for the `0.05 s` development run.
- The liquid front has not populated the full extended domain by the final
  frame.
- Only 125 of 150 axial slices have `ok` quality flags at `t=0.05`.
- Total alpha-integrated area is still increasing.
- Downstream aspect-ratio histories remain mixed.
- No rows should be marked `post_transient=true`.

The extended case can produce meaningful upstream and midstream geometry
histories, but it is still a transient-development case, not a stationarity
case.

## 12-Rank Timing Check

A duplicate 12-rank timing run was completed:

```text
stack-validation/20260612-openfoam-noncircular-jet-vof/rect_slot_extended_smoke_20260616-233749_r12
```

Summary:

```text
ranks: 12
end-to-end wall time: 73.11 s
solver clock time from log: about 58 s
final max Courant Number: 0.130431
final max Interface Courant Number: 0.115067
final cumulative continuity error: 3.09823e-07
final min(alpha.water): -5.41712e-06
final max(alpha.water): 1
metric rows: 3,900
VTK frames: 26
output footprint: about 706M outside Git
```

Twelve ranks are faster for wall time on this extended mesh, but they consume
more aggregate CPU time. Use 4 ranks for conservative first-pass stability and
12 ranks for repeated bounded development runs when the workstation is idle.

## Next Recommended Run

Do not run the same 100 mm domain much longer for a stationarity claim. Based
on the observed front position, the liquid would likely reach the 100 mm outlet
soon after `t=0.05`.

Next practical step:

```text
add a 140-160 mm axial-domain variant, keep the same near-slot spacing, then
run a bounded 4-rank development case to about t=0.07-0.08 s
```

Keep `post_transient=false` and keep Ideal Momentum Jet Explorer overlays
opt-in until a documented non-contaminated window exists.
