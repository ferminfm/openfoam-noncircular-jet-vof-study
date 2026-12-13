# Rectangular-Slot extractEulerianParticles Setup

Date: 2026-06-18 local workstation time.

## Workspace

Extraction workspace:

```text
stack-validation/20260618-openfoam-rect-slot-vof-to-lagrangian-proxy/rect_slot_extraction_work
```

The workspace is outside Git and was copied from the selected KH/nozzle-coupled
VOF source. The copied data include:

- `constant/`;
- `system/`;
- `0/`;
- reconstructed written time directories through `0.004`.

Generated `lagrangian` outputs in this workspace must not be committed.

## Collector FaceZone

Collector dictionary:

```text
system/topoSetDict.extractCollector
```

Collector definition:

```text
box     (-0.0061 -0.0041 0.0199) (0.0061 0.0041 0.0201);
normal  (0 0 1);
cos     0.001;
```

`topoSet` result:

```text
collector faceZone size: 7296 faces
created coarse faces:   14
```

The collector was created in the copied workspace only.

## FunctionObject

The copied workspace `system/controlDict` was adapted to include:

```text
type            extractEulerianParticles;
libs            (fieldFunctionObjects);
faceZone        collector;
alpha           alpha.water;
alphaThreshold  0.1;   // first attempt
nLocations      20;
U               U;
phi             phi;
```

`rho` was omitted intentionally. The source `phi` is volumetric flux, so
`extractEulerianParticles` does not need to divide by density.

## Commands Attempted

Initial direct utility attempt:

```text
postProcess -time '0:0.004'
```

Result:

```text
failed lookup of alpha.water
```

Conservative retry with explicit fields:

```text
postProcess -time '0:0.004' -fields '(alpha.water U phi)'
```

Result:

```text
alpha.water and U loaded, but surfaceScalarField phi was not loaded
```

Successful solver-context postprocess replay:

```text
interFoam -postProcess -time '0:0.004' -fields '(alpha.water U phi)'
```

This did not advance a new solver simulation. It replayed existing time
directories in solver post-processing mode.

## Extraction Attempts

Attempt 1:

```text
alphaThreshold = 0.1
collector z    = 0.020 m
```

Result:

```text
Collected particles: 0
Particles in progress at late times: 1
```

Attempt 2, the single conservative adjustment allowed by the runbook:

```text
alphaThreshold = 0.5
collector z    = 0.020 m
```

Result:

```text
Collected particles: 0
Particles in progress at late times: 1
```

Empty `eulerianParticleCloud` field files were written, but there was no
`positions` file and no nonzero parcel count. This is not a meaningful
rectangular-slot extracted parcel cloud.

## Interpretation

The result is consistent with the VOF morphology assessment: the selected
source contains a connected deformed jet, not detached liquid volumes crossing
the collector. The extractor tracks one connected region in progress but does
not collect particles.

Because no particles were extracted, the `sprayFoam` follow-up was intentionally
skipped. Running `sprayFoam` on an empty or fabricated cloud would not satisfy
the task objective.
