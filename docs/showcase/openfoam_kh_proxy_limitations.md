# OpenFOAM KH Proxy Limitations

## Core Limits

- No validated atomization.
- No persistent detached alpha.water=0.5 components.
- No experimental comparison.
- No statistical stationarity claim.
- No DNS/LES-quality breakup claim.
- Limited local mesh resolution and runtime budget.

## Why the Result Remains Useful

The hp20/U=12 case is a scaled high-density gas proxy that pushes the OpenFOAM
VOF branch into a stronger deformation regime. It documents a boundary of local
applicability: connected KH-like waviness can be shown and audited, but resolved
primary atomization is not supported.

## Same-Mesh Escalation Risk

Increasing velocity on the same 16 x 12 slot-cell mesh could amplify visual
texture and outlet artifacts without making the result more physical. The
topology audit already found that late disconnected candidates were
outlet-adjacent and nonpersistent.

## HPC-Grade Confirmation Would Need

- Higher transverse slot resolution, at least 24 x 18 or 32 x 24 for a serious
  follow-up and likely higher for physical claims.
- A longer downstream window so outlet interaction does not contaminate
  late-time topology.
- Carefully controlled inflow/nozzle turbulence or shear forcing.
- Surface-area and connected-component metrics planned before the run.
- Storage and checkpoint policy for raw fields and surfaces.
- Experimental or literature comparison before validation language.
