# Rectangular-Slot Parallel Smoke And Geometry Run

Run date: 2026-06-14 local workstation time.

This note keeps the filename requested for the 2026-06-13 smoke sequence, but
the actual follow-up execution happened on 2026-06-14.

## What Ran

Two bounded CPU/MPI `interFoam` runs were executed from the rectangular-slot
template, with all OpenFOAM outputs outside Git:

```text
stack-validation/20260612-openfoam-noncircular-jet-vof/rect_slot_parallel_smoke_20260614-044626
stack-validation/20260612-openfoam-noncircular-jet-vof/rect_slot_geometry_data_20260614-045058_r4
```

## Mesh

`blockMesh` and `checkMesh -allTopology -allGeometry` completed.

```text
cells: 27360
points: 30500
faces: 85116
patches: inletSlot, inletAmbient, outlet, sides
max aspect ratio: 2
max non-orthogonality: 0
checkMesh: Mesh OK
```

## Parallel Smoke

The 4-rank smoke run used the template end time:

```text
ranks: 4
endTime: 0.002
last Time: 0.002
last max Courant Number: 0.102641
reconstructPar: completed for 0.001 and 0.002
foamToVTK: completed for alpha.water at 0.002
```

This confirmed that the case advances beyond the initial time in parallel and
that reconstruction is available.

## Short Geometry-Data Run

The short geometry-data run used:

```text
ranks: 4
endTime: 0.012
writeInterval: 0.002
solver wall clock from log: about 9 s
output footprint: about 80M
```

Final logged stability indicators:

```text
last Time: 0.012
last max Courant Number: 0.131062
last max Interface Courant Number: 0.119773
last min(alpha.water): -2.83535e-07
last max(alpha.water): 1
final cumulative continuity error: 1.70717e-07
```

## Field Export And Metrics

`foamToVTK -fields "(alpha.water)" -time "0:"` exported 7 internal `.vtu`
frames:

```text
0, 0.002, 0.004, 0.006, 0.008, 0.01, 0.012
```

The postprocessor decoded the binary `.vtu` cell data and wrote:

```text
stack-validation/20260612-openfoam-noncircular-jet-vof/rect_slot_geometry_data_20260614-045058_r4/metrics/rect_slot_slice_metrics.csv
```

Metric summary:

```text
rows: 420
times: 7
axial slices per time: 60
ok rows: 116
area_proxy min/max: 0 to 4.58870044521e-06
active cell count min/max: 0 to 24
```

The source metric rows include:

```text
time,z,area_proxy,centroid_x,centroid_y,equivalent_radius,
major_extent,minor_extent,aspect_ratio,orientation,cell_count,
sample_count,quality_flags
```

The metric method is a coarse VOF proxy:

```text
area_proxy = sum(clamp(alpha.water,0,1) * cell_bbox_dx * cell_bbox_dy)
```

Shape extents use cells with `alpha.water >= 0.5`.

## Handoff Status

The metrics CSV is suitable as a first reduced-model source metric fixture
with:

```text
source_type=openfoam_vof
physical_validation=false
stationarity=not_yet_established
```

An Ideal Momentum Jet Explorer overlay was produced during this run by the
initial runner version, but it should be treated only as a blocked bridge
artifact. The run is still transient startup, so `Ahat(zeta)` is not fit-ready
or stationary. The runner now skips Ideal overlay export by default unless
`EXPORT_IDEAL_OVERLAY=1` is explicitly set.

## Stationarity Status

Not established.

At `t=0.012 s`, the liquid region has not demonstrated repeated post-transient
geometry at fixed axial stations. The run is useful for parser and metric
design, not for statistical averaging or reduced-model fitting.

## Next Recommended Run

Use the same 27,360-cell mesh and 4 ranks for a bounded transient-development
run before considering 12 ranks:

```bash
END_TIME=0.03 WRITE_INTERVAL=0.002 RANKS=4 bash scripts/run_rect_slot_geometry_data.sh
```

Acceptance criteria for the next run:

- jet reaches most downstream slices without solver instability;
- several late-time frames have nonzero `cell_count` over comparable axial
  ranges;
- area and centroid histories at selected `z` stations can be plotted without
  monotonic startup-only behavior;
- no stationarity or atomization claim is made.
