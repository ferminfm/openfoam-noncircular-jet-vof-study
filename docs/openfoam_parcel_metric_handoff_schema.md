# OpenFOAM Parcel Metric Handoff Schema

Date: 2026-06-18 local workstation time.

## Purpose

This schema defines how a future OpenFOAM Lagrangian spray or VOF-to-Lagrangian
case can hand parcel-cloud geometry metrics to reduced-model reduced models and
to exploratory Ideal Momentum Jet Explorer overlays.

It is a post-primary parcel-cloud proxy schema. It does not imply resolved
primary atomization, validation, DNS/LES-quality breakup, production CFD, or
experimental agreement.

## Source Metadata

Every metrics file should carry explicit metadata:

| Field | Required value or meaning |
| --- | --- |
| `source_type` | `openfoam_lagrangian_spray_proxy` |
| `source_type_label` | OpenFOAM Lagrangian parcel-cloud spray proxy |
| `physical_validation` | `false` unless a separate validation protocol exists |
| `primary_atomization_resolved` | `false` for `sprayFoam` and `vofToLagrangian` proxy cases |
| `injection_assumption` | Text description of how parcels were generated or injected |
| `solver` | `sprayFoam`, `DPMFoam`, or other confirmed solver |
| `upstream_source` | `vofToLagrangian`, tutorial injector, rectangular-slot VOF extraction, etc. |
| `cloud_name` | Example: `sprayCloud` or `eulerianParticleCloud` |
| `coordinate_convention` | Axial coordinate and transverse axes |
| `stationarity_window_id` | Optional; only if a time window has been justified |
| `caveat` | Plain-language limitation string |

The tutorial smoke used `y` as the apparent streamwise coordinate. Future
rectangular-slot jet cases in this repo should use `z` as the axial coordinate
to stay consistent with the VOF slice metrics.

## Per-Slice Metric Columns

Recommended CSV columns:

| Column | Meaning |
| --- | --- |
| `source_case` | Case or run identifier |
| `time` | OpenFOAM time |
| `source_type` | `openfoam_lagrangian_spray_proxy` |
| `physical_validation` | `false` unless explicitly validated |
| `primary_atomization_resolved` | `false` for this branch |
| `axial_coordinate` | `z` for rectangular-slot cases |
| `axial_min`, `axial_max`, `axial_center` | Slice bounds and center |
| `parcel_count` | Number of parcels in slice |
| `mass_per_slice` | Sum of parcel mass if available |
| `volume_per_slice` | Sum of parcel liquid volume if derivable |
| `number_weight` | Sum of `nParticle` or equivalent if available |
| `D10` | Arithmetic mean diameter |
| `D32` | Sauter mean diameter, `sum(d^3) / sum(d^2)` when unweighted |
| `Dmax` | Maximum parcel diameter in slice |
| `centroid_x`, `centroid_y`, `centroid_z` | Weighted or unweighted centroid |
| `spread_x`, `spread_y` | Transverse standard deviations or RMS spread |
| `major_extent`, `minor_extent` | Principal transverse extents |
| `aspect_ratio` | `major_extent / minor_extent` when well-conditioned |
| `orientation` | Principal-axis orientation in transverse plane |
| `velocity_mean_x`, `velocity_mean_y`, `velocity_mean_z` | Mean parcel velocity |
| `velocity_std_x`, `velocity_std_y`, `velocity_std_z` | Velocity spread |
| `speed_mean`, `speed_std` | Speed statistics |
| `penetration_length` | Maximum active axial coordinate, usually per time |
| `quality_flags` | Semicolon-separated flags |

## Weighting Rules

Use this priority for mass and volume weighting:

1. If parcel mass is written directly, use that mass.
2. If `mass0`, `nParticle`, and `d` are available, document the exact
   interpretation before combining them.
3. If only `d` and density are available, use a geometric proxy:
   `volume = pi/6 * d^3`, `mass = rho * volume`.
4. If no reliable mass proxy exists, report number-weighted metrics and flag
   the row with `number_weighted_only`.

For diameter moments, preserve whether the result is number-weighted,
mass-weighted, or derived from parcel representative diameters. Do not compare
SMD values across cases unless the weighting convention matches.

## Quality Flags

Suggested flags:

- `tutorial_coordinate_sample`
- `not_rect_slot`
- `not_validation`
- `number_weighted_only`
- `mass_proxy`
- `binary_cloud_not_parsed`
- `low_parcel_count`
- `near_inlet`
- `near_outlet`
- `stationarity_not_established`
- `post_primary_proxy_only`

## Smoke Evidence

The local `vofToLagrangian` smoke produced a compact sample file:

```text
results/openfoam_parcel_metric_schema_sample.csv
```

That sample is intentionally labeled as a tutorial coordinate sample, not a
rectangular-slot result. It demonstrates the metric shape and parsing route,
not a final spray prediction.

## Handoff Decision

The parcel schema is useful for a later rectangular-slot post-primary spray
proxy. It should be kept separate from the alpha.water VOF area/centroid/aspect
metrics because parcel statistics represent an injected or extracted cloud, not
a resolved liquid-gas interface.
