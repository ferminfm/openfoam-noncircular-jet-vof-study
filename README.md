# A rectangular-slot jet in OpenFOAM: a VOF diagnostic study

**Fermín Franco Medrano** · [MIT license](LICENSE)

Does a wavy jet from a non-circular slot separate into distinct liquid bodies?
This study used the volume-of-fluid (VOF) method in OpenFOAM v2406 to examine
the geometry of a water jet issuing from a 2 × 1 mm rectangular slot.

**The jet developed a wavy, predominantly connected core.** In the high-density
gas case, one connected component accounted for at least 97.9% of the interface
faces in every saved frame. The study found no persistent evidence of detached
liquid at the chosen threshold. It did not resolve primary breakup or validate
atomization.

## What was simulated

Early runs varied the domain length, mesh and inlet conditions. Cross sections
of `alpha.water`, the liquid volume fraction, provided estimates of area,
centroid and aspect ratio along the jet. A [local window](docs/local_quasi_steady_window_assessment.md)
showed relatively stable upstream geometry while the front was still advancing.
A separate [particle extraction attempt](docs/rect_slot_lagrangian_spray_proxy_assessment.md)
on the 8 m/s nozzle case collected zero particles.

The [hp20/U12 case](cases/rect_slot_nozzle_coupled_hp20_u12_kh_template/)
tested whether stronger gas-side forcing would produce Kelvin–Helmholtz-like
deformation. The name refers to the gas density multiplier and inlet speed.

| Quantity | Recorded setup |
| --- | --- |
| Solver | `interFoam`, four CPU/MPI ranks, laminar model, zero gravity |
| Geometry | 15 mm duct feeding a 60 mm downstream domain |
| Mesh | 661,248 hexahedral cells, 16 × 12 across the slot |
| Inlet | 12 m/s axial reference velocity with imposed fluctuations |
| Liquid and gas densities | 1,000 and 20 kg/m³, respectively |
| Surface tension | 0.072 N/m |
| Physical time | 2 ms initial run, continued to 12 ms, saved every 0.5 ms |

The [estimated gas Weber number](docs/high_pressure_kh_probe_rationale.md)
is 53.3 using a hydraulic diameter of 1.333 mm and a reference relative speed
of 12 m/s. The case scales gas density to 20 times the model baseline.
It does not simulate a pressure vessel or establish a breakup threshold.

## What the surface data show

The [audit](docs/hp20_u12_surface_topology_method.md) grouped polygons that
share vertex IDs on the `alpha.water = 0.5` surface. A component other than
the largest qualified for further inspection if it contained at least 50
faces **and** 0.2% of that frame's faces.

![Total surface components reached 26. Only the frames at 9 and 12 ms contained a secondary component above both size thresholds.](docs/assets/openfoam-kh-proxy/openfoam_kh_proxy_component_history.png)

The first saved frame showing outlet contact was at 6 ms. Both qualifying components
touched that boundary, one at 9 ms (580 faces) and one at 12 ms (1,492 faces).
No two consecutive frames contained a qualifying component. This test counts
frames with candidates and does not track individual objects.

[Run summary](results/high_pressure_kh_probe_summary.json) ·
[Topology summary](results/hp20_u12_alpha_surface_topology_summary.json) ·
[All 25 frames](results/hp20_u12_alpha_surface_topology_timeseries.csv) ·
[Component bounds](results/hp20_u12_alpha_surface_topology_components.csv)

## Limitations

- Outlet interaction limits interpretation of the later downstream data.
  The runs do not establish global statistical stationarity.
- Face counts depend on the mesh, sampling interval and volume-fraction
  threshold. They do not measure liquid volume or droplet count. The
  [final surface](results/openfoam_hp20_u12_raw_surface_quality.json) has
  open and nonmanifold edges.
- The waviness was KH-like in appearance. The study did not isolate the
  Kelvin–Helmholtz mechanism from the imposed random inlet fluctuations.
  There was no unperturbed control run or analysis of wavelength or growth rate.
