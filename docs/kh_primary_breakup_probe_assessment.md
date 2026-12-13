# KH / Primary-Breakup Probe Assessment

Date: 2026-06-17 local workstation time.

## Classification

```text
KH_PROBE_DEFORMED_BUT_NOT_BREAKUP
```

The final OpenFOAM KH-oriented probe completed as a stable bounded run and
produced stronger interface deformation than the earlier smooth U=8 cases, but
it still did not produce ligament-like breakup, detached liquid volumes,
droplets, or a credible primary-breakup proxy. The result is a useful negative
decision point: laptop OpenFOAM should stop escalating toward atomization
visuals after this run and the atomization branch should move to a
Basilisk/liquid-gas route or require HPC before further OpenFOAM escalation.

This remains an OpenFOAM interFoam VOF morphology probe, not validated
atomization, not resolved spray breakup, not DNS/LES-quality physics, not
production CFD, not experimental agreement, and not statistically stationary
spray.

## Selected Case

Candidate:

```text
Candidate A - nozzle-coupled U=8 with stronger controlled perturbation
```

Template:

```text
cases/rect_slot_nozzle_coupled_kh_probe_template
```

Run output:

```text
stack-validation/20260617-openfoam-kh-primary-breakup-probe/kh_nozzle_u8_perturbed_20260617-232728_r4
```

Settings:

```text
solver:              interFoam, OpenFOAM v2406
ranks:               4
liquid velocity:     8 m/s
gas velocity:        0 m/s
perturbation:        turbulentInlet at inletNozzle
fluctuationScale:    (0.08 0.08 0.08)
turbulentInlet alpha: 0.1
endTime:             0.004 s
writeInterval:       0.0005 s
maxDeltaT:           3.125e-06 s
```

The perturbation is a controlled morphology trigger. It is not turbulence
validation or an injector model.

## Mesh And Setup

Mesh/setup check output:

```text
stack-validation/20260617-openfoam-kh-primary-breakup-probe/kh_setup_check_20260617-232644
```

Mesh statistics:

```text
cells:                 661,248 hexahedra
points:                684,983
faces:                 2,007,192
slot cells:            16 x 12
internal duct cells:   4,608
nozzle length:         0.015 m
external length:       0.060 m
max aspect ratio:      8
max non-orthogonality: 0
max skewness:          8.32667e-14
checkMesh:             Mesh OK
setFields:             selected 4,608 duct cells
```

## Solver Stability

The bounded run reached the requested final time:

```text
final time:                     0.004 s
solver execution time:          1898.06 s
solver clock time:              1898 s
final max Courant:              0.106751
peak max Courant:               0.150563
final max interface Courant:    0.0713981
peak max interface Courant:     0.103241
final cumulative continuity:    7.18723e-07
final alpha.water min/max:      -7.11698e-08 / 1
minimum alpha.water seen:       -1.34715e-06
maximum alpha.water seen:       1.00001
```

The run is numerically suitable for bounded morphology interpretation. The
small alpha undershoot/overshoot is explicitly reported and does not support
validation claims.

## Surface And Metrics

Postprocessing succeeded:

```text
VTU alpha.water frames:          9
slice metric rows:               1,026
surface outputs:                 alpha.water = 0.05, 0.5, 0.95
final alpha.water=0.5 cells:      36,958
```

Diagnostics output:

```text
stack-validation/20260617-openfoam-kh-primary-breakup-probe/diagnostics_kh_nozzle_u8_perturbed
```

The OpenFOAM `surfaces` function object produced `.vtp` surfaces. As in the
prior nozzle-coupled task, `postProcess` emitted a sampledSurfaces warning but
the surface files were written and were read by the morphology analyzer.

## Morphology Findings

Final-frame diagnostics:

```text
final active z range:             -0.0146875 to 0.03433 m
final liquid-rich z range:        -0.0146875 to 0.03100 m
final external active cells:       55,543
final external liquid-rich cells:  8,573
final interface-band cells:        3,199
max projected liquid components:   3
max metric aspect ratio:           2.316
```

The contact sheet shows visible deformation compared with the earlier smooth
fronts:

- the downstream jet widens and becomes mildly asymmetric;
- the `z-y` projection shows waviness/corrugation near the liquid-rich contour;
- the interface-band and alpha.water=0.5 surface counts grow over the longer
  time window.

The same evidence is still insufficient for a breakup-proxy classification:

- the liquid-rich body remains effectively connected;
- no detached liquid volumes are visible;
- no ligament-like structures persist away from the main front;
- the multiple projected components are projection/contour-level diagnostics,
  not clear detached 3D liquid volumes;
- the interface remains a connected jet with surface waviness rather than
  primary-breakup morphology.

## Comparison To Prior Runs

Previous classifications:

```text
U8_STABLE_BUT_NOT_BREAKUP
HIGHRES_U8_PERTURBED_BUT_SMOOTH
NOZZLE_U8_DEFORMED_BUT_NOT_BREAKUP
```

This KH probe is the strongest OpenFOAM laptop test so far because it combines:

- nozzle-coupled geometry;
- 16 x 12 slot resolution;
- U=8 m/s, Re approximately 10666.7 and We approximately 1185.19;
- an 8% inlet perturbation;
- a doubled time window relative to the prior nozzle-coupled smoke;
- alpha.water surface extraction and projection diagnostics.

It still does not reach `KH_PROBE_BREAKUP_PROXY_CANDIDATE`.

## Final Decision

Recommended next step:

```text
E. move atomization development to Basilisk/liquid-gas
```

Alternative if OpenFOAM must be retained for atomization:

```text
F. require HPC before further OpenFOAM atomization escalation
```

Do not keep escalating laptop OpenFOAM runs indefinitely. This branch is useful
as VOF geometry-proxy evidence, workflow demonstration, and surface/metrics
postprocessing, but not as a credible local primary-breakup simulator.
