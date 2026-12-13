# OpenFOAM KH Proxy Media Asset Inventory

## Source Inputs

The media package uses existing postprocessing outputs only:

- hp20/U12 morphology contact sheet:
  `stack-validation/20260618-openfoam-high-pressure-kh-vof-probe/hp20_u12_smoke_20260618-042328_r4/diagnostics_hp20_u12/nozzle_coupled_morphology_contact_sheet.png`
- hp20/U12 alpha.water=0.5 topology contact sheet:
  `stack-validation/20260618-openfoam-hp20-u12-surface-topology-audit/diagnostics/hp20_u12_topology_contact_sheet.png`
- component-count history:
  `stack-validation/20260618-openfoam-hp20-u12-surface-topology-audit/diagnostics/hp20_u12_component_count_history.png`
- largest-component dominance plot:
  `stack-validation/20260618-openfoam-hp20-u12-surface-topology-audit/diagnostics/hp20_u12_largest_component_fraction.png`

No OpenFOAM solver, mesh generation, or raw surface conversion is part of this
media step.

## Generated Task-Output Assets

Generated assets are staged outside Git under:

`stack-validation/20260619-openfoam-kh-proxy-media-assets/assets`

Expected files:

- `openfoam_kh_proxy_hero_panel.png`
- `openfoam_kh_proxy_topology_evidence_panel.png`
- `openfoam_kh_proxy_pipeline_panel.png`
- `openfoam_kh_proxy_summary_card.png`
- `openfoam_kh_proxy_thumbnail.png`

The optional MP4 preview, if present, remains outside Git:

`stack-validation/20260619-openfoam-kh-proxy-media-assets/openfoam_kh_proxy_showcase_preview.mp4`

## Repo-Safe Copies

Selected small PNGs are copied into:

`docs/assets/openfoam-kh-proxy/`

They are documentation images only. Raw OpenFOAM time directories, VTK/VTU/VTP
surface files, logs, MP4s, `.foam`, and `.blend` files remain excluded from Git.