- The laminar model limits physical interpretation. The study includes no
  grid-convergence demonstration, DNS/LES validation or comparison with
  experiments. Reconstruction and rendering add no flow resolution.

## Reproduction

Run the examples from the repository root in Bash. Raw fields, sampled
surfaces, solver logs and videos are excluded. Paths beginning with
`stack-validation/` in historical records identify external runs.

### From this checkout

The design script uses only the Python standard library. The following
commands regenerate five files in a temporary directory and compare them
with the checked-in results. The matrices contain estimates. A row does
not imply a solver run.

```bash
out=$(mktemp -d)
python3 scripts/design_openfoam_atomization_parameters.py --output-dir "$out"
for file in "$out"/openfoam_atomization_*; do
  cmp "$file" "results/$(basename "$file")" || break
done
```

The analysis tests use NumPy, SciPy and VTK. The suite has been checked
with Python 3.13.5, NumPy 2.5.5, SciPy 1.18.1 and VTK 9.7.2.

```bash
python3 -m unittest discover -s tests -v
```

### Baseline OpenFOAM smoke test

The [runner](scripts/run_rect_slot_smoke.sh) copies the
[small baseline template](cases/rect_slot_jet_vof_template/) and runs
`blockMesh` and `interFoam` to 0.002 s. Use OpenFOAM v2406 with its tutorials,
Bash and GNU `timeout`. Set `OPENFOAM_BASHRC` if your installation differs.
Preflight checks for at least 5 GiB free on the root filesystem by default.

```bash
export OPENFOAM_BASHRC=/usr/lib/openfoam/openfoam2406/etc/bashrc
bash scripts/preflight_openfoam.sh &&
  OUTPUT_ROOT="$HOME/stack-validation/openfoam-rect-slot" RANKS=1 bash scripts/run_rect_slot_smoke.sh
```

For four ranks, set `RANKS=4` in the command above. This also requires
`decomposePar` and `mpirun`. The runner prints the output directory on success.

### Rechecking hp20/U12 with external surfaces

The [recorded run](docs/high_pressure_kh_probe_assessment.md) used `setFields`
to fill the duct before solving. The template stops at 0.002 s by default.
The shell runners omit duct initialization and surface sampling. The original
continuation procedure and sampling dictionary are absent, so the full 12 ms
result cannot be reproduced from this checkout alone.

If you have the original case, set `CASE_ROOT` to the directory containing
`postProcessing/alphaSurfaces/<time>/alpha05.vtp`. Boundary patch exports
from `foamToVTK` cannot substitute for these files.

```bash
audit=$(mktemp -d)
python3 scripts/analyze_openfoam_alpha_surface_topology.py \
  --case-root "$CASE_ROOT" \
  --output-json "$audit/summary.json" \
  --output-csv "$audit/timeseries.csv" \
  --component-csv "$audit/components.csv" \
  --plot-dir "$audit/plots"
```

Matplotlib is optional for plots. Check for `status` of `success`, 25 analyzed
frames and an empty `errors` list before comparing the metrics. The component
CSV lists up to ten components per frame.

## Repository layout

| Directory | Contents |
| --- | --- |
| [cases/](cases/) | Nine OpenFOAM templates with initial fields, properties and dictionaries |
| [docs/](docs/) | [Case study](docs/showcase/openfoam_rectangular_slot_case_study.md), design notes, run assessments and figures |
| [results/](results/) | CSV histories and JSON summaries for individual runs and design estimates |
| [scripts/](scripts/) | Case runners, geometry and topology analysis, reconstruction, rendering and exploratory ML baselines |
| [tests/](tests/) | Regression tests for analysis, data handling and artifact checks |

## How to cite

Franco Medrano, Fermín (2026). *A rectangular-slot jet in OpenFOAM: a VOF diagnostic study*.
Software, case templates and diagnostic results.
[openfoam-noncircular-jet-vof-study](https://github.com/ferminfm/openfoam-noncircular-jet-vof-study).
Include the commit hash of the version you used (`git rev-parse HEAD`).
