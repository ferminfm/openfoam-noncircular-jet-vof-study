# OpenFOAM KH Proxy 3D Animation Visual-Depth Repair

## Purpose

The first true time-resolved hp20/U12 animation passed distinct-frame
validation, but the main surface view still looked too much like a flat side-on
silhouette. This repair pass audits whether the alpha.water=0.5 VTP surface is
actually 3D and replaces the public showcase candidate with an oblique/multiview
render when the geometry supports it.

Scientific caveat: this remains a topology-audited scaled high-density KH
deformation proxy. It is not validated atomization and not resolved primary
breakup.

## Surface Dimensionality

Script:

```bash
python3 scripts/audit_openfoam_vtp_surface_dimensions.py \
  --case-root stack-validation/20260618-openfoam-high-pressure-kh-vof-probe/hp20_u12_smoke_20260618-042328_r4/case \
  --output-json results/openfoam_hp20_u12_surface_dimension_audit.json \
  --output-csv results/openfoam_hp20_u12_surface_dimension_audit.csv
```

Result:

```text
classification=SURFACE_THIN_BUT_3D
frames=25
dx=0.005091662984341383 m
dy=0.004034801851958036 m
dz=0.060259769816184416 m
```

The surface is not collapsed to 2D. The smallest global extent is about 6.7% of
the axial extent, so the correct interpretation is thin-but-3D rectangular-slot
geometry.

## Why The Earlier Render Looked Flat

The earlier Blender path converted OpenFOAM coordinates from `(x, y, z)` to
Blender `(z, x, y)`, then used a camera looking mostly along Blender `Z`. That
view preserved axial progression and slot width but visually hid the OpenFOAM
`y` depth. For a long thin surface, that produced a valid but weak side-on
silhouette.

The updated Blender renderer now supports an oblique camera and better lighting.
In this repair pass, the Blender oblique pass was still less legible than the
matplotlib multiview rendering, so the v2 showcase uses matplotlib oblique and
multiview panels.

## Visual Repair Strategy

The selected v2 strategy is:

- oblique 3D panel using display axes `axial z`, `slot width x`, and
  `slot depth y`;
- side projection: `z` versus `x`;
- top/depth projection: `z` versus `y`;
- front/exit-depth context: `x` versus `y`;
- timestamp and caveat text on every frame;
- no static summary-only segment.

Generated MP4 files remain outside this OpenFOAM repository:

```text
stack-validation/20260621-openfoam-3d-animation-visual-depth-repair/videos/openfoam_hp20_u12_oblique_3d_surface_animation.mp4
stack-validation/20260621-openfoam-3d-animation-visual-depth-repair/videos/openfoam_hp20_u12_multiview_surface_animation.mp4
stack-validation/20260621-openfoam-3d-animation-visual-depth-repair/videos/openfoam_hp20_u12_showcase_animation_v2.mp4
```

## Validation Result

The v2 showcase candidate is:

- h264/yuv420p MP4;
- 1280 x 720;
- 3 fps;
- 50 frames;
- about 16.67 seconds;
- under 8 MB;
- 50 unique extracted frames in validation;
- not classified as a static slideshow.

Visual-depth classification:

```text
THIN_BUT_3D_WITH_MULTIVIEW_CONTEXT
```

The topology result is unchanged: the alpha.water=0.5 audit did not support
persistent detached breakup components.
