# hp20/U12 Surface File Inventory

## Source

- Case root: `stack-validation/20260618-openfoam-high-pressure-kh-vof-probe/hp20_u12_smoke_20260618-042328_r4/case`
- Audit output root: `stack-validation/20260618-openfoam-hp20-u12-surface-topology-audit`
- Prior classification: `HIGH_PRESSURE_KH_DEFORMED_BUT_NOT_BREAKUP`

This inventory distinguishes true sampled alpha.water iso-surface outputs from
`foamToVTK` boundary patch exports.

## Inventory Files

Generated under the task output root:

- `postprocessing_file_inventory.txt`
- `alpha_surface_file_inventory.txt`
- `boundary_vtp_inventory.txt`
- `surface_file_type_inventory.txt`

Counts:

- `postProcessing` files: 75
- alpha-surface files: 75
- `foamToVTK` boundary patch VTP files: 125

## Actual Alpha-Surface Outputs

The true interface/sampled-surface files are under:

`case/postProcessing/alphaSurfaces/<time>/`

Each saved time contains:

- `alpha005.vtp`: alpha.water = 0.05 surface
- `alpha05.vtp`: alpha.water = 0.5 surface
- `alpha095.vtp`: alpha.water = 0.95 surface

There are 25 saved times and 3 alpha levels per time, giving the 75 surface
files reported by the previous run. The audit uses `alpha05.vtp` as the primary
topology target because it is the alpha.water = 0.5 phase-interface proxy.

## Boundary Patch Exports

The files under:

`case/VTK/case_*/boundary/*.vtp`

are `foamToVTK` boundary patch exports. They include patches such as
`inletNozzle`, `nozzleFacePlate`, `nozzleWalls`, `outlet`, and `sides`. These
files are useful for viewing case boundaries, but they are not alpha.water
interface topology and are not used for detached liquid component classification.

## Format

Both the sampled alpha surfaces and the boundary patches are VTP XML PolyData
files with inline binary/base64 data arrays. The topology audit parses only the
`postProcessing/alphaSurfaces/*/alpha05.vtp` files for the primary alpha.water
= 0.5 connected-component analysis.
