# vofToLagrangian Tutorial Inventory

Date: 2026-06-18 local workstation time.

## Source Tutorial

```text
/usr/lib/openfoam/openfoam2406/tutorials/multiphase/interFoam/laminar/vofToLagrangian
```

Working copy of the tutorial

```text
stack-validation/20260618-openfoam-vof-to-lagrangian-spray-smoke/tutorial_work/vofToLagrangian
```

The copied tutorial is outside Git. It must not be committed.

## Subcases

| Subcase | Solver | Role |
| --- | --- | --- |
| `eulerianInjection` | `interFoam` | Generates alpha.water VOF structures and uses `extractEulerianParticles` |
| `lagrangianParticleInjection` | `sprayFoam` | Uses extracted particle cloud through `injectedParticleInjection` |
| `lagrangianDistributionInjection` | `sprayFoam` | Uses extracted distribution through `injectedParticleDistributionInjection` |

Top-level `Allrun` runs `eulerianInjection`, then both spray follow-up cases
when not in test mode. The smoke test requires a shorter run.

## Allrun / Allclean Structure

Files present:

```text
Allrun
Allclean
eulerianInjection/Allrun
eulerianInjection/Allclean
lagrangianParticleInjection/Allrun
lagrangianParticleInjection/Allclean
lagrangianDistributionInjection/Allrun
lagrangianDistributionInjection/Allclean
```

The `eulerianInjection/Allrun` sequence is:

```text
blockMesh
topoSet -dict system/topoSetDict.createBlockage
subsetMesh -overwrite blockage -patch bottom
topoSet -dict system/topoSetDict.createPatch
topoSet -dict system/topoSetDict.createCollector
restore0Dir
decomposePar
setFields -parallel
interFoam -parallel
reconstructPar
```

The spray follow-up `Allrun` scripts copy Lagrangian data from the latest
`eulerianInjection` time into `0/lagrangian` and `0/uniform/lagrangian`, then
run `sprayFoam`.

## Eulerian Extraction Case

`eulerianInjection/system/controlDict`:

```text
application     interFoam;
endTime         0.2;
deltaT          1e-4;
writeInterval   0.001;
adjustTimeStep  yes;
maxCo           0.5;
maxAlphaCo      1;
```

Function object:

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

The function object writes particle data at write times. The collector is a
faceZone derived from the `sides` patch.

Mesh:

```text
scale:       0.05
base cells:  75 x 75 x 75
```

Initialization:

```text
setFields faceToFace injectorFaces
alpha.water = 1
U = (0 -15 0)
```

## Follow-Up sprayFoam Cases

Both follow-up cases use:

```text
application     sprayFoam;
startFrom       latestTime;
endTime         0.5;
deltaT          1e-4;
maxCo           0.1;
maxDeltaT       1e-3;
```

`lagrangianParticleInjection/constant/sprayCloudProperties` uses:

```text
type            injectedParticleInjection;
cloud           eulerianParticleCloud;
parcelBasisType fixed;
massTotal       6.0e-6;
```

`lagrangianDistributionInjection/constant/sprayCloudProperties` uses:

```text
type            injectedParticleDistributionInjection;
cloud           eulerianParticleCloud;
parcelBasisType mass;
binWidth        0.1e-3;
parcelsPerInjector 500;
applyDistributionMassTotal yes;
```

Both cases set:

```text
atomizationModel none;
breakupModel    ReitzDiwakar;
```

The breakup model acts on prescribed/extracted parcels. This is not resolved
primary atomization.

## Reference sprayFoam/aachenBomb

Reference path:

```text
/usr/lib/openfoam/openfoam2406/tutorials/lagrangian/sprayFoam/aachenBomb
```

Cloud dictionary:

```text
constant/sprayCloudProperties
```

Important model entries:

```text
type              coneNozzleInjection;
injectionMethod   disc;
flowType          flowRateAndDischarge;
sizeDistribution  RosinRammler;
atomizationModel  none;
breakupModel      ReitzDiwakar; // ReitzKHRT available as commented coefficients
```

Useful output fields for later parcel metrics are expected under Lagrangian
cloud time directories, including parcel positions, velocity `U`, diameter `d`,
mass or count weighting depending on injection model, and cloud metadata.

## Inventory Decision

The local tutorial infrastructure is real and relevant. It supports a bounded
post-primary parcel-cloud smoke test, but it should be kept separate from
primary atomization claims.
