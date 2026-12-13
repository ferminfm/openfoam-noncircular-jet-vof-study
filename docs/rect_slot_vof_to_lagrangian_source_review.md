# Rectangular-Slot VOF-to-Lagrangian Source Review

Date: 2026-06-18 local workstation time.

## Purpose

This note reviews what can be reused from the passed local `vofToLagrangian`
tutorial smoke for a rectangular-slot post-primary Lagrangian spray proxy.

The goal is not to claim resolved primary atomization. The OpenFOAM VOF branch
remains:

```text
OPENFOAM_VOF_GEOMETRY_PROXY_READY
OPENFOAM_VOF_PRIMARY_ATOMIZATION_NOT_ACHIEVED
```

## Passed Tutorial Smoke

See the [tutorial smoke summary](../results/openfoam_vof_to_lagrangian_smoke_summary.json).

Classification:

```text
VOF_TO_LAGRANGIAN_SMOKE_PASSED
```

The tutorial smoke demonstrated this local pipeline:

```text
interFoam alpha.water field -> extractEulerianParticles -> eulerianParticleCloud -> sprayFoam -> sprayCloud
```

## Tutorial Extraction Mechanics

The tutorial `eulerianInjection` case uses a functionObject:

```text
type            extractEulerianParticles;
libs            (fieldFunctionObjects);
faceZone        collector;
alpha           alpha.water;
alphaThreshold  0.1;
nLocations      20;
U               U;
rho             rho;
phi             phi;
```

The collector is a `faceZone` built from a patch using `topoSet`.
`extractEulerianParticles` tracks connected alpha regions crossing that
collector and writes an `eulerianParticleCloud` when a region is collected.

The functionObject source notes that direct `postProcess` usage is not
available, but `interFoam -postProcess` can replay existing time directories in
solver post-processing mode without advancing a new simulation.

## Tutorial Cloud Names And Fields

Clouds from the passed tutorial smoke:

| Stage | Cloud |
| --- | --- |
| VOF extraction | `eulerianParticleCloud` |
| sprayFoam follow-up | `sprayCloud` |

Fields found:

```text
positions
U
d
origId
origProcId
soi
tag
mass0
nParticle
rho
sigma
T
active
typeId
```

The reconstructed tutorial `eulerianParticleCloud` was ASCII and could be
parsed for compact metric samples. The tutorial follow-up `sprayCloud` existed
but was written in binary form for many fields.

## Reusable Pieces

Reusable for the rectangular-slot source:

- `extractEulerianParticles` functionObject structure;
- `collector` faceZone pattern;
- `alpha.water`, `U`, and `phi` field requirements;
- `interFoam -postProcess` replay route for existing time directories;
- `injectedParticleInjection` follow-up design if a nonempty
  `eulerianParticleCloud` exists;
- parcel metric schema in `docs/openfoam_parcel_metric_handoff_schema.md`.

Tutorial-specific pieces:

- original tutorial geometry and streamwise axis;
- tutorial collector patch and injector face setup;
- `rho` field naming, which is not needed for the rectangular VOF case because
  the available `phi` is volumetric, not mass flux;
- tutorial cloud time history and parcel counts.

## Rectangular-Slot Implication

For the rectangular-slot VOF cases, extraction will only produce a meaningful
particle cloud if VOF alpha regions actually cross the collector as collected
regions. A smooth connected jet can create an in-progress connected region
without generating particles. That outcome is scientifically meaningful: it
means the current VOF output is still a connected geometry proxy, not a source
of detached post-primary parcels.
