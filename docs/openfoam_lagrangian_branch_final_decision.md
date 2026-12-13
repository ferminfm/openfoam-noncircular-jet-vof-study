# OpenFOAM Lagrangian Branch Final Decision

Date: 2026-06-18 local workstation time.

## Classification

```text
VOF_TO_LAGRANGIAN_SMOKE_PASSED
```

The local `vofToLagrangian` tutorial path is usable for a bounded
post-primary parcel-cloud smoke. It is worth one later rectangular-slot
adaptation task focused on parcel geometry metrics.

It does not change the primary-atomization conclusion:

```text
MOVE_PRIMARY_ATOMIZATION_TO_BASILISK_KEEP_OPENFOAM_FOR_GEOMETRY
```

Primary breakup remains a Basilisk/liquid-gas or HPC OpenFOAM topic, not a
local laptop `interFoam` escalation.

## Evidence

| Item | Result |
| --- | --- |
| Tutorial copied outside Git | yes |
| `eulerianInjection` shortened smoke | passed |
| Eulerian solver | `interFoam` |
| Eulerian final time | `0.012 s` |
| Extracted Eulerian particles | 820 |
| Eulerian cloud fields | `positions`, `U`, `d`, `origId`, `origProcId`, `soi`, `tag` |
| Follow-up spray case | `lagrangianParticleInjection` |
| Spray solver | `sprayFoam` |
| Spray final time | `0.012 s` |
| Spray cloud | `sprayCloud` |
| Spray parcels from log | 820 |
| Spray log D10/D32/Dmax | 1742.42 / 2178.73 / 3595.52 micrometers |
| Spray log 95% mass penetration | 0.143225 m |
| Compact sample metrics | `results/openfoam_parcel_metric_schema_sample.csv` |

The compact sample is based on the reconstructed ASCII `eulerianParticleCloud`.
The follow-up `sprayCloud` was present, but its cloud files were binary in this
smoke, so detailed spray-cloud parsing is deferred.

## Interpretation

The result proves that the local OpenFOAM installation includes a functioning
VOF-to-Lagrangian tutorial pipeline:

```text
interFoam alpha.water field -> extractEulerianParticles -> sprayFoam parcel cloud
```

That is valuable for post-primary non-circular jet geometry metrics:

- parcel count per axial slice;
- parcel-weighted centroid and spread;
- penetration length;
- diameter moments such as D10 and D32;
- velocity statistics;
- source metadata tying the cloud to a VOF extraction or injection assumption.

It is not evidence that OpenFOAM has resolved rectangular-slot primary
atomization locally. The parcel branch begins after a cloud is extracted or
injected.

## Limitations

- The smoke used the stock tutorial geometry, not the rectangular-slot jet.
- The tutorial streamwise direction is effectively `y`, while this repo uses
  `z` as the axial coordinate.
- The follow-up spray cloud was not deeply parsed because the written cloud
  fields were binary.
- No stationary spray statistics were attempted.
- No experimental or physical validation was performed.
- The breakup model in `sprayFoam` acts on parcels; it does not resolve the VOF
  liquid core primary breakup.

## Decision

OpenFOAM remains useful in two branches:

1. `interFoam` VOF geometry-proxy evidence and alpha.water metrics.
2. `vofToLagrangian` / `sprayFoam` post-primary parcel-cloud metrics.

OpenFOAM is not the recommended local route for resolved primary atomization on
this laptop. Use Basilisk/liquid-gas or an HPC OpenFOAM plan for that physics.

## Next Recommended Task

Run one bounded rectangular-slot VOF-to-Lagrangian adaptation:

- add a collector faceZone to a small rectangular-slot or nozzle-coupled VOF
  case;
- extract Eulerian particles from alpha.water;
- run one short `sprayFoam` follow-up;
- parse parcel geometry metrics;
- keep all generated output outside Git;
- preserve `physical_validation=false` and
  `primary_atomization_resolved=false`.
