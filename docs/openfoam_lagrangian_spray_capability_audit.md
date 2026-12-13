# OpenFOAM Lagrangian Spray Capability Audit

Date: 2026-06-18 local workstation time.

## Local Solver Availability

OpenFOAM was sourced process-locally from:

```text
/usr/lib/openfoam/openfoam2406/etc/bashrc
```

Installed solver inventory:

| Solver | Local path | Help summary |
| --- | --- | --- |
| `sprayFoam` | `/usr/lib/openfoam/openfoam2406/platforms/linux64GccDPInt32Opt/bin/sprayFoam` | Transient compressible turbulent flow with a spray particle cloud |
| `DPMFoam` | `/usr/lib/openfoam/openfoam2406/platforms/linux64GccDPInt32Opt/bin/DPMFoam` | Coupled transport of a single kinematic particle cloud with particle-volume-fraction effects |
| `reactingParcelFoam` | `/usr/lib/openfoam/openfoam2406/platforms/linux64GccDPInt32Opt/bin/reactingParcelFoam` | Compressible turbulent flow with reacting multiphase particle clouds and surface film modelling |
| `foamToVTK` | installed | field export |
| `postProcess` | installed | functionObject execution |

No spray, DPM, or reacting parcel simulations were run in this audit.

## Local Tutorials Found

Relevant tutorial roots:

```text
/usr/lib/openfoam/openfoam2406/tutorials/lagrangian/sprayFoam/aachenBomb
/usr/lib/openfoam/openfoam2406/tutorials/lagrangian/DPMFoam/Goldschmidt
/usr/lib/openfoam/openfoam2406/tutorials/lagrangian/reactingParcelFoam/movingInjectorBox
/usr/lib/openfoam/openfoam2406/tutorials/lagrangian/reactingParcelFoam/parcelInBox
/usr/lib/openfoam/openfoam2406/tutorials/lagrangian/reactingParcelFoam/filter
/usr/lib/openfoam/openfoam2406/tutorials/multiphase/interFoam/laminar/vofToLagrangian
```

The strongest local clue for a future branch is the installed
`vofToLagrangian` tutorial set. It contains:

- an `eulerianInjection` case using `interFoam`;
- an `extractEulerianParticles` functionObject in `system/controlDict`;
- follow-up `sprayFoam` cases using `injectedParticleInjection` from the
  extracted Eulerian particle data.

This is not yet adapted to the rectangular-slot jet, but it is locally present
and worth a bounded future audit.

## sprayFoam Tutorial Models

The local `sprayFoam/aachenBomb` tutorial uses:

- `constant/sprayCloudProperties`;
- `coneNozzleInjection`;
- `parcelBasisType mass`;
- `injectionMethod disc`;
- `flowType flowRateAndDischarge`;
- `RosinRammler` size distribution;
- `sphereDrag`;
- `RanzMarshall` heat transfer;
- `liquidEvaporationBoil`;
- `atomizationModel none`;
- `breakupModel ReitzDiwakar`;
- commented `ReitzKHRT` coefficients;
- cloud functions for parcel Reynolds and Weber numbers.

This is useful for a post-primary Lagrangian spray proxy or tutorial smoke. It
does not solve the liquid core primary-breakup problem by itself because the
spray is injected as parcels with prescribed/nozzle-model properties.

## DPMFoam Tutorial Models

The local `DPMFoam/Goldschmidt` tutorial uses:

- `constant/kinematicCloudProperties`;
- `manualInjection`;
- `positionsFile "kinematicCloudPositions"`;
- `ErgunWenYuDrag`;
- gravity;
- `pairCollision`;
- `localInteraction` wall handling.

This is more particle-laden-flow oriented than liquid spray atomization. It may
be useful for understanding parcel output and DPM data structures, but it is
not the next best branch for a liquid-air spray showcase.

## reactingParcelFoam Tutorial Models

The local `reactingParcelFoam/movingInjectorBox` tutorial uses:

- `reactingCloud1Properties`;
- `coneNozzleInjection`;
- moving/time-varying `position` and `direction` tables;
- `parcelBasisType mass`;
- constant-velocity injection;
- `uniform` droplet size distribution;
- water phase composition through `H2O`;
- `standardWallInteraction`.

This is more complex than needed for the next smoke because it includes reacting
parcel infrastructure and thermophysical dictionaries. It may become relevant
for an advanced spray/evaporation branch, not for the immediate geometry proxy.

## Outputs Relevant To Geometry Metrics

Potential Lagrangian outputs for reduced-model reduced geometry metrics:

- parcel positions;
- parcel velocity;
- parcel diameter;
- parcel mass or parcel count weighting;
- cloud number density proxies;
- penetration length;
- transverse spread;
- Sauter mean diameter if computed or derivable from parcel diameters and mass
  weights;
- time-windowed centroid and spread statistics.

These are not alpha.water slice metrics. They would need a separate schema that
labels the source as a Lagrangian parcel spray proxy.

## Rectangular/Fan-Like Injection Potential

Local tutorials indicate that cone/nozzle and injected-particle approaches are
available. A rectangular-slot or fan-like injection can probably be approximated
by:

- multiple point or disc injections tiled across a rectangle;
- extracted VOF Eulerian particles from a rectangular-slot interFoam case;
- a custom later case using `injectedParticleInjection` if the local
  `vofToLagrangian` pipeline is adapted.

This should be a later bounded task. Do not present it as already implemented.

## Recommended Lagrangian Next Step

Run a future `sprayFoam`/VOF-to-Lagrangian audit task, not a production spray
study:

```text
Objective: copy the local vofToLagrangian tutorial outside Git, run a bounded
dry-run or very short smoke, inspect generated Lagrangian particle fields, and
design a rectangular-slot parcel geometry metric schema.
```

This branch would be a post-primary spray proxy and data-pipeline experiment.
It is not a replacement for resolved primary breakup.

## Subsequent Smoke Result

The bounded tutorial smoke was later run outside Git and passed:

```text
VOF_TO_LAGRANGIAN_SMOKE_PASSED
```

See:

```text
docs/vof_to_lagrangian_tutorial_inventory.md
docs/vof_to_lagrangian_smoke_plan.md
docs/openfoam_lagrangian_branch_final_decision.md
docs/openfoam_parcel_metric_handoff_schema.md
docs/sprayfoam_rect_slot_proxy_adaptation_plan.md
results/openfoam_vof_to_lagrangian_smoke_summary.json
```

The result supports a future rectangular-slot post-primary parcel-cloud proxy.
It does not change the primary-atomization conclusion.
