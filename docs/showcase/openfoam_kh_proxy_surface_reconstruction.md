# OpenFOAM KH Proxy Surface Reconstruction Quality Gate

This note documents the reconstruction-quality gate for the hp20/U12
OpenFOAM KH-proxy visualization.

The raw alpha.water=0.5 surface remains the scientific baseline. Reconstructed
meshes are render aids derived from existing alpha.water data; they do not add
CFD resolution or new physics.

Required caveat:

`Smoothed/thickened surface is a rendering reconstruction from alpha.water data, not additional CFD resolution.`

## Scope

- Source case:
  `stack-validation/20260618-openfoam-high-pressure-kh-vof-probe/hp20_u12_smoke_20260618-042328_r4/case`
- Primary extracted surface:
  `postProcessing/alphaSurfaces/0.012/alpha05.vtp`
- Optional visual envelope surfaces:
  `alpha005.vtp`, `alpha05.vtp`, and `alpha095.vtp`
- Raw solver outputs and generated reconstruction meshes remain outside Git.

## Gate Workflow

1. Audit the raw final alpha.water=0.5 surface for points, faces, boundary
   edges, non-manifold edges, connected components, area, aspect-ratio proxy,
   and normal/orientation consistency.
2. Create faithful and visual reconstruction candidates outside Git.
3. Compare candidates against the raw surface with bounding-box, centroid,
   downstream-front, component-count, area, and sampled nearest-point metrics.
4. Render still candidates with Blender Cycles using OptiX/CUDA.
5. Select a recipe for the next animation pass only if the still gate resolves
   the dominant wireframe appearance without hiding the deformation.

## Reusable Commands

Raw mesh-quality audit:

```bash
python3 scripts/audit_openfoam_surface_mesh_quality.py \
  --input-vtp /path/to/alpha05.vtp \
  --output-json results/openfoam_hp20_u12_raw_surface_quality.json \
  --output-csv results/openfoam_hp20_u12_raw_surface_quality.csv
```

Candidate reconstruction:

```bash
python3 scripts/reconstruct_openfoam_surface_for_render.py \
  --input-vtp /path/to/alpha05.vtp \
  --mode voxel_remesh_visual \
  --output-obj /tmp/openfoam-kh-reconstruction/voxel_remesh_visual.obj \
  --manifest /tmp/openfoam-kh-reconstruction/voxel_remesh_visual.json
```

Fidelity comparison:

```bash
python3 scripts/compare_openfoam_surface_reconstruction.py \
  --baseline-obj /tmp/openfoam-kh-reconstruction/clean_raw.obj \
  --candidate-manifest /tmp/openfoam-kh-reconstruction/voxel_remesh_visual.json \
  --output-json /tmp/openfoam-kh-reconstruction/fidelity.json \
  --output-csv /tmp/openfoam-kh-reconstruction/fidelity.csv
```

## Scientific Limits

Safe framing:

`OpenFOAM v2406 CPU/MPI rectangular-slot VOF study and topology-audited scaled high-density gas KH deformation proxy.`

Required caveat:

`Not validated atomization and not resolved primary breakup.`

Do not claim validated atomization, resolved primary breakup, resolved spray,
physical droplets or ligaments as achieved results, DNS/LES-quality atomization,
production CFD, experimental agreement, or statistically stationary spray.
