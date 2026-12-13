# Refined Slot U=8 Micro-Smoke Assessment

Run date: 2026-06-17 local workstation time.

## Classification

```text
U8_STABLE_BUT_NOT_BREAKUP
```

The refined `U=8 m/s` micro-smoke is numerically bounded and reaches
`We~=1185`, but the output is still an early smooth VOF jet-front probe. It does
not show credible ligament formation, fragmentation, or other breakup evidence.
It must not be described as validated atomization, resolved spray breakup,
production CFD, DNS/LES-quality atomization, experimental agreement, or global
statistical stationarity.

## Mesh

Template:

```text
cases/rect_slot_jet_vof_x020_refined_template
```

Mesh check output:

```text
stack-validation/20260617-openfoam-refined-slot-u8-micro-smoke/refined_mesh_check_20260617-192309
```

Mesh statistics:

```text
cells:                 547,200 hexahedra
points:                575,211
faces:                 1,669,224
slot cells:            8 x 6
max aspect ratio:      4
max non-orthogonality: 0
checkMesh:             Mesh OK
```

The refined cell count is below the 1M-cell stop threshold and is suitable for
bounded laptop smoke tests.

## U=4 Refined Smoke

Output root:

```text
stack-validation/20260617-openfoam-refined-slot-u8-micro-smoke/rect_slot_x020_refined_u4_smoke_20260617-192456_r4
```

Settings and result:

```text
U:                            4 m/s
Re:                           5333.33
We:                           296.30
ranks:                        4
endTime:                      0.004 s
writeInterval:                0.002 s
deltaT/maxDeltaT:             1.0e-5 / 1.25e-5 s
wall time:                    256 s
solver clock time:            about 236 s
final max Courant:            0.111903
final max interface Courant:  0.111903
cumulative continuity error:  5.85115e-07
alpha.water min/max:          -1.82422e-07 / 1
VTK alpha.water frames:       3
metric data rows:             900
final active z max:           0.0190 m
```

The refined `U=4` smoke was stable, so the runbook gate for a refined `U=8`
micro-smoke was satisfied.

## U=8 Refined Micro-Smoke

Output root:

```text
stack-validation/20260617-openfoam-refined-slot-u8-micro-smoke/rect_slot_x020_refined_u8_micro_20260617-193011_r4
```

Settings and result:

```text
U:                            8 m/s
Re:                           10666.67
We:                           1185.19
ranks:                        4
endTime:                      0.002 s
writeInterval:                0.001 s
deltaT/maxDeltaT:             6.25e-6 / 6.25e-6 s
wall time:                    265 s
solver clock time:            about 244 s
final max Courant:            0.108986
final max interface Courant:  0.0943236
cumulative continuity error:  3.86308e-07
alpha.water min/max:          -2.46095e-07 / 1
VTK alpha.water frames:       3
metric data rows:             900
final active z max:           0.0190 m
final ok slices:              23
final ok aspect-ratio range:  1.4359 to 2.1000
```

The run stayed bounded with a conservative time step. The active front reaches
only the first about 19 mm of the 200 mm domain, which is expected for a
micro-smoke and prevents any stationarity interpretation.

## Morphology Indicators

The available indicators support a stable early jet-front interpretation, not
breakup:

- only 3 written frames are available;
- the active liquid extent is near `z~=0.019 m`, far from the outlet;
- quality flags are mostly empty-domain slices because most of the 0.20 m
  domain has not filled;
- final `ok` slices retain a compact rectangular-jet footprint;
- no metric evidence of fragmentation, disconnected liquid structures, or
  credible ligament/droplet morphology is available from this short run.

This is a useful higher-We refined-mesh VOF development run, but it is not an
atomization result.

## Next Decision

Recommended next step:

```text
A. refined U=8 longer smoke
```

Rationale: the refined `U=8` micro-smoke is numerically stable, but too short
to test whether morphology develops downstream. A next run can remain bounded,
for example `END_TIME=0.006 s`, `WRITE_INTERVAL=0.001 s`, and the same
`deltaT/maxDeltaT=6.25e-6 s`. It should still be framed as a morphology probe,
not stationarity or validation. Do not proceed to long stationarity runs or
public atomization claims unless a longer refined run shows interpretable
interface deformation without numerical pathologies.
