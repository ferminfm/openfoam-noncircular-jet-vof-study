# The reduced-geometry model And Ideal Explorer Handoff Contract

## Role Of This Repo

This repo owns the OpenFOAM source case templates, bounded run scripts, and
first-pass VOF source metrics. It should not duplicate the reduced-model
logic or the Ideal Momentum Jet Explorer's fitting surface.

## Source Metric Rows

The first OpenFOAM metric table should use explicit solver-proxy metadata:

```text
source_id
source_type=openfoam_vof
simulation_source=OpenFOAM
physical_validation=false
intended_use=geometry_extraction
time
z
post_transient
stationarity_window_id
area_proxy
centroid_x
centroid_y
equivalent_radius
major_extent
minor_extent
aspect_ratio
orientation
quality_flags
cell_count
sample_count
metadata
```

The template uses OpenFOAM `z` as the axial coordinate. `centroid_x` and
`centroid_y` are transverse coordinates.

## Evidence And Readiness

Initial and current development output should be labeled:

```text
source_type=openfoam_vof
source_type_label=OpenFOAM VOF coarse proxy
physical_validation=false
stationarity=not_yet_established
fit_readiness=blocked_pending_stationary_window
caveat=Not physical validation, not production CFD, not experimental agreement.
```

Smoke and 0.03 s development rows should not be marked `post_transient=true`.

## The reduced-geometry model Handoff

the reduced-geometry model should receive either:

1. raw source metric CSV rows from this repo, or
2. a compact time-averaged source metric CSV after the stationarity window is
   documented.

the reduced-geometry model remains responsible for downstream geometry aggregation conventions,
schema checks, uncertainty handling, and bridge exports.

First generated source metric fixture:

```text
stack-validation/20260612-openfoam-noncircular-jet-vof/rect_slot_geometry_data_20260614-045058_r4/metrics/rect_slot_slice_metrics.csv
```

This fixture contains transient startup rows only. Recommended metadata:

```text
source_type=openfoam_vof
source_type_label=OpenFOAM VOF coarse proxy
physical_validation=false
stationarity=not_yet_established
fit_readiness=blocked_pending_stationary_window
```

Current 0.03 s development fixture:

```text
stack-validation/20260612-openfoam-noncircular-jet-vof/rect_slot_geometry_data_20260614-050921_r4/metrics/rect_slot_slice_metrics.csv
```

Observed row schema:

```text
source_id,source_type,simulation_source,physical_validation,intended_use,
time,z,post_transient,stationarity_window_id,area_proxy,centroid_x,
centroid_y,equivalent_radius,major_extent,minor_extent,aspect_ratio,
orientation,quality_flags,cell_count,sample_count,metadata
```

The companion development summaries are:

```text
results/rect_slot_003_geometry_summary.csv
results/rect_slot_003_station_history.csv
results/rect_slot_003_summary.json
```

This run is classified `POSSIBLE_LATE_TRANSIENT_WINDOW`, not stationary. It is
useful as a reduced-geometry model source-metric fixture and schema test, but not as a
time-averaged reduced-model calibration input.

Current extended-domain 0.05 s development fixture:

```text
stack-validation/20260612-openfoam-noncircular-jet-vof/rect_slot_extended_smoke_20260616-233400_r4/metrics/rect_slot_slice_metrics.csv
```

Companion summaries:

```text
results/rect_slot_extended_005_geometry_summary.csv
results/rect_slot_extended_005_station_history.csv
results/rect_slot_extended_005_summary.json
```

This run is classified `NOT_READY_TRANSIENT_ONLY`. It delays outlet
contamination beyond `t=0.05`, but the jet is still filling the 100 mm domain
and the total area proxy is still increasing. It is useful as an extended
source-metric fixture and parser stress test, not as a fit-ready or
time-averaged reduced-model input.

Current long-domain 0.075 s development fixture:

```text
stack-validation/20260612-openfoam-noncircular-jet-vof/rect_slot_long_20260617-010444_r4/metrics/rect_slot_slice_metrics.csv
```

Stationarity detector summaries:

