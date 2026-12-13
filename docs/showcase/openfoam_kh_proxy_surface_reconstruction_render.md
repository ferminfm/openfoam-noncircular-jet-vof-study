# OpenFOAM KH Proxy Surface Reconstruction Render

This note documents the final-frame render reconstruction pass for the
hp20/U12 OpenFOAM KH-proxy visualization.

The previous final-frame scene-design pass improved framing and lighting, but
the raw alpha.water=0.5 surface still read as a wire-like triangulated shell.
This pass keeps the scientific data boundary explicit while creating
visualization-only meshes that render as more continuous surfaces.

## Source Data

- Case:
  `stack-validation/20260618-openfoam-high-pressure-kh-vof-probe/hp20_u12_smoke_20260618-042328_r4/case`
- Final alpha.water=0.5 VTP:
  `postProcessing/alphaSurfaces/0.012/alpha05.vtp`
- Supplemental alpha-band VTP files:
  `alpha005.vtp` and `alpha095.vtp`
- Raw OpenFOAM outputs remain outside Git.

The final alpha.water=0.5 frame contains 42,794 points and 85,252 faces before
cleanup. The surface is thin but 3D and remains the faithful extracted
iso-surface.

## Reconstruction Modes

The reconstruction utility creates render intermediates outside Git:

```bash
python3 scripts/reconstruct_openfoam_alpha_surface_for_render.py \
  --input-vtp /path/to/alpha05.vtp \
  --mode voxel_remesh_visual \
  --output-obj /tmp/openfoam-kh-recon/voxel_remesh_visual.obj \
  --manifest /tmp/openfoam-kh-recon/voxel_remesh_visual.json
```

Supported modes:

- `clean_raw`: faithful cleaned alpha.water=0.5 surface.
- `smooth_visual`: smoothed visual render aid.
- `solidify_visual`: visual-only thickened shell.
- `voxel_remesh_visual`: smoothed, voxel-quantized, visual-only thickened shell.
- `alpha_band_visual`: layered alpha=0.005/0.5/0.95 visual envelope.

These outputs are rendering aids. They are not higher-resolution CFD and do not
change the OpenFOAM solution.

Required caveat:

`Smoothed/thickened surface is a rendering reconstruction from alpha.water data, not additional CFD resolution.`

## Render Decision

The best review candidate from the v5 reconstructed still matrix was:

`stack-validation/20260621-openfoam-surface-reconstruction-render/best_reconstructed_still.png`

It uses:

- mode: `voxel_remesh_visual`
- material: `smooth_deep_aqua`
- context: `dark_studio_fluid_only`
- camera: `downstream_zoom_oblique`

The raw faithful surface remains useful as evidence, but it still shows
striping/triangulation. The voxel-remesh visual candidate gives the most
continuous filled surface while preserving the recognizable downstream
deformation geometry.

## Review Package

Task-output files:

- `RECONSTRUCTED_STILL_CONTACT_SHEET.png`
- `RECONSTRUCTED_STILL_TOP_CANDIDATES.png`
- `reconstructed_still_candidate_metrics.json`
- `RECONSTRUCTED_SURFACE_DECISION.md`

The candidate is classified as
`RECONSTRUCTED_SURFACE_READY_FOR_HUMAN_REVIEW`, not yet as a video baseline.

## Scientific Limits

Safe framing:

`OpenFOAM v2406 CPU/MPI rectangular-slot VOF study and topology-audited scaled high-density gas KH deformation proxy.`

Required caveat:

`Not validated atomization and not resolved primary breakup.`

Do not claim validated atomization, resolved primary breakup, resolved spray,
physical droplets or ligaments as an achieved result, DNS/LES-quality
atomization, production CFD, experimental agreement, or statistically
stationary spray.
