# Rectangular-Slot Lagrangian Spray Proxy Assessment

Date: 2026-06-18 local workstation time.

## Classification

```text
RECT_SLOT_EXTRACTION_BLOCKED
```

The rectangular-slot VOF-to-Lagrangian extraction was configured and run in a
copied workspace, but it produced no meaningful extracted particles.

## What Was Attempted

Source:

```text
stack-validation/20260617-openfoam-kh-primary-breakup-probe/kh_nozzle_u8_perturbed_20260617-232728_r4/case
```

Workspace:

```text
stack-validation/20260618-openfoam-rect-slot-vof-to-lagrangian-proxy/rect_slot_extraction_work
```

Commands:

```text
topoSet -dict system/topoSetDict.extractCollector
interFoam -postProcess -time '0:0.004' -fields '(alpha.water U phi)'
```

The first extraction attempt used `alphaThreshold=0.1`. The single conservative
adjustment used `alphaThreshold=0.5`.

## Result

| Item | Result |
| --- | --- |
| Collector faceZone | created, 7,296 faces |
| OpenFOAM postprocess replay | succeeded with `interFoam -postProcess` |
| New `interFoam` simulation | not run |
| `eulerianParticleCloud` directories | written |
| Meaningful particle positions | none |
| Collected particles | 0 |
| Late particles in progress | 1 connected region |
| `sprayFoam` follow-up | skipped |
| Parcel slice metrics | not written |

Empty `U`, `d`, `soi`, and `tag` field files were written under the copied
workspace. No `positions` file was present at `t=0.004`, and the field files
contain `0()`.

## Scientific Interpretation

This is a useful negative result. The stock OpenFOAM `vofToLagrangian`
extraction path can consume detached/extracted VOF particles in the tutorial,
but the current rectangular-slot VOF output remains a connected jet. The
extractor sees a connected region in progress at the collector and does not
emit parcels.

That outcome reinforces the earlier VOF conclusion:

```text
OPENFOAM_VOF_GEOMETRY_PROXY_READY
OPENFOAM_VOF_PRIMARY_ATOMIZATION_NOT_ACHIEVED
```

The result should not be treated as a failed installation or missing solver.
It is a morphology and extraction-semantics limitation of the current VOF data.

## The reduced-geometry model Metric Status

The current rectangular-slot extraction does not produce parcel metrics suitable
for the reduced-geometry model. The alpha.water geometry metrics remain the valid OpenFOAM output
from this branch.

The prior tutorial smoke still supports the concept of a post-primary parcel
metric schema, but a rectangular-slot parcel cloud would require either:

- a VOF case that actually creates detached volumes crossing a collector;
- a solver run with the extraction function active during an appropriate event;
- or an explicit `sprayFoam` rectangular/fan-like injector proxy labeled as an
  injection-assumption study.

## Caveat

The extraction used existing `interFoam` fields. No new primary-breakup
simulation was run and no parcel cloud was fabricated.
No atomization, validation, production CFD, DNS/LES,
experimental agreement, or stationarity claim is made.
