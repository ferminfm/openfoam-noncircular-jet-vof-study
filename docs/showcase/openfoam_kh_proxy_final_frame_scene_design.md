# OpenFOAM KH Proxy Final-Frame Scene Design

This note records the final-frame still design pass for the hp20/U12
OpenFOAM KH proxy visualization. It uses existing alpha.water=0.5 surface
output only. No OpenFOAM solver was run and no new CFD case was created.

## Why Full Animation Was Paused

The earlier Blender v3 render proved that the alpha.water=0.5 surface could be
rendered with Cycles/OptiX and visible 3D context, but the result still read as
a diagnostic cyan shell. A later water-material polish pass correctly stopped
at the still-quality gate: the surface looked pale, the wall/nozzle context
dominated the frame, and full-video rendering would have repeated a weak visual
recipe.

This pass therefore focuses on final-frame stills before any additional
time-resolved animation work.

## Scene Strategy

The v5 still strategy intentionally reduces context and focuses on the final
downstream deformation region:

- dark studio background rather than white walls;
- minimal or no wall/nozzle geometry in the primary candidates;
- downstream zoom and probe-close perspective cameras;
- whole-jet and side/top views only as context;
- stronger saturated aqua material for readability;
- optional render-only Solidify thickness for visual-aid candidates.

Visual-only thickness, when used, is a Blender rendering aid only. It does not
alter the simulation output and must not be interpreted as physical interface
thickness.

## Outputs

Task output root:

```text
stack-validation/20260621-openfoam-final-frame-scene-design
```

Key review artifacts:

```text
STILL_TEST_CONTACT_SHEET_V5.png
STILL_TEST_CONTACT_SHEET_V5_TOP.png
selected_final_frame_candidate_v5.png
still_candidate_metrics.json
```

The primary selected review candidate is:

```text
stack-validation/20260621-openfoam-final-frame-scene-design/still_tests_v5/deep_aqua_specular__fluid_only_dark_studio__downstream_zoom_oblique/deep_aqua_specular_fluid_only_dark_studio_downstream_zoom_oblique.png
```

This candidate was selected because it shows the downstream deformation region
without the dominant wall/nozzle blocks that degraded the previous stills. It
is a human-review candidate, not an approved final public poster.

## Renderer

Renderer script:

```text
scripts/render_openfoam_kh_final_frame_stills.py
```

The renderer supports:

- material presets for faithful alpha surfaces, semi-opaque water,
  deep-aqua/specular water, and visual-thickened water;
- context presets from fluid-only dark studio to minimal nozzle reference;
- downstream, probe-close, whole-jet, top, side, front, and multiview cameras;
- OptiX/CUDA GPU selection through Blender Cycles;
- JSON summaries for each still render.

Generated stills, copied OBJ meshes, logs, and Blender artifacts remain outside
Git under the task output root.

## Scientific Framing

Safe claim:

```text
OpenFOAM v2406 CPU/MPI rectangular-slot VOF study and topology-audited scaled high-density gas KH deformation proxy.
```

Required caveat:

```text
Not validated atomization and not resolved primary breakup.
```

The topology audit found no persistent detached alpha.water=0.5 breakup
components. These stills are visualization and communication aids for a scaled
KH deformation proxy, not evidence of validated atomization, resolved primary
breakup, DNS/LES-quality atomization, production CFD, or experimental
agreement.
