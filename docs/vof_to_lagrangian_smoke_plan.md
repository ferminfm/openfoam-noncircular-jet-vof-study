# vofToLagrangian Smoke Plan

Date: 2026-06-18 local workstation time.

## Decision

Selected plan:

```text
B. run only the first interFoam/eulerianInjection piece
D. if extracted parcels appear, run only one follow-up sprayFoam case with the extracted particles
```

The top-level tutorial `Allrun` is not run as-is because it would run the full
`eulerianInjection` case to `t=0.2 s` and then two `sprayFoam` cases to
`t=0.5 s`. That is broader than a bounded smoke.

## Working Copy

```text
stack-validation/20260618-openfoam-vof-to-lagrangian-spray-smoke/tutorial_work/vofToLagrangian
```

All generated OpenFOAM outputs remain under the task output root and outside
Git.

## Planned Safety Edits In Copied Case

The copied case can be shortened without modifying system OpenFOAM or the repo:

| Case | Original | Smoke setting |
| --- | --- | --- |
| `eulerianInjection` | `endTime 0.2`, `writeInterval 0.001` | `endTime 0.012`, `writeInterval 0.002` |
| `lagrangianParticleInjection` | `endTime 0.5`, `writeInterval 0.01` | `endTime 0.012`, `writeInterval 0.002` |

The selected follow-up is `lagrangianParticleInjection`, not
`lagrangianDistributionInjection`, because it is the simpler direct
`injectedParticleInjection` path.

## Execution Bounds

The intended commands are run only from the copied working tree:

```text
timeout 900 ./Allrun        # from eulerianInjection after shortening
timeout 300 ./Allrun        # from lagrangianParticleInjection only if Lagrangian output exists
```

The second command is skipped if the first command does not produce meaningful
`lagrangian` data.

## Acceptance Criteria

The smoke is useful if:

- `eulerianInjection` reaches the shortened final time;
- `extractEulerianParticles` writes a Lagrangian cloud or particle data;
- the follow-up `sprayFoam` case can copy the extracted cloud and run briefly;
- parcel fields such as position, `U`, `d`, or related cloud metadata can be
  identified;
- all outputs stay outside Git.

## Stop Conditions

Stop with a blocker if:

- OpenFOAM setup fails;
- copied tutorial cannot be shortened safely;
- the smoke runtime becomes excessive;
- no meaningful parcel output can be identified;
- follow-up `sprayFoam` requires chemistry, dictionary, or system changes beyond
  the copied tutorial;
- any output would imply resolved primary atomization.

## Scientific Framing

This is a VOF-to-Lagrangian extraction and post-primary parcel-cloud smoke. It
is not resolved primary atomization, not validated spray, not DNS/LES-quality
atomization, not production spray CFD, and not experimental agreement.

## Smoke Outcome

The shortened smoke was executed from the copied tutorial under the task output
root.

| Stage | Result |
| --- | --- |
| `eulerianInjection` | passed to `t=0.012` |
| `extractEulerianParticles` | produced `eulerianParticleCloud` |
| Extracted particles | 820 at the reconstructed final time |
| `lagrangianParticleInjection` | passed to `t=0.012` |
| Follow-up cloud | `sprayCloud` |
| Spray parcels from log | 820 |

Compact repo summaries:

```text
results/openfoam_vof_to_lagrangian_smoke_summary.json
results/openfoam_parcel_metric_schema_sample.csv
```

The smoke is classified `VOF_TO_LAGRANGIAN_SMOKE_PASSED`. The useful next
branch is a rectangular-slot adaptation for post-primary parcel geometry
metrics, not a primary atomization claim.
