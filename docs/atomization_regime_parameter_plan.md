# Atomization-Regime Proxy Parameter Plan

## Purpose

The next OpenFOAM sequence should move from a coarse rectangular-slot geometry
proxy toward a controlled high-Re/high-We breakup-proxy experiment without
claiming validated atomization. The immediate target is not a long simulation;
it is a staged velocity, domain, and mesh plan with bounded smoke tests.

## Current Regime

The current 0.20 m case has:

```text
U = 2 m/s
D_h = 1.333 mm
Re = 2666.67
We = 74.07
Oh = 0.00322749
L / D_h = 150
slot cells = 4 x 3
simulationType = laminar
```

This is best classified as a local geometry-proxy case. It has a documented
near-field local-window export, but it is not an atomization-regime result.

## Working Target Bands

For this project, use these as internal staging bands, not universal
atomization thresholds:

```text
geometry proxy:             Re ~ 1e3-5e3,   We < 300
breakup-proxy candidate:    Re >= 1e4,      We >= 1e3
stronger atomization proxy: Re >= 1.5e4,    We >= 2e3
```

The mesh and numerical evidence must still support the interpretation. A high
Weber number alone is not enough to claim atomization, especially with a `4 x 3`
cell slot and laminar setup.

## Velocity Sequence

Keeping the physical water-air properties and hydraulic diameter fixed:

```text
multiplier   U (m/s)   Re        We        planning status
1x           2         2666.67   74.07     current proxy
2x           4         5333.33   296.30    bounded stability smoke
4x           8         10666.7   1185.19   first breakup-proxy candidate
6x           12        16000.0   2666.67   expensive/high-risk smoke only
8x           16        21333.3   4740.74   not laptop-default at current mesh
```

The first higher-velocity smoke should be `U=4 m/s`, because it tests whether
the present numerics tolerate a doubled inlet momentum without jumping directly
to a high-We case. If stable, the next meaningful physics step is not simply a
longer `U=4` run; it is a carefully bounded `U=8` smoke, preferably paired with
at least a transverse refinement study.

## Surface Tension Policy

Do not reduce `sigma` to force breakup while calling the result a water-air
case. Changing surface tension can be documented as a numerical sensitivity
experiment, but it changes the physical problem and should not be used for a
the reduced-geometry model or public atomization claim.

Default policy:

```text
physical water-air sequence: keep sigma = 0.072 N/m
numerical sensitivity only:  allow sigma changes with explicit nonphysical label
```

## Runtime And Domain Implications

The current domain is `0.20 m = 150 D_h`. The existing `U=2 m/s`,
`END_TIME=0.12 s` strengthening run reached the outlet after about `0.110 s`,
so a crude effective front speed is around `1.8 m/s`.

Approximate implications if the front speed scales with inlet speed:

```text
U = 4 m/s: 0.20 m outlet interaction could occur near t ~ 0.055-0.060 s
U = 8 m/s: 0.20 m outlet interaction could occur near t ~ 0.028-0.030 s
```

Therefore, high-velocity runs should first target near-field smoke behavior and
local geometry extraction, not long global stationarity. A longer domain might
be needed for late-time histories, but extending the domain without improving
mesh and physics would not create a defensible atomization result.

## Mesh Adequacy

The present slot has only `4 x 3` cells across the inlet. This is acceptable for
coarse alpha-field plumbing and geometry metrics, but it is a blocker for
breakup claims.

Recommended staged mesh plan:

```text
stage 0: current 136,800-cell x020 mesh, U=4 smoke only
stage 1: current x020 mesh, U=8 micro-smoke to test time-step stability
stage 2: transverse 2x refinement, slot about 8 x 6 cells, U=8 smoke
stage 3: if stage 2 is stable, extend/refine axial domain for local-window data
```

A transverse 2x refinement over the whole structured domain would increase the
cell count by about 4x before any axial refinement. That is laptop-smoke
feasible but no longer a casual long run. Axial refinement at high velocity
will further increase runtime because the Courant-limited time step decreases.

## Recommended Near-Term Sequence

1. Keep the current `U=2 m/s` data as `CURRENT_PROXY_ONLY`.
2. Smoke-test `U=4 m/s`, same 0.20 m domain, short `END_TIME`.
3. If `U=4` stays bounded, plan a separate `U=8 m/s` micro-smoke.
4. Before using `U=8` for a visible breakup proxy, create a transverse-refined
   template and compare alpha boundedness, Courant behavior, and interface
   morphology.
5. Stop escalation if the high-We case remains a smooth liquid column at
   coarse resolution or becomes numerically unstable.

## Refined U=8 Micro-Smoke Outcome

The transverse-refined template now exists:

```text
template: cases/rect_slot_jet_vof_x020_refined_template
slot cells: 8 x 6
mesh: 547,200 hexahedral cells
checkMesh: Mesh OK
```

Bounded refined smokes completed:

```text
U=4 m/s:
  Re=5333.33, We=296.30
  endTime=0.004 s
  max Courant=0.111903
  alpha.water min/max=-1.82422e-07/1
  status=stable bounded smoke

U=8 m/s:
  Re=10666.67, We=1185.19
  endTime=0.002 s
  max Courant=0.108986
  alpha.water min/max=-2.46095e-07/1
  classification=U8_STABLE_BUT_NOT_BREAKUP
```

The refined `U=8` case is a stable higher-We micro-smoke, but it is too short
and too smooth to support a breakup or atomization claim. The next OpenFOAM
step, if pursued, should be a bounded refined `U=8` longer smoke, not a
stationarity run.
