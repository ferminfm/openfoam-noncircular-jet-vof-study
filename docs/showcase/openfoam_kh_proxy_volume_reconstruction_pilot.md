# hp20/U12 Volume Reconstruction Pilot

## Five-frame comparison

The pilot compared surfaces reconstructed from the volume field with the
corresponding raw interface at five saved times. The external records included
a frame selection, a manifest and still renders.

- Comparison and gate artifacts include:
  - `PILOT_FIDELITY_MATRIX.json`
  - `PILOT_FIDELITY_MATRIX.csv`
  - `PILOT_GATE_DECISION.md`
  - `PILOT_SELECTED_RECIPE.json`
  - `BLENDER_PILOT_RENDER_MANIFEST.json`
  - `VISUAL_GATE_ASSESSMENT.md`

## Corrections to the initial comparison

- The review found the original pilot metrics mixed raw OpenFOAM coordinates with render-facing `blender-zxy` candidate coordinates.
- The comparison script now aligns candidate meshes back into the raw-baseline coordinate frame before computing distances, profiles, extents, and temporal deltas.
- Temporal coherence now tracks reconstruction-error changes relative to the same-time raw baseline instead of flagging normal physical front progression as a reconstruction jump.
- The corrected comparison passed the raw/clean baseline identity check.
  See the [visual review](openfoam_visual_line_human_decision.md) for differences
  between the other methods. These reconstructions add no CFD resolution.
