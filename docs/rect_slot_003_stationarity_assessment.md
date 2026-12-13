# Rectangular-Slot 0.03 Geometry-History Assessment

Run date: 2026-06-14 local workstation time.

## Scope

This assessment covers the bounded `interFoam` rectangular-slot VOF proxy run:

```text
END_TIME=0.03 WRITE_INTERVAL=0.002 RANKS=4 bash scripts/run_rect_slot_geometry_data.sh
```

Output root:

```text
stack-validation/20260612-openfoam-noncircular-jet-vof/rect_slot_geometry_data_20260614-050921_r4
```

This is a coarse liquid-air VOF geometry proxy. It is not validated
atomization, production CFD, DNS/LES-quality breakup, experimental agreement,
or statistically stationary spray data.

## Solver And Mesh

```text
solver: interFoam, OpenFOAM v2406
execution: CPU/MPI only
ranks: 4
mesh: 27,360 hexahedral cells
checkMesh: Mesh OK
max aspect ratio: 2
max non-orthogonality: 0
```

The full run script completed `blockMesh`, `checkMesh`, `decomposePar`,
`interFoam -parallel`, `reconstructPar`, `foamToVTK`, and slice metric
postprocessing.

## Runtime And Stability

```text
endTime reached: 0.03 s
end-to-end wall time: 29.69 s
solver clock time from log: about 23 s
final max Courant Number: 0.130147
final max Interface Courant Number: 0.113215
final cumulative continuity error: -1.5456e-05
final min(alpha.water): -5.63312e-06
final max(alpha.water): 1
```

The run stayed bounded at the requested end time. The small negative
`alpha.water` undershoot should remain documented as a VOF numerical artifact,
not interpreted as physical liquid depletion.

## Field Export And Metrics

`foamToVTK -fields "(alpha.water)" -time "0:"` wrote 16 saved frames:

```text
0, 0.002, ..., 0.03
```

The metric CSV contains:

```text
rows: 960
times: 16
axial slices per time: 60
latest fully ok frames: 4
```

Small repo summaries were written to:

```text
results/rect_slot_003_geometry_summary.csv
results/rect_slot_003_station_history.csv
results/rect_slot_003_summary.json
```

## Geometry-History Findings

The jet reaches all sampled axial slices by the late frames. The outlet slice
first becomes active at approximately:

```text
t = 0.024 s
z = 0.039666665718 m
```

Total area proxy is nearly flat over the last four frames:

```text
0.024 s: 1.22447180811e-04
0.026 s: 1.22255140737e-04
0.028 s: 1.22643180344e-04
0.030 s: 1.22971279061e-04
```

Representative upstream and midstream stations show useful late histories:

```text
z ~ 0.005 m: area and aspect ratio are flat over the last four frames.
z ~ 0.015 m: area and aspect ratio are flat over the last four frames.
z ~ 0.025 m: aspect ratio is flat, but area is still increasing.
```

Downstream stations remain mixed:

```text
z ~ 0.035 m: area and aspect ratio are oscillatory or mixed.
z ~ 0.0397 m: area and aspect ratio are oscillatory or mixed.
```

Centroid motion remains small in absolute magnitude, but downstream centroid
and shape histories are likely affected by the outlet once the liquid front
reaches the domain boundary.

## Stationarity Classification

Classification:

```text
POSSIBLE_LATE_TRANSIENT_WINDOW
```

Rationale:

- Enough frames exist to inspect late-time histories, but only four frames have
  full `ok` coverage across all sampled slices.
- Upstream and midstream geometry histories are meaningful for development.
- The liquid reaches the outlet by about `t=0.024 s`, so downstream late-time
  slices are boundary-influenced.
- Area and aspect ratio do not stabilize uniformly across all representative
  stations.
- The current data should not be marked `post_transient=true`.

The current setup can produce honest alpha-water-based geometry histories, but
the present domain should not be used for stationarity claims without either a
longer downstream domain or a restricted upstream analysis window with explicit
boundary-contamination limits.

## 12-Rank Timing Check

A duplicate timing run was executed only after the 4-rank run completed
successfully:

```text
END_TIME=0.03 WRITE_INTERVAL=0.002 RANKS=12 bash scripts/run_rect_slot_geometry_data.sh
```

Output root:

```text
stack-validation/20260612-openfoam-noncircular-jet-vof/rect_slot_geometry_data_20260614-051248_r12
```

Summary:

```text
end-to-end wall time: 18.70 s
solver clock time from log: about 11 s
final max Courant Number: 0.1301
final max Interface Courant Number: 0.113215
final cumulative continuity error: -1.60138e-05
final min(alpha.water): -5.63373e-06
final max(alpha.water): 1
metric rows: 960
```

For this 27,360-cell case, 12 ranks reduced wall time for the bounded 0.03 s
run, but it used more aggregate CPU time. It is reasonable for repeated short
development runs if the workstation is otherwise idle; 4 ranks remains the
conservative default.

## Next Recommended Run

Do not extend the same short domain for a stationarity claim. The next
practical step is an extended-domain bounded smoke/data case that delays outlet
interaction, then repeats the same metric analysis:

```bash
# after adding an extended-domain template or parameterized blockMesh patch
END_TIME=0.05 WRITE_INTERVAL=0.002 RANKS=4 bash scripts/run_rect_slot_geometry_data.sh
```

If the extended-domain smoke is stable, repeat with `RANKS=12` only as a timing
optimization. Keep `post_transient=false` until a documented window excludes
startup fill and outlet contamination.
