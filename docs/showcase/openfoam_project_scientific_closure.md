# OpenFOAM Project Scientific Closure

Date: 2026-06-22.

## Final Classification

`SCOPE_LOCKED_DIAGNOSTIC_CASE_STUDY`

This project is closed as:

`OpenFOAM v2406 CPU/MPI rectangular-slot VOF study and topology-audited scaled high-density gas KH deformation proxy.`

It is not closed as validated atomization, resolved primary breakup, resolved
spray, production CFD, DNS/LES-quality atomization, experimental agreement, or
a public hero-animation package.

## What Was Achieved

- Reusable OpenFOAM rectangular-slot VOF case templates and workflow scripts.
- CPU/MPI bounded-run engineering with raw solver outputs kept outside Git.
- Nondimensional regime design and mesh/runtime feasibility reasoning.
- A high-density gas hp20/U12 KH-deformation proxy with gas-density factor 20,
  liquid velocity 12 m/s, estimated gas-side Weber number about 53.3, final
  physical time 0.012 s, 661,248 cells, and 16 x 12 slot resolution.
- Alpha.water=0.5 topology audit over 25 frames showing no persistent detached
  breakup components.
- Corrected reconstruction fidelity metrics after coordinate-frame, cKDTree,
  strict-area, profile, and temporal-error fixes.
- A diagnostic visual-review package that documents why the local visual route
  stops.

## What Was Not Achieved

- Validated atomization.
- Resolved primary breakup.
- Resolved spray.
- Physical droplets or ligaments as achieved results.
- DNS/LES-quality atomization.
- Production CFD.
- Experimental agreement.
- Statistically stationary atomized spray.
- Public-showcase-ready hero animation.

## Reusable Scientific Outputs

- `cases/` templates.
- `scripts/design_openfoam_atomization_parameters.py`.
- `scripts/analyze_openfoam_alpha_surface_topology.py`.
- `scripts/audit_openfoam_vtp_surface_dimensions.py`.
- `scripts/audit_openfoam_surface_mesh_quality.py`.
- `scripts/compare_openfoam_surface_reconstruction_v2.py`.
- Compact CSV/JSON summaries under `results/`.
- Reproducibility and limitation docs under `docs/` and `docs/showcase/`.

## Diagnostic-Only Outputs

All smoothed, thickened, remeshed, volume-contour, Blender, and animation
outputs are visual aids derived from existing `alpha.water` data. They add no
CFD resolution and no new physics. The render-only rescue is a diagnostic/review
package, not a public hero animation.

## Possible follow-up studies

- Basilisk/liquid-gas AMR for local primary-breakup morphology.
- HPC OpenFOAM VOF with higher resolution, longer window, and topology metrics
  planned before the run.
- Parcel-spray follow-up only after a credible detached/extracted source exists.
