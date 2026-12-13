# hp20/U12 Next OpenFOAM Decision

## Recommendation

`D. stop local OpenFOAM and move primary atomization to Basilisk`

Secondary condition:

`E. require HPC OpenFOAM before any more VOF atomization work`

## Basis

The hp20/U12 topology audit did not find persistent detached alpha.water = 0.5
surface components. The case has one dominant connected core in every frame,
with intermittent small or outlet-adjacent components.

The previous high-pressure probe already consumed a substantial local runtime
budget and reached the downstream outlet by the later frames. Extending the same
16 x 12 slot-cell mesh longer would mainly increase outlet contamination, not
answer the primary-breakup question.

## Rejected Next Steps

### A. refine hp20/U12 to 24 x 18 or 32 x 24

This is scientifically more defensible than increasing velocity on the same
mesh, but it is likely beyond the cost-effective local laptop path for repeated
morphology probing. It belongs in an HPC OpenFOAM plan if OpenFOAM VOF remains
the chosen route.

### B. run hp20/U16 on the same 16 x 12 mesh

This is not recommended as the primary next step. It may amplify instability,
but the current topology evidence says the limiting issue is not merely velocity;
the 3D alpha.water = 0.5 surface still behaves as a connected core and the late
run is outlet-contaminated.

### C. extend hp20/U12 longer

Rejected. The active front already reaches the outlet, and the outlet-adjacent
components are part of the interpretation risk.

## Practical Path

For primary atomization morphology:

- move to Basilisk/liquid-gas AMR for local exploratory work; or
- design an HPC OpenFOAM VOF run with higher transverse resolution, a longer
  downstream window, and surface-topology metrics planned from the start.

For this repo:

- keep OpenFOAM VOF as a geometry-proxy and boundary-of-applicability branch;
- keep hp20/U12 as a high-density KH deformation probe, not a breakup result;
- use surface topology metrics to avoid overclaiming projection artifacts as
  detached droplets.
