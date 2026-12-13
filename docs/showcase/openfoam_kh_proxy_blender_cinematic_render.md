# OpenFOAM KH Proxy Blender Cinematic Render

This document records the Blender cinematic render upgrade for the hp20/U12
OpenFOAM KH deformation proxy. It is a render-only pass using existing
alpha.water=0.5 VTP frames. It does not rerun OpenFOAM and does not change the
scientific classification.

Scientific caveat: this remains an OpenFOAM v2406 CPU/MPI rectangular-slot VOF
study and topology-audited scaled high-density gas KH deformation proxy. It is
not validated atomization and not resolved primary breakup.

## Source Data

Primary local frame source:

```text
stack-validation/20260618-openfoam-high-pressure-kh-vof-probe/hp20_u12_smoke_20260618-042328_r4/case/postProcessing/alphaSurfaces/*/alpha05.vtp
```

The cinematic pass uses the same 25 alpha.water=0.5 surface frames from
`t=0` through `t=0.012 s` as the topology audit and prior animation passes.

## Why This Pass Exists

The earlier v2 animation was technically time-resolved and confirmed that the
surface is `SURFACE_THIN_BUT_3D`, but it still looked like a diagnostic plot
rather than a public showcase render. The cinematic pass improves presentation
quality by adding:

- Blender Cycles rendering with NVIDIA OptiX;
- transparent/specular water-like surface material;
- darker studio background with floor, wall, rectangular-slot reference, and
  flow-axis marker;
- oblique time-resolved view;
- multiview context frames;
- final-frame flyby/probe camera travel;
- small caveat/timestamp overlays.

These are visual-context changes only. They do not imply higher-fidelity CFD,
validated atomization, or resolved spray physics.

## Commands

Convert VTP surfaces to visualization-only OBJ frames outside Git:

```bash
python3 scripts/convert_openfoam_vtp_surface_sequence.py \
  --case-root stack-validation/20260618-openfoam-high-pressure-kh-vof-probe/hp20_u12_smoke_20260618-042328_r4/case \
  --surface-glob 'postProcessing/alphaSurfaces/*/alpha05.vtp' \
  --output-dir stack-validation/20260621-openfoam-blender-cinematic-render-upgrade/converted_meshes \
  --manifest stack-validation/20260621-openfoam-blender-cinematic-render-upgrade/converted_meshes/surface_sequence_manifest.json \
  --max-faces 35000 \
  --axis-map blender-zxy
```

Render the oblique Blender sequence:

```bash
blender --background \
  --python scripts/render_openfoam_kh_cinematic_blender.py -- \
  --manifest stack-validation/20260621-openfoam-blender-cinematic-render-upgrade/converted_meshes/surface_sequence_manifest.json \
  --output-dir stack-validation/20260621-openfoam-blender-cinematic-render-upgrade/frames_oblique_blender \
  --summary-json stack-validation/20260621-openfoam-blender-cinematic-render-upgrade/logs/oblique_render_summary.json \
  --mode oblique-sequence \
  --width 1280 --height 720 --samples 32 --device OPTIX
```

Render the multiview source sequence:

```bash
blender --background \
  --python scripts/render_openfoam_kh_cinematic_blender.py -- \
  --manifest stack-validation/20260621-openfoam-blender-cinematic-render-upgrade/converted_meshes/surface_sequence_manifest.json \
  --output-dir stack-validation/20260621-openfoam-blender-cinematic-render-upgrade/frames_multiview_blender \
  --summary-json stack-validation/20260621-openfoam-blender-cinematic-render-upgrade/logs/multiview_render_summary.json \
  --mode multiview-sequence \
  --width 960 --height 540 --samples 24 --device OPTIX
```

Render the final-frame flyby:

```bash
blender --background \
  --python scripts/render_openfoam_kh_cinematic_blender.py -- \
  --manifest stack-validation/20260621-openfoam-blender-cinematic-render-upgrade/converted_meshes/surface_sequence_manifest.json \
  --output-dir stack-validation/20260621-openfoam-blender-cinematic-render-upgrade/frames_final_flyby \
  --summary-json stack-validation/20260621-openfoam-blender-cinematic-render-upgrade/logs/flyby_render_summary.json \
  --mode final-frame-flyby \
  --width 1280 --height 720 --samples 32 --flyby-frames 42 --device OPTIX
```

## Render Outputs

Generated media stay outside this OpenFOAM repository:

```text
stack-validation/20260621-openfoam-blender-cinematic-render-upgrade/videos/openfoam_hp20_u12_blender_oblique_cinematic.mp4
stack-validation/20260621-openfoam-blender-cinematic-render-upgrade/videos/openfoam_hp20_u12_blender_multiview_cinematic.mp4
stack-validation/20260621-openfoam-blender-cinematic-render-upgrade/videos/openfoam_hp20_u12_blender_final_frame_flyby.mp4
stack-validation/20260621-openfoam-blender-cinematic-render-upgrade/videos/openfoam_hp20_u12_blender_showcase_v3.mp4
```

Hero stills:

```text
stack-validation/20260621-openfoam-blender-cinematic-render-upgrade/stills/openfoam_hp20_u12_hero_oblique.png
stack-validation/20260621-openfoam-blender-cinematic-render-upgrade/stills/openfoam_hp20_u12_final_frame_probe_view.png
stack-validation/20260621-openfoam-blender-cinematic-render-upgrade/stills/openfoam_hp20_u12_multiview_contact.png
```

## Validation Summary

Blender 4.5.10 LTS detected the NVIDIA GeForce RTX 5070 Laptop GPU through
OptiX, and a tiny Cycles test render completed before full rendering.

The final v3 showcase candidate is:

- H.264/yuv420p;
- 1280 x 720;
- 12 fps;
- 246 frames;
- 20.5 seconds;
- about 733 KB;
- generated from actual alpha.water=0.5 VTP frames plus a final-frame flyby;
- validated as non-static by frame extraction and frame-difference checks.

The oblique and multiview sequences each contain 25 unique time-resolved frames.
The final-frame flyby contains 42 unique camera-travel frames over the last
surface frame; it is visual inspection, not additional simulated time.

Visual quality classification:

```text
BLENDER_CINEMATIC_SHOWCASE_READY
```

## Limitations

- The source surface is physically thin, so multiview context remains important.
- A slight render-only solidify modifier is applied for visible surface
  thickness; it is a visualization aid, not a geometry or solver claim.
- The topology audit remains unchanged: no persistent detached alpha.water=0.5
  breakup components were supported.
- The result is still a scaled KH deformation proxy, not validated atomization,
  not resolved primary breakup, not DNS/LES, not production CFD, and not
  experimental agreement.
