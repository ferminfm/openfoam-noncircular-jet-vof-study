# OpenFOAM Next Branch Decision

Date: 2026-06-18 local workstation time.

## Primary Atomization Route

Classification:

```text
BASILISK_PRIMARY_ATOMIZATION_NEXT
```

The final OpenFOAM VOF KH/nozzle-coupled probe produced deformation but not
breakup. For primary atomization morphology, do not keep escalating laptop
`interFoam` runs. The next primary-breakup route should be Basilisk/liquid-gas
or an HPC OpenFOAM plan, not another local VOF velocity/mesh chase.

## Secondary OpenFOAM Branch

OpenFOAM still has one useful next branch:

```text
SPRAYFOAM_AUDIT_NEXT
```

This is not a primary atomization branch. It is a local Lagrangian spray and
VOF-to-Lagrangian data-pipeline audit.

Update after the bounded tutorial smoke:

```text
VOF_TO_LAGRANGIAN_SMOKE_PASSED
```

The next local OpenFOAM spray task should be a rectangular-slot adaptation of
the VOF-to-Lagrangian extraction path, still framed as a post-primary
parcel-cloud proxy.

## Why Not More Laptop interFoam?

The branch already tested:

- higher velocity (`U=4`, `U=8`);
- refined slot meshes (8 x 6 and 16 x 12 cells);
- nozzle-coupled geometry;
- controlled inlet perturbation;
- alpha.water surface extraction;
- morphology metrics.

The best result was connected waviness and deformation. That is useful, but not
breakup. More laptop `interFoam` escalation risks producing expensive smooth
runs or numerical artifacts without improving the scientific conclusion.

## Future sprayFoam Smoke Task

Proposed later task:

```text
Objective:
Run a bounded local sprayFoam or vofToLagrangian tutorial smoke outside Git and
design parcel-based geometry metrics for reduced-model handoff.

Source tutorials:
/usr/lib/openfoam/openfoam2406/tutorials/lagrangian/sprayFoam/aachenBomb
/usr/lib/openfoam/openfoam2406/tutorials/multiphase/interFoam/laminar/vofToLagrangian

Limits:
- no production spray run;
- no validation claims;
- no system OpenFOAM patching;
- no heavy output in Git;
- first use dry-run or very short smoke only.

Expected outputs:
- solver/tutorial inventory;
- parcel field schema;
- penetration/spread/SMD proxy plan;
- caveated comparison with alpha.water VOF geometry metrics.
```

## Decision Matrix

| Branch | Decision | Reason |
| --- | --- | --- |
| More laptop `interFoam` primary-breakup runs | Stop | Evidence stayed smooth/deformed but not breakup |
| HPC OpenFOAM VOF | Keep as roadmap | Requires much larger mesh/time and controlled setup |
| `sprayFoam` tutorial/audit | Recommended secondary OpenFOAM task | Local solver and tutorials are available |
| Local VOF-to-Lagrangian audit | Recommended after spray inventory | Local tutorial exists and is relevant |
| `DPMFoam` | Lower priority | More particle-laden-flow oriented |
| `reactingParcelFoam` | Lower priority for now | More complex than needed |
| Basilisk/liquid-gas | Recommended primary atomization route | Better suited for AMR/interface breakup exploration |

## Practical Next Step

Use the passed `vofToLagrangian` smoke as evidence for one later
rectangular-slot parcel-cloud adaptation. In parallel planning, prepare a
Basilisk/liquid-gas primary atomization branch for actual breakup morphology.
