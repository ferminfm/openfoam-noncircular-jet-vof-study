# OpenFOAM KH Proxy Time-Resolved Animation Pipeline

This document records the true time-resolved animation route for the hp20/U12
OpenFOAM KH deformation proxy. The animation is generated from actual
alpha.water=0.5 surface frames, not from static summary-card slides.

Scientific framing:

```text
scaled high-density KH deformation proxy, not validated atomization
not resolved primary breakup
```

## Source Data

Expected local case:

```text
stack-validation/20260618-openfoam-high-pressure-kh-vof-probe/hp20_u12_smoke_20260618-042328_r4/case
```

Primary frame source:

```text
postProcessing/alphaSurfaces/*/alpha05.vtp
```

The June 2026 animation upgrade used 25 alpha.water=0.5 VTP frames from
`t=0` through `t=0.012 s`. These are sampled alpha surfaces, not boundary patch
VTP exports.

## Pipeline

1. Convert VTP surfaces to lightweight OBJ frames outside Git:

```bash
python3 scripts/convert_openfoam_vtp_surface_sequence.py \
  --case-root /path/to/hp20_u12/case \
  --output-dir /tmp/openfoam-kh-animation/converted_surfaces \
  --manifest /tmp/openfoam-kh-animation/converted_surfaces/surface_sequence_manifest.json \
  --max-faces 45000
```

2. Render the OBJ frame sequence with headless Blender:

```bash
blender --background \
  --python scripts/render_openfoam_alpha_surface_blender.py -- \
  --manifest /tmp/openfoam-kh-animation/converted_surfaces/surface_sequence_manifest.json \
  --output-dir /tmp/openfoam-kh-animation/frames_surface \
  --summary-json /tmp/openfoam-kh-animation/frames_surface/blender_render_summary.json
```

3. Stamp timestamps and caveats onto the rendered frames:

```bash
python3 scripts/annotate_openfoam_animation_frames.py \
  --render-summary /tmp/openfoam-kh-animation/frames_surface/blender_render_summary.json \
  --output-dir /tmp/openfoam-kh-animation/frames_surface_annotated
```

4. Render the analysis animation from the same VTP sequence:

```bash
MPLCONFIGDIR=/tmp/mpl-openfoam-animation \
python3 scripts/render_openfoam_surface_matplotlib_animation.py \
  --case-root /path/to/hp20_u12/case \
  --output-dir /tmp/openfoam-kh-animation/frames_analysis \
  --video-path /tmp/openfoam-kh-animation/videos/openfoam_hp20_u12_topology_analysis_animation.mp4 \
  --topology-csv results/hp20_u12_alpha_surface_topology_timeseries.csv
```

5. Encode videos with `ffmpeg` outside Git.

The OpenFOAM repo stores only scripts and documentation. Generated OBJ files,
PNG frames, and MP4 videos belong under task-output or another external
artifact directory, not in Git.

## Validation Criteria

The animation is acceptable only if:

- rendered frames come from actual VTP time frames;
- at least 10 distinct rendered frames are detected;
- PNG hashes are not all identical;
- consecutive-frame pixel differences are nonzero and meaningful;
- `ffprobe` confirms a real MP4 stream;
- the video copy says it is a scaled KH deformation proxy, not atomization.

The June 2026 validation classified the upgraded media as:

```text
TRUE_TIME_RESOLVED_ANIMATION
```

## Caveats

The animation shows connected alpha.water=0.5 surface deformation in the
hp20/U12 scaled high-density gas case. It does not show validated atomization,
resolved primary breakup, droplets, ligaments, DNS/LES-quality physics,
experimental agreement, or a statistically stationary spray.
