# Fidelity of the reconstructed surfaces

Date: 2026-06-22.

The reconstruction review assessed how accurately visualizations preserve the sampled geometry.

## Evidence Basis

- Corrected recovery metrics fixed the coordinate-frame, cKDTree, strict-area,
  profile, and temporal-error defects.
- `clean_raw` passed strict five-frame fidelity as a sanity baseline, but it
  remains a diagnostic faithful surface with thin/open-surface limitations.
- `smooth_preserving` passed visual-tolerance checks across five frames, but
  strict corrected fidelity was only 1/5 and the render still showed banding,
  striations, and top-view weakness.
- `voxel_remesh_visual` and `volume_contour` did not pass strict corrected
  fidelity and retained area/component or temporal concerns.
- The render-only rescue improved material, exposure, lighting, and shading, but
  did not change geometry and remained human-review-only.
