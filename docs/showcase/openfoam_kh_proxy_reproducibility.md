# OpenFOAM KH Proxy Reproducibility

## Design estimates and topology

The [reproduction instructions](../../README.md#reproduction) cover parameter
design from the checkout and topology analysis with an external case. Set
`CASE_ROOT` to that case directory for the rendering examples below.

To regenerate the presentation panels from the included PNGs and summaries,
install Pillow in your Python environment and run from the repository root.

```bash
python3 scripts/generate_openfoam_kh_proxy_media_assets.py --output-dir validation-output/panels
```

## Generate True Time-Resolved Animation

If the hp20/U12 case exists locally and Blender is available, convert and render
the actual alpha.water=0.5 VTP frame sequence outside Git:

```bash
python3 scripts/convert_openfoam_vtp_surface_sequence.py \
  --case-root "$CASE_ROOT" \
  --output-dir /tmp/openfoam-kh-animation/converted_surfaces \
  --manifest /tmp/openfoam-kh-animation/converted_surfaces/surface_sequence_manifest.json

blender --background \
  --python scripts/render_openfoam_alpha_surface_blender.py -- \
  --manifest /tmp/openfoam-kh-animation/converted_surfaces/surface_sequence_manifest.json \
  --output-dir /tmp/openfoam-kh-animation/frames_surface \
  --summary-json /tmp/openfoam-kh-animation/frames_surface/blender_render_summary.json

python3 scripts/annotate_openfoam_animation_frames.py \
  --render-summary /tmp/openfoam-kh-animation/frames_surface/blender_render_summary.json \
  --output-dir /tmp/openfoam-kh-animation/frames_surface_annotated
```

The matplotlib analysis renderer is available as a fallback or companion
diagnostic:

```bash
MPLCONFIGDIR=/tmp/mpl-openfoam-animation \
python3 scripts/render_openfoam_surface_matplotlib_animation.py \
  --case-root "$CASE_ROOT" \
  --output-dir /tmp/openfoam-kh-animation/frames_analysis \
  --video-path /tmp/openfoam-kh-animation/openfoam_hp20_u12_topology_analysis_animation.mp4 \
  --topology-csv results/hp20_u12_alpha_surface_topology_timeseries.csv
```

Generated OBJ files, PNG frames, and MP4 files are not committed to this repo.
Only scripts, compact summaries, and documentation belong in Git.

## Raw Outputs Not Committed

The repo intentionally excludes:

- OpenFOAM time directories.
- `processor*` directories.
- VTK/VTU/VTP/STL/OBJ fields and surfaces.
- logs, frames, MP4s, `.foam`, `.blend`, and solver workspaces.

Those files are generated artifacts and remain under stack-validation roots.

## Compact results

See the [topology summary](../../results/hp20_u12_alpha_surface_topology_summary.json)
and the [case metrics](../../results/openfoam_kh_proxy_key_metrics.csv).

## Caveat

Reproducibility here means reproducing the documented data product and topology
classification from existing local output. It does not mean the case is
validated atomization, resolved spray breakup, production CFD, experimental
agreement, or a statistically stationary atomized spray.
