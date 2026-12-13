# Atomization-Proxy Next Case Decision

Decision date: 2026-06-17 local workstation time.

## Decision Summary

Classification:

```text
HIGHER_VELOCITY_STABLE_BUT_NOT_BREAKUP
```

The doubled-velocity `U=4 m/s` smoke completed cleanly and produced alpha-based
slice metrics. It strengthens confidence that the current OpenFOAM setup can be
parameterized and run safely, but it does not show breakup and does not justify
an atomization claim. The current mesh and laminar setup remain limiting.

## U=4 Smoke Run

Output root:

```text
stack-validation/20260612-openfoam-noncircular-jet-vof/rect_slot_x020_u4_smoke_20260617-183444_r4
```

Run settings:

```text
template:       generated rect_slot_x020_u4_smoke_template
solver:         interFoam, OpenFOAM v2406
ranks:          4
endTime:        0.004 s
writeInterval:  0.002 s
inlet velocity: 4 m/s
Re:             5333.33
We:             296.30
Oh:             0.00322749
mesh:           136,800 hexahedral cells
checkMesh:      Mesh OK
```

Pipeline status:

```text
blockMesh:      succeeded
checkMesh:      succeeded
decomposePar:   succeeded
interFoam:      reached t=0.004 s
reconstructPar: succeeded
foamToVTK:      succeeded
metrics:        succeeded
```

Postprocessing output:

```text
VTK alpha.water frames: 3
metrics rows:           900 data rows = 3 times x 300 axial slices
active liquid extent:   z=0.00033 m to z=0.01967 m during smoke
quality flags:          35 ok, 13 few_cells_above_threshold, 852 no_liquid_alpha/few_cells_above_threshold
```

The large number of `no_liquid_alpha` flags is expected for this short smoke:
the front only fills the first about 20 mm of a 200 mm domain.

## Stability

Final solver log values:

```text
max Courant Number:            0.180515
max Interface Courant Number:  0.179671
deltaT:                        2.5e-05 s
cumulative continuity error:   2.77219e-06
final min(alpha.water):        -9.02555e-07
final max(alpha.water):        1
solver execution time:         41.12 s
solver clock time:             55 s
observed wrapper wall time:    about 59 s
```

For this bounded smoke, the doubled-velocity case is numerically stable.

## Breakup/Atomization Assessment

No atomization or breakup claim is supported.

Reasons:

- `We=296` is higher than the current proxy but below the internal
  breakup-proxy target of `We >= 1000`.
- The run is only `0.004 s`, intentionally too short for late morphology or
  stationarity.
- The slot has only `4 x 3` inlet cells.
- The setup is laminar.
- The output is a coarse VOF alpha-field and slice-metric smoke, not a resolved
  ligament/droplet simulation.

## Next Recommended OpenFOAM Run

Do not run a long `U=4` case just to fill the domain. It would remain a
higher-velocity geometry proxy, not an atomization-regime case.

Recommended next OpenFOAM sequence:

```text
1. Generate U=8 m/s x020 micro-smoke, current mesh.
   - target: Re=10666.7, We=1185.19
   - RANKS=4 first
   - END_TIME=0.002
   - WRITE_INTERVAL=0.001
   - maxDeltaT about 1.25e-05

2. If U=8 is bounded, generate a transverse-refined x020 smoke template.
   - target slot resolution: at least 8 x 6 cells
   - keep endTime short
   - use 4 ranks first, then 12 only after stability is clear

3. If refined U=8 still shows a smooth column and no interface deformation,
   classify OpenFOAM laptop path as numerics/mesh limited for atomization.
```

Stop condition:

```text
NEED_BASILISK_OR_HPC_FOR_ATOMIZATION
```

should be used if the refined high-We smoke is either numerically unstable or
does not show physically interpretable breakup morphology at feasible laptop
mesh/time-step cost.

## Refined Mesh Follow-Up

The next staged test was completed with a transverse-refined template:

```text
template: cases/rect_slot_jet_vof_x020_refined_template
slot cells: 8 x 6
mesh cells: 547,200
checkMesh: Mesh OK
```

The refined `U=4` gate run was stable:

```text
output: stack-validation/20260617-openfoam-refined-slot-u8-micro-smoke/rect_slot_x020_refined_u4_smoke_20260617-192456_r4
endTime: 0.004 s
max Courant: 0.111903
alpha.water min/max: -1.82422e-07 / 1
metrics: 900 data rows
```

The refined `U=8` micro-smoke also stayed bounded:

```text
output: stack-validation/20260617-openfoam-refined-slot-u8-micro-smoke/rect_slot_x020_refined_u8_micro_20260617-193011_r4
endTime: 0.002 s
max Courant: 0.108986
max interface Courant: 0.0943236
alpha.water min/max: -2.46095e-07 / 1
metrics: 900 data rows
classification: U8_STABLE_BUT_NOT_BREAKUP
```

The `U=8` result reaches the target higher-We range, but the micro-smoke shows
only an early smooth VOF jet front. It is an atomization-regime proxy candidate
for further probing, not atomization evidence. The next recommended step is a
bounded refined `U=8` longer smoke, still with explicit non-validation caveats.
