# First Case Decision

## Selected First Case

Selected case:

```text
solver: interFoam
case: 3D rectangular-slot water jet into air
mesh: blockMesh only
geometry: rectangular liquid inlet patch centered on an open inlet plane
axial coordinate: OpenFOAM z
initial domain: air
first run class: serial smoke, then optional 4-rank smoke
```

The case is intentionally coarse and short. It is designed to test whether a
local 3D VOF slot jet can be meshed and advanced far enough to exercise field
output and future slice metrics.

## Why `interFoam`

`interFoam` is the best first solver because:

- it is present in the local v2406 installation;
- it directly solves incompressible two-phase VOF fields;
- local tutorials confirm the expected `alpha.water`, `U`, and `p_rgh` field
  layout;
- it supports water/air properties and surface tension through
  `constant/transportProperties`;
- it can run in serial or small MPI without package installation or system
  patching.

## Template Physics

The first template uses:

- water as the liquid phase;
- air as the gas phase;
- `sigma = 0.072 N/m`;
- a fixed velocity rectangular liquid inlet;
- open ambient inlet/outlet/side patches;
- laminar transport for initial stability and clarity;
- zero gravity to focus the smoke test on jet/interface advection rather than
  hydrostatic free-surface behavior.

This is a VOF geometry proxy, not an atomization validation case.

## Rejected Alternatives

### Full Pressure-Nozzle Internal Flow

Rejected for initialization because it would require a resolved internal
nozzle, pressure-driven inflow, stronger mesh controls, and likely a larger
runtime before even reaching a useful external jet. That violates the smoke
test requirement for the first commit.

### Lagrangian Spray-Only Solvers

`sprayFoam`, `reactingParcelFoam`, and related parcel solvers are available,
but they do not provide the first desired VOF liquid area field `alpha.water`.
They may become comparison or hybrid candidates later.

### True DNS/LES Atomization

Rejected for this laptop CPU/MPI scaffold. A high-fidelity breakup simulation
would require mesh/time-step studies, turbulence modeling choices, and
validation that are outside the first bounded project initialization.

### OpenFOAM GPU/SPUMA

Rejected by project constraint. This local OpenFOAM path is CPU/MPI only.

## First Acceptance Boundary

The first case is coherent if:

1. `blockMesh` builds the template mesh.
2. `interFoam` advances a very short bounded serial run without a setup error.
3. Raw outputs stay outside Git.
4. The docs preserve the limitation that the output is a solver proxy only.

## 4-Rank And 0.03 s Updates

The selected first case passed a 4-rank CPU/MPI smoke run and a short
geometry-data run on the same 27,360-cell mesh. `checkMesh` reported `Mesh OK`,
`interFoam -parallel` advanced to `t=0.012 s`, `reconstructPar` worked, and
`foamToVTK` exported `alpha.water` for metric extraction.

A follow-up `0.03 s` 4-rank geometry-data run advanced cleanly, exported 16
`alpha.water` frames, and produced 960 slice metric rows. A duplicate 12-rank
timing run was faster for wall time on this small case, but 4 ranks remains the
conservative first-pass policy.

This strengthens the operational decision to continue with `interFoam` and the
rectangular-slot template. It also exposes the next modeling limitation: the
liquid reaches the current outlet by about `t=0.024 s`, so a longer downstream
domain or explicit upstream-only analysis window is needed before any
stationarity claim. The result is still a coarse transient VOF geometry proxy,
not atomization validation, LES/DNS, or stationary spray data.

## Extended-Domain Update

A separate 100 mm axial-domain template now preserves the short-case inlet and
near-slot spacing while increasing axial cells from 60 to 150. The bounded
`0.05 s` 4-rank run completed cleanly and delayed outlet activation beyond the
final frame, but it is classified `NOT_READY_TRANSIENT_ONLY` because the jet is
still filling the extended domain and total area is still increasing. This
keeps `interFoam` and the rectangular-slot case as the correct development
path, but the next stationarity-oriented step needs either a still longer
domain or an explicitly restricted pre-outlet analysis window.

## Long-Domain Update

A generated 150 mm axial-domain template now preserves the short-case axial
spacing with 225 axial cells and 102,600 total cells. The bounded `0.075 s`
run completed cleanly and the outlet stayed inactive in the written metrics.
The objective detector found a local quasi-steady geometry window near the
inlet/mid-inlet region, but total area and front extent still changed strongly.
This supports continued development of local slice-metric windows, not a global
stationary spray claim.

## 0.20 m Domain Update

A generated 200 mm axial-domain template preserves the same slot, transverse
mesh, and approximate axial spacing with 300 axial cells and 136,800 total
cells. The bounded `0.09 s` 4-rank run completed cleanly and the outlet stayed
inactive in the written metrics, but the stationarity detector classified the
case as `NOT_READY_TRANSIENT_ONLY`.

The best detector window remained near `z≈0.0057-0.0250 m` and did not exceed
the configured local-stable-span threshold. This keeps the `interFoam`
rectangular-slot case useful as a geometry-metric proxy, but it is not ready
for global stationarity or fit-ready overlay export.
