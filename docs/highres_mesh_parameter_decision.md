# High-Resolution Mesh And Parameter Decision

Date: 2026-06-17 local workstation time.

## Baseline For Estimates

Current refined template:

```text
template:       cases/rect_slot_jet_vof_x020_refined_template
domain length:  0.20 m
axial cells:    300
cell count:     547,200
slot cells:     8 x 6
velocity:       U=8 m/s
maxDeltaT:      6.25e-6 s
```

The high-resolution target doubles transverse cell counts again. Since the
axial spacing is preserved, the cell count scales approximately with:

```text
cell_count ~ 547,200 * 4 * (L / 0.20 m)
```

The hydraulic diameter remains:

```text
D_h = 1.333333e-3 m
```

## Candidate Comparison

```text
case  L (m)  axial cells  slot cells  cells      L/D_h  U (m/s)  maxDeltaT estimate  decision
A     0.10   150          16 x 12     1,094,400  75.0   8        3.125e-6           selected
B     0.15   225          16 x 12     1,641,600  112.5  8        3.125e-6           above 1.5M threshold
C     0.20   300          16 x 12     2,188,800  150.0  8        3.125e-6           above 1.5M threshold
D     0.10   150          16 x 12     1,094,400  75.0   12       2.083e-6           optional only
```

The `0.10 m` option is the only 16 x 12 case below the runbook's 1.5M-cell
threshold. It sacrifices downstream residence time but is appropriate for a
bounded morphology smoke. It is not a stationarity setup.

## Runtime Expectation

The previous refined U=8 visual-smoke reference was:

```text
mesh:      547,200 cells
endTime:   0.006 s
maxDeltaT: 6.25e-6 s
wall time: about 977 s on 4 ranks
```

The selected 0.10 m high-resolution U=8 smoke has about twice as many cells and
half the time step, but a shorter target end time:

```text
mesh ratio: 2.0
step ratio for t=0.002 s: (0.002/3.125e-6) / (0.006/6.25e-6) ~= 0.667
rough cost ratio: ~=1.33
rough wall-time estimate: 20-25 minutes on 4 ranks
```

This is bounded but not cheap. Extending directly to `0.004 s` would roughly
double that cost and should wait until the first high-resolution smoke is
stable.

## Selected Template

```text
cases/rect_slot_jet_vof_x010_highres_template
```

Selected settings:

```text
domain length:  0.10 m
axial cells:    150
slot cells:     16 x 12
cell count:     1,094,400 estimated
mean velocity:  U=8 m/s
maxDeltaT:      3.125e-6 s
endTime:        0.002 s
writeInterval:  0.0005 s
inlet BC:       turbulentInlet with 2% fluctuation scale
```

The perturbation is deterministic and is used only to test whether a small
repeatable disturbance produces interpretable interface deformation on the
finer mesh. It is not turbulence validation.

## Stop And Escalation Logic

Do not run the 0.15 m or 0.20 m high-resolution cases because they
exceed the runbook threshold. Do not run U=12 unless the U=8 high-resolution
smoke is stable and the cost remains acceptable.

If the selected U=8 case remains smooth, the appropriate classification is
`HIGHRES_U8_PERTURBED_BUT_SMOOTH`, not atomization. If it becomes unstable or
alpha boundedness/Courant behavior becomes poor, classify it as
`NUMERICS_OR_MESH_LIMITED`.
