# OpenFOAM Rectangular-Slot VOF Diagnostic Case Study

## 1. Question

Did the waviness observed in the rectangular jet correspond to sustained
detachment of liquid? The saved surfaces support a predominantly connected,
deforming jet. The study did not resolve primary breakup or validate atomization.

## 2. Why a rectangular slot?

A rectangle has distinct long and short axes. Measuring liquid area alone
can hide changes in shape, so the analysis also estimates transverse
extents, aspect ratio and orientation at axial stations. The [geometry
study](../local_quasi_steady_window_assessment.md) asks where these
quantities become relatively stable during startup.

## 3. Mathematical And Nondimensional Design

The route was framed through inertial, capillary, viscous, and density-ratio
scales. Representative definitions used for case reasoning were:

$$
Re_l = \frac{\rho_l U_l D_h}{\mu_l}
$$

$$
We_l = \frac{\rho_l U_l^2 D_h}{\sigma}
$$

$$
We_g = \frac{\rho_g (U_l - U_g)^2 D_h}{\sigma}
$$

$$
Oh_l = \frac{\mu_l}{\sqrt{\rho_l \sigma D_h}}
      = \frac{\sqrt{We_l}}{Re_l}
$$

where $\rho_l$ and $\rho_g$ are liquid and gas densities, $U_l$ and $U_g$ are
liquid and gas reference velocities, $D_h$ is a slot hydraulic or effective
length scale, $\mu_l$ is liquid viscosity, and $\sigma$ is surface tension.

The main lesson was that liquid Weber number alone was not enough for this
local OpenFOAM route. Gas-side forcing matters for KH-like deformation, so the
strongest local case used a gas-density factor of 20 and a liquid inlet velocity
of 12 m/s. The supported evidence reports an estimated gas-side Weber number of
53.3333 for that scaled proxy case.

## 4. Solver/Model Choice And Limitations

The implementation used OpenFOAM v2406 `interFoam` as a CPU/MPI VOF route with
`alpha.water` as the liquid volume fraction field. This is a practical local
engineering route for geometry, interface, and topology diagnostics, but the
final evidence does not support DNS/LES-quality atomization, production CFD,
experimental agreement, or a statistically stationary atomized spray claim.

## 5. Nozzle, Domain, And Mesh Progression

The work progressed from rectangular-slot smoke cases into longer domains,
nozzle-coupled variants, higher forcing, and topology-audited surface
postprocessing. The final hp20/U12 diagnostic case used 661,248 hexahedral cells
with 16 x 12 slot resolution and reached 0.012 s physical time. Those choices
made the case large enough to show stronger connected KH-like deformation, but
not large or resolved enough to claim physical spray breakup.

## 6. CPU/MPI Execution And Runtime Evidence

The project treated OpenFOAM as CPU/MPI. Raw time directories, logs, processor
directories, VTK/VTP surfaces, reconstructed meshes, frames, and videos are kept
outside Git under `stack-validation`. The repository stores templates, scripts,
compact CSV/JSON summaries, and documentation only. That boundary keeps the
source package reviewable while preserving reproducibility paths to the heavier
local evidence.

## 7. Topology, Volume Contour, And Fidelity Methods

The evidence path did not rely on visual resemblance. It used:

- `alpha.water=0.5` VTP surface extraction from the hp20/U12 case.
- Shared-vertex connected-component topology over 25 extracted frames.
- Surface dimensionality and raw-surface quality audits.
- Five-frame reconstruction fidelity checks after corrected coordinate-frame,
  nearest-distance, strict-area, profile, and temporal-error logic.
- Diagnostic volume/surface reconstruction routes treated only as review aids.

The topology audit found 25 analyzed frames, a maximum component count of 26,
and a largest-component minimum fraction of 0.9791207244404824. It did not find
persistent detached `alpha.water=0.5` breakup components.

## 8. Checking the analysis

The [tests](../../tests/) cover coordinate frames, nearest distances, area
and temporal consistency. For example, measuring a rendered mesh against
a raw surface requires both to use the same axes. The [five-frame comparison](openfoam_kh_proxy_volume_reconstruction_pilot.md)
describes how the analysis corrected this mismatch.

## 9. Connected waviness in the hp20/U12 case

The hp20/U12 case produced stronger connected waviness than earlier local
1-atm-equivalent OpenFOAM VOF cases. The waviness was KH-like in appearance.
The study did not isolate the Kelvin–Helmholtz mechanism from the imposed
random inlet fluctuations. There was no unperturbed control run or analysis
of wavelength or growth rate.

The study did not resolve primary breakup, spray, droplets or ligaments.
It provides no evidence of validated atomization, production CFD or
experimental agreement.

## 10. Sources and limits

The [run assessment](../high_pressure_kh_probe_assessment.md) records outlet
interaction by 6 ms. Both secondary components above the [size criteria](../hp20_u12_surface_topology_method.md)
occur in the downstream boundary region, at 9 and 12 ms. No pair of consecutive
saved frames contains such a component.

- [Run summary](../../results/high_pressure_kh_probe_summary.json)
- [Topology time series](../../results/hp20_u12_alpha_surface_topology_timeseries.csv)
- [Final surface quality](../../results/openfoam_hp20_u12_raw_surface_quality.json)
- [Surface dimensions](../../results/openfoam_hp20_u12_surface_dimension_audit.json)
- [Reproduction instructions](../../README.md#reproduction)
