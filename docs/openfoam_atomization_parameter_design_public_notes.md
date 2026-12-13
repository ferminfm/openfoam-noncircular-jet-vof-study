# OpenFOAM Atomization Parameter Design Public Notes

Date: 2026-06-18 local workstation time.

## Public Explanation

This OpenFOAM branch is best presented as a disciplined CPU/MPI CFD scoping
study for non-circular liquid-jet geometry metrics. It deliberately reports a
negative boundary for laptop-scale primary atomization:

```text
the local OpenFOAM VOF cases produced stable connected deformation, not
ligaments, detached liquid volumes, droplets, or validated atomization.
```

That is a useful result. It shows the workflow can run bounded VOF cases,
extract alpha.water geometry metrics, generate surfaces, audit parcel-cloud
routes, and identify when the physics target exceeds the local setup.

## How To Explain The New Parameter Insight

Use this wording:

```text
The earlier U=8 cases had high liquid Weber number but low aerodynamic Weber
number. That likely explains why the interface deformed but stayed connected.
```

Avoid saying:

```text
OpenFOAM cannot atomize jets.
```

The correct statement is narrower:

```text
This local OpenFOAM setup did not reach credible primary-breakup morphology
within the tested mesh, velocity, and runtime envelope.
```

## Aerodynamic Weber Wording

Recommended public/research sentence:

```text
For still-air rectangular-slot jets, gas inertia matters. Recasting the design
with an aerodynamic Weber number shows that U=8-U=20 m/s was likely too weak
for wind-induced/KH breakup in this geometry, even though the liquid Weber
number looked large.
```

Do not present the heuristic bands as universal transition thresholds.

## Why Future Primary Atomization Needs More

Future primary atomization needs at least one of:

- much higher physical velocity with serious mesh and HPC budget;
- gas coflow/crossflow if the target is explicitly wind-induced/KH breakup;
- adaptive mesh refinement near the interface;
- a solver better matched to liquid-gas breakup exploration, such as Basilisk.

More local laptop `interFoam` velocity escalation is not the best next step.
