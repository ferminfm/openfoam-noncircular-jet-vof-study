# Statistical Stationarity Plan

## Current Status

The rectangular-slot case now has serial smoke, 4-rank smoke, bounded
short-domain geometry-data runs through `t=0.03 s`, a 100 mm extended-domain
run through `t=0.05 s`, a 150 mm long-domain run through `t=0.075 s`, and a
200 mm axial-domain run through `t=0.09 s`. The latest 200 mm 4-rank run
produced 13,800 alpha-water slice metric rows from 46 written frames. It
delayed outlet activation through the final frame, but the detector still
classifies it as transient-only because the local stable span is slightly below
the configured threshold while total area and front extent keep changing.

## Required Future Data

For each candidate case, record:

- solver, OpenFOAM version, case hash or commit,
- mesh dimensions and cell count,
- inlet dimensions and velocity,
- phase properties and surface tension,
- sampling planes,
- time step and Courant limits,
- raw field output cadence,
- postprocessing script version,
- stationarity window rule.

## Slice Metrics

At fixed axial positions `z_i`, future postprocessing should compute per time:

```text
time,z,area_proxy,centroid_x,centroid_y,equivalent_radius,
major_extent,minor_extent,aspect_ratio,orientation,quality_flags,
cell_count,sample_count
```

For VOF data, the preferred first area proxy is an alpha-weighted cross-section
integral:

```text
A_proxy(z_i,t) = integral alpha.water(x,y,z_i,t) dA
```

If only point samples are available, the metric must be labeled as a sample-count
proxy until cell areas or contour reconstruction are documented.

## Local Versus Global Criteria

Global filling is not the only useful stationarity question. The current
rectangular-slot data must be classified along separate axes:

```text
global_stationarity
local_geometry_proxy_ready
source_metric_fixture_ready
ideal_overlay_fit_ready
```

The full domain is still globally transient when total alpha-area and front
position continue to grow. A bounded upstream window can still be useful as a
the reduced-geometry model source-metric fixture if local `A(z,t)`, centroid, aspect ratio,
orientation, and quality flags are stable over a documented time and z range.

Rows from such a window should use:

```text
post_transient=possible_local_window_only
global_stationarity=false
physical_validation=false
fit_readiness=local_geometry_proxy_only
```

## Transient Rejection

A future stationarity window should start only after:

- the liquid phase has reached the downstream sampling region;
- total liquid volume in the domain is not dominated by initial fill-up;
- area metrics at representative planes show no monotonic startup trend over
  the candidate window;
- the solver remains bounded without repeated time-step collapse.

The initial rule can be conservative:

```text
post_transient=false for all smoke rows
fit_readiness=blocked_pending_stationary_window
```

## Time Averaging

For a candidate post-transient window, aggregate by axial station:

```text
area_mean(z), area_std(z), n_samples(z)
centroid_mean(z), centroid_std(z)
aspect_ratio_mean(z), aspect_ratio_std(z)
orientation_mean_or_unwrapped_mean(z)
```

Report uncertainty/spread near the metric, not only in a separate appendix.

## Stop Rules Before Longer Runs

Do not start a medium run if:

- the root partition has less than 5 GB free;
- the smoke case has not completed `blockMesh` and a short solver advance;
- the case requires sudo, package installation, or system OpenFOAM patches;
- the projected time directories or VTK outputs would be written into Git;
- the expected cell count or write cadence is not bounded.

## Latest Bounded Development Finding

The short-domain `0.03 s` run is classified as:

```text
POSSIBLE_LATE_TRANSIENT_WINDOW
```

This does not mean stationary. It means the metric pipeline is now useful for
development decisions: upstream and midstream area/aspect histories flatten in
the last frames, while downstream stations remain mixed and likely
outlet-influenced.

The extended-domain `0.05 s` run is classified as:

```text
NOT_READY_TRANSIENT_ONLY
```

This means outlet contamination was successfully delayed, but not that a
stationary window exists. At `t=0.05`, the alpha-positive front reached only
about `z=0.0903 m` in a `0.10 m` domain, and only 125 of 150 axial slices were
`ok`.

The long-domain `0.075 s` run has an objective detector classification of:

```text
POSSIBLE_LOCAL_QUASI_STEADY_WINDOW
```

The candidate detector window is:

```text
time: 0.0560000017285 to 0.0740000009537 s
stable z: 0.00566666666418 to 0.0256666671485 m
stable slices: 31
outlet active: false
```

This remains local geometry evidence. The same window still has total
area-relative change about `0.321` and front-relative change about `0.214`, so
it is not classified `READY_FOR_LONGER_STATIONARITY_RUN`.

The 200 mm axial-domain `0.09 s` run has an objective detector classification
of:

```text
NOT_READY_TRANSIENT_ONLY
```

The best late detector window is:

```text
time: 0.0680000036955 to 0.0900000035763 s
stable z: 0.00566666666418 to 0.0250000003725 m
stable slices: 30
stable span: 0.01933333370832 m
outlet active: false
```

This delayed outlet interaction, but it did not expand the local stable
geometry interval relative to the 150 mm case. The observed stable span is just
below the configured `0.020 m` threshold, while total area-relative change is
about `0.323` and front-relative change is about `0.201`. Do not mark any rows
from this run as `post_transient=true`.

## Refined Local-Window Finding

The local-window audit in
`scripts/analyze_local_quasi_steady_windows.py` relaxes the handoff question
from global stationarity to local geometry-proxy fixture readiness. It finds:

```text
0.15 m: local_geometry_proxy_ready=true, z≈0.0057-0.0257 m, t≈0.056-0.074 s
0.20 m: local_geometry_proxy_ready=true, z≈0.0057-0.0250 m, t≈0.068-0.090 s
```

The 0.20 m case was previously rejected mostly because a `0.019333 m` stable
span missed the hard `0.020 m` threshold by one axial interval. Under a local
proxy fixture policy using a `0.015 m` minimum span, at least 20 stable slices,
all-OK quality flags, and bounded local area/aspect/centroid/orientation
changes, both 0.15 m and 0.20 m are acceptable for local reduced-geometry model source-metric
fixture use.

This does not change the global classification:

```text
global_stationarity=false
ideal_overlay_fit_ready=false
```

The 0.20 m `t=0.12` strengthening run found a later local proxy-ready window:

```text
time: 0.0939999967813 to 0.108000002801 s
z: 0.00566666666418 to 0.0256666671485 m
stable_span: 0.0200000004843 m
stable_slices: 31
classification=READY_FOR_LOCAL_GEOMETRY_PROXY_EXPORT
```

The same run reaches the outlet after the useful local window, with outlet
activation around `t=0.110 s`, so it strengthens local proxy readiness while
still blocking global stationarity.

## Next Bounded Development Run

Do not use the 40 mm short domain, 100 mm extended domain, or 150 mm domain for
a longer global stationarity run. The 200 mm run shows that immediate outlet
activation is no longer the first limiter; the limiting evidence is still local
metric stability and continuing global fill.

The next recommended development step is analysis-first:

- review local-window thresholds and representative-slice history choices;
- use the exported local proxy fixture for the reduced-geometry model parser/schema work;
- only then consider a longer or repeated `0.20 m` rerun for local-window
  repeatability.

Use 4 ranks as the conservative default for first-pass case changes. The 0.20 m
12-rank duplicate was only modestly faster in wall time than 4 ranks, so use 12
ranks only when wall time matters and the workstation is idle.
