# OpenFOAM VOF Branch Final Decision

Date: 2026-06-18 local workstation time.

## Final Classification

```text
OPENFOAM_VOF_GEOMETRY_PROXY_READY
OPENFOAM_VOF_PRIMARY_ATOMIZATION_NOT_ACHIEVED
```

This branch is now a defensible OpenFOAM `interFoam` CPU/MPI geometry-proxy
workflow for a non-circular rectangular-slot water-air VOF jet. It is also a
useful negative and boundary-of-applicability result for laptop-scale primary
atomization: the strongest refined, high-We, nozzle-coupled, and perturbed
probes produced connected deformation and waviness, but no ligaments, detached
liquid volumes, droplets, or credible primary-breakup morphology.

Do not describe this branch as validated atomization, resolved spray breakup,
production CFD, DNS/LES-quality physics, experimental agreement, or a
statistically stationary fully atomized spray.

## Chronological Evidence

| Stage | Evidence | Result | Final role |
| --- | --- | --- | --- |
| Initial rectangular-slot VOF scaffold | `interFoam` 3D rectangular-slot case, 27,360 cells | Serial smoke reached `t=0.002 s` | Solver and case-template viability |
| Parallel smoke/data run | 27,360 cells, 4 ranks, `t=0.012 s` | `foamToVTK` and alpha.water metrics succeeded | First geometry metric pipeline |
| 0.03 s short-domain run | 27,360 cells, 4 ranks, 960 metric rows | Outlet reached by about `t=0.024 s` | Short domain rejected for late-time stationarity |
| 0.10 m extended domain | 68,400 cells, `t=0.05 s`, 3,900 metric rows | Outlet inactive, total alpha-area still increasing | Transient-only geometry history |
| 0.15 m long domain | 102,600 cells, `t~=0.074 s`, 8,550 metric rows | Local quasi-steady window over early `z`; global front still filling | Local geometry-proxy evidence |
| 0.20 m x020 domain | 136,800 cells, `t=0.09 s`, 13,800 metric rows | Outlet inactive; global area still increasing | More conservative local-window check |
| Strengthened local window | 0.20 m to `t=0.12 s` | `READY_FOR_LOCAL_GEOMETRY_PROXY_EXPORT` | the reduced-geometry model fixture/proxy output |
| U=4 parameter smoke | 136,800 cells, `U=4 m/s`, `We~=296` | Stable but no breakup | Higher-velocity setup viable |
| Refined U=8 micro-smoke | 547,200 cells, 8 x 6 slot cells, `U=8 m/s`, `We~=1185` | `U8_STABLE_BUT_NOT_BREAKUP` | Higher-We smoke, not atomization |
| Refined U=8 visual | Public-preview projected alpha.water package | Clearer VOF explanation, still diagnostic | Illustration of projected geometry |
| High-resolution U=8 probe | 1,094,400 cells, 16 x 12 slot cells, perturbed inlet | `HIGHRES_U8_PERTURBED_BUT_SMOOTH` | Shows mesh/velocity alone was insufficient |
| Nozzle-coupled U=8 probe | 661,248 cells, internal duct plus external air domain | `NOZZLE_U8_DEFORMED_BUT_NOT_BREAKUP` | Better physics setup, still no breakup |
| KH-oriented perturbed nozzle probe | 661,248 cells, 8% `turbulentInlet`, `t=0.004 s` | `KH_PROBE_DEFORMED_BUT_NOT_BREAKUP` | Final local OpenFOAM atomization stop point |

## Best Achieved Morphology

The strongest local OpenFOAM VOF morphology was produced by the KH-oriented
nozzle-coupled U=8 probe:

- connected external jet deformation and waviness;
- mild asymmetric spreading downstream of a wall-bounded aperture;
- alpha.water surface extraction at `0.05`, `0.5`, and `0.95`;
- growing interface-band and alpha.water=0.5 surface counts;
- no persistent ligaments away from the main front;
- no detached 3D liquid volumes;
- no droplets or fragmented spray.

This is scientifically useful because it defines the current local hardware,
mesh, and OpenFOAM setup boundary. It is not a failed project: it is a documented
negative result that prevents overclaiming and points to the next better tool.

## What This Branch Is Good For

- Reproducible local OpenFOAM v2406 CPU/MPI workflow.
- Bounded mesh, solver, reconstruction, VTK, and metric extraction scripts.
- Non-circular rectangular-slot VOF geometry proxy.
- Alpha.water based slice metrics: area proxy, centroid, equivalent radius,
  aspect ratio, orientation, and quality flags.
- Local quasi-steady geometry-window detection.
- the reduced-geometry model handoff fixtures with `physical_validation=false`.
- A documented boundary of applicability for laptop-scale primary breakup.

## What This Branch Does Not Prove

- It does not validate atomization.
- It does not resolve primary breakup.
- It does not show ligaments, droplets, or detached liquid volumes.
- It does not establish global stationarity.
- It does not compare to experiments.
- It does not demonstrate DNS/LES-quality breakup physics.
- It does not make a production CFD claim.

## Final VOF Decision

OpenFOAM `interFoam` should remain in this project as:

```text
VOF geometry-proxy evidence
local quasi-steady metric fixture
surface/morphology diagnostic branch
negative result for laptop primary atomization
```

Laptop-scale `interFoam` atomization escalation should stop here unless a later
task has either HPC resources or a clearly different physical/numerical model.
