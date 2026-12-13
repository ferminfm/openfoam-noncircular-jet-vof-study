# Historical evidence bundle

The [summary](../../results/openfoam_case_study_evidence_summary.json) records
two builds on 2026-06-22 from the same external inputs. These checks covered
packaging of existing results. They did not repeat the simulation.

The original inventory, schema, reconstruction inputs and assembled bundles
are outside this repository. The legacy wrapper expects `EVIDENCE_INPUT_DIR`
to contain `evidence_source_inventory.json` and `evidence_schema.json`, with
the inventory pointing to the source files. It writes to a new `bundle/`
directory under its output argument.

See the [reproduction instructions](../../README.md#reproduction) for checks
that can be run from the checkout alone.

## Reproducibility checks
- Metrics JSON equal: True
- Metrics CSV equal: True
- Markdown equal after normalization: True
- Manifest source entries equal: True
- Source hash equality: True
- Validator A/B: PASS / PASS
- Dry-run status: True

## Evidence output
- OPENFOAM_CASE_STUDY_EVIDENCE.md
- openfoam_case_study_metrics.json
- openfoam_case_study_metrics.csv
- artifact_manifest.json
- CHECKSUMS.sha256
- README.md

## Key nondimensional and workflow values
- gas_density_factor: 20
- liquid_velocity_m_per_s: 12
- estimated_gas_side_weber_number: 53.3333
- mesh_cells: 661248
- slot_resolution: 16 x 12
- final_time_s: 0.012
