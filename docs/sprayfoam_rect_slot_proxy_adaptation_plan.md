# sprayFoam Rectangular-Slot Proxy Adaptation Plan

Date: 2026-06-18 local workstation time.

## Decision

The local `vofToLagrangian` smoke passed and makes a rectangular-slot
post-primary parcel-cloud proxy feasible for a later bounded task.

This is not a return to local `interFoam` primary-breakup escalation. The VOF
branch remains finalized as a geometry proxy, and primary atomization should
move to Basilisk/liquid-gas or HPC OpenFOAM if that physics is required.

## What Passed Locally

The copied tutorial under the task output root ran:

- shortened `eulerianInjection` with `interFoam` to `t=0.012`;
- `extractEulerianParticles` through the tutorial function object;
- shortened `lagrangianParticleInjection` with `sprayFoam` to `t=0.012`.

Outputs found:

- `eulerianParticleCloud` at the reconstructed final Eulerian time;
- `sprayCloud` in the follow-up `sprayFoam` case;
- parcel positions, velocity `U`, diameter `d`, origin IDs, and spray-cloud
  fields such as `mass0`, `nParticle`, `rho`, `sigma`, and `T`.

The tutorial smoke confirms local infrastructure. It does not confirm that a
rectangular-slot spray proxy is already implemented.

## Rectangular-Slot Adaptation Route

Preferred next task:

1. Start from a small rectangular-slot VOF case or the nozzle-coupled case.
2. Add a collector `faceZone` downstream of the slot or at a controlled
   extraction plane.
3. Enable `extractEulerianParticles` with `alpha alpha.water`, `U U`, `rho rho`,
   and `phi phi`.
4. Run a bounded `interFoam` extraction smoke only long enough to create a
   meaningful extracted cloud.
5. Copy the extracted cloud into a follow-up `sprayFoam` case using
   `injectedParticleInjection`.
6. Compute parcel-cloud slice metrics with the schema in
   `docs/openfoam_parcel_metric_handoff_schema.md`.

## Required VOF Fields

The extraction path needs:

- `alpha.water`;
- velocity `U`;
- density field or density function object output as expected by the tutorial;
- flux `phi`;
- a valid collector `faceZone`;
- time directories where the VOF interface crosses the collector.

The existing rectangular-slot VOF cases already produce `alpha.water` and `U`,
but they need a purpose-built collector and a bounded extraction controlDict.

## Possible Injection Approximations

If direct VOF extraction proves too fragile, a rectangular/fan-like spray proxy
can still be approximated by:

- tiling multiple simple injectors across the rectangular aperture;
- using a rectangular distribution of parcel origins with a prescribed diameter
  distribution;
- using `sprayFoam/aachenBomb` model patterns as a dictionary reference while
  replacing the geometry and injection layout.

Those approximations must be labeled as injection assumptions, not resolved
primary atomization.

## What Not To Claim

The later rectangular-slot parcel branch should not claim:

- resolved primary breakup;
- validated atomization;
- experimental agreement;
- production spray CFD;
- DNS/LES-quality breakup;
- statistically stationary fully atomized spray.

Allowed framing:

- post-primary Lagrangian spray proxy;
- VOF-to-Lagrangian extraction smoke;
- rectangular-slot parcel-cloud geometry metrics;
- injection-assumption study;
- not validation.

## Next Bounded Smoke Proposal

Recommended next OpenFOAM task:

```text
Objective:
Adapt the local vofToLagrangian tutorial pattern to a small rectangular-slot
VOF extraction case and one follow-up sprayFoam parcel-cloud smoke.

Limits:
- output outside Git;
- short endTime only;
- one collector plane;
- no production spray run;
- no primary-atomization claims.
```

Success criterion:

```text
rectangular-slot extracted cloud -> sprayFoam cloud -> parcel geometry metrics
```

Failure criterion:

```text
collector or extracted cloud cannot be made coherent without fabricating
dictionaries or overclaiming the physics
```
