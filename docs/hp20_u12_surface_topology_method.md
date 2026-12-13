# hp20/U12 Surface Topology Method

## Objective

The hp20/U12 diagnostic projections showed as many as 12 projected liquid
components. Projection counts alone cannot prove detached 3D liquid structures,
so this audit analyzes the actual alpha.water = 0.5 VTP surface topology.

## Surface Format

The relevant files are VTP XML PolyData:

`postProcessing/alphaSurfaces/<time>/alpha05.vtp`

Each file contains:

- `Points`: Float32 3D coordinates
- `connectivity`: Int32 polygon vertex connectivity
- `offsets`: Int32 polygon offsets

The arrays are inline binary/base64 data. OpenFOAM v2406 writes a connectivity
header length that can be larger than the inline payload, but the payload and
offsets are internally consistent. The parser therefore uses the available
aligned payload when this OpenFOAM VTP quirk is present.

## Script

Primary script:

`scripts/analyze_openfoam_alpha_surface_topology.py`

The script uses Python standard-library parsing for the VTP data and optional
matplotlib only for plots. It does not require PyVista, VTK Python, ParaView, or
meshio.

The [audit command](../README.md#rechecking-hp20u12-with-external-surfaces)
takes a case root and writes summaries to a temporary directory. The sampled
VTP files are external inputs.

## Connected Components

For each alpha.water = 0.5 VTP frame:

1. Parse points, polygon connectivity, and offsets.
2. Treat each polygon as a face.
3. Build connected components by face adjacency through shared vertex IDs.
4. Report component counts and largest-component dominance.

No coordinate quantization is needed for the VTP path because polygon
connectivity is explicit. The output JSON records `quantization_tolerance = 0.0`
and `connectivity_method = VTP polygon connectivity shared vertices`.

## Detached-Component Proxy

A non-largest component is counted as a detached-size candidate when:

- face count is at least 50; and
- face fraction is at least 0.002 of the total alpha.water = 0.5 surface.

The persistence flag requires a candidate in at least two consecutive
saved frames. It does not match components across frames. The time series
counts all components, while the component CSV lists the ten largest per
frame at most.

## Outputs

Repository outputs:

- `results/hp20_u12_alpha_surface_topology_summary.json`
- `results/hp20_u12_alpha_surface_topology_timeseries.csv`
- `results/hp20_u12_alpha_surface_topology_components.csv`

Task-output diagnostics:

- `diagnostics/hp20_u12_topology_contact_sheet.png`
- `diagnostics/hp20_u12_component_count_history.png`
- `diagnostics/hp20_u12_largest_component_fraction.png`

Optional alpha-level checks for alpha.water = 0.05 and 0.95 were written under:

`stack-validation/20260618-openfoam-hp20-u12-surface-topology-audit/alpha_level_checks`

Those off-level checks help diagnose threshold sensitivity, but the primary
breakup-proxy decision is based on alpha.water = 0.5 topology.