```text
results/rect_slot_long_stationarity_summary.csv
results/rect_slot_long_stationarity_summary.json
results/rect_slot_long_representative_histories.csv
```

Detector classification:

```text
POSSIBLE_LOCAL_QUASI_STEADY_WINDOW
```

Candidate metadata for future reduced-geometry model ingestion:

```text
post_transient=false
stationarity_window_id=rect_slot_long_local_qs_0p056_0p074
source_type=openfoam_vof
physical_validation=false
fit_readiness=blocked_pending_stationary_window
candidate_time_min=0.0560000017285
candidate_time_max=0.0740000009537
candidate_z_min=0.00566666666418
candidate_z_max=0.0256666671485
```

Keep `post_transient=false` for now because the detector found only a local
quasi-steady geometry window while total area and front extent continued to
change. Do not export a fit-ready Ideal Momentum Jet Explorer overlay from this
window without a follow-up run and explicit averaging protocol.

Current 0.20 m axial-domain development fixture:

```text
stack-validation/20260612-openfoam-noncircular-jet-vof/rect_slot_x020_20260617-020811_r4/metrics/rect_slot_slice_metrics.csv
```

Stationarity detector summaries:

```text
results/rect_slot_x020_stationarity_summary.csv
results/rect_slot_x020_stationarity_summary.json
results/rect_slot_x020_representative_histories.csv
```

Detector classification:

```text
NOT_READY_TRANSIENT_ONLY
```

Observed best local window fields:

```text
post_transient=false
stationarity_window_id=
source_type=openfoam_vof
physical_validation=false
fit_readiness=blocked_pending_stationary_window
candidate_time_min=0.0680000036955
candidate_time_max=0.0900000035763
candidate_z_min=0.00566666666418
candidate_z_max=0.0250000003725
usable_z_min=
usable_z_max=
```

The 0.20 m fixture is useful for the reduced-geometry model parser and source-metric tests, but
not as a time-averaged or fit-ready reduced-model input. The detector did not
recover a wider local stable region than the 150 mm case, and global area/front
diagnostics remain transient.

## Local Proxy Window Export

A refined local-window audit separates global domain filling from bounded
near-field geometry stability. It finds defensible local source-metric windows
in the 0.15 m and 0.20 m runs while keeping:

```text
global_stationarity=false
physical_validation=false
ideal_overlay_fit_ready=false
```

Local proxy export:

```text
results/openfoam_rect_slot_local_proxy_metrics.csv
results/openfoam_rect_slot_local_proxy_metadata.json
```

After the 0.20 m `t=0.12` strengthening run, the export contains:

```text
rect_slot_long_0075: t≈0.056-0.074 s, z≈0.0057-0.0257 m
rect_slot_x020_t012: t≈0.094-0.108 s, z≈0.0057-0.0257 m
```

The exported rows are labeled:

```text
post_transient=possible_local_window_only
fit_readiness=local_geometry_proxy_only
source_type=openfoam_vof
physical_validation=false
local_geometry_proxy_ready=true
source_metric_fixture_ready=true
ideal_overlay_fit_ready=false
caveat=not validated atomization and not globally stationary
```

Use this file as a reduced-geometry model parser/source-metric fixture and local geometry
proxy only. Do not treat it as global stationary statistics or calibration data.

## Ideal Momentum Jet Explorer Handoff

The Ideal Momentum Jet Explorer should receive only reduced overlays:

```text
zeta,Ahat,Ahat_error,z,area_mean,area_std,n_samples,source_label,notes
```

Recommended normalization:

```text
Ahat = A(z) / A0
zeta = (z - z0) / De
De = sqrt(4 A0 / pi)
```

The exporter in this repo writes this format for smoke testing the bridge, but
the companion metadata must keep the result blocked from physical fitting until
stationarity and validation status are clear.

Do not export an Ideal Momentum Jet Explorer overlay by default for transient
startup or 0.03 s development rows. The geometry-data runner requires
`EXPORT_IDEAL_OVERLAY=1` to write an overlay because `Ahat(zeta)` is not
fit-ready until a post-transient window is documented.
