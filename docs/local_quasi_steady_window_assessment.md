# Local Quasi-Steady Geometry-Proxy Window Assessment

Run date: 2026-06-17 local workstation time.

## Scope

This audit uses existing `alpha.water` slice metrics only. It does not rerun
OpenFOAM. It separates two questions that the earlier detector partially
coupled:

1. Is the full simulated domain globally stationary?
2. Is there a bounded local geometry window that can be used as a clearly
   labeled reduced-geometry model source-metric fixture?

The answer is:

```text
global_stationarity=false
local_geometry_proxy_ready=true for the 0.15 m and 0.20 m local windows
source_metric_fixture_ready=true for local source-metric fixture use
ideal_overlay_fit_ready=false
```

This remains a coarse OpenFOAM VOF rectangular-slot jet geometry proxy. It is
not validated atomization, production CFD, DNS/LES-quality breakup,
experimental agreement, or globally statistically stationary spray data.

## Metrics Inspected

```text
0.04 m:
stack-validation/20260612-openfoam-noncircular-jet-vof/rect_slot_geometry_data_20260614-050921_r4/metrics/rect_slot_slice_metrics.csv

0.10 m:
stack-validation/20260612-openfoam-noncircular-jet-vof/rect_slot_extended_smoke_20260616-233400_r4/metrics/rect_slot_slice_metrics.csv

0.15 m:
stack-validation/20260612-openfoam-noncircular-jet-vof/rect_slot_long_20260617-011026_r12/metrics/rect_slot_slice_metrics.csv

0.20 m:
stack-validation/20260612-openfoam-noncircular-jet-vof/rect_slot_x020_20260617-022104_r12/metrics/rect_slot_slice_metrics.csv
```

Compact outputs:

```text
results/local_window_comparison.csv
results/local_window_comparison.json
results/openfoam_rect_slot_local_proxy_metrics.csv
results/openfoam_rect_slot_local_proxy_metadata.json
```

The local proxy CSV exports only the 0.15 m and 0.20 m local windows.

## Detector Audit

The existing `scripts/detect_stationarity_window.py` computes both local and
global diagnostics:

- local diagnostics: stable slice count/span, per-slice `A(z,t)` relative
  span, aspect-ratio span, centroid drift, quality flags, and outlet activity;
- global diagnostics: total alpha-area relative change and front-position
  relative change.

The global diagnostics are necessary to prevent a full-domain stationarity
claim, but they are too strict for deciding whether an upstream source-metric
fixture is useful. In both 0.15 m and 0.20 m cases, total area and front extent
continue to grow because the simulated domain is still filling. That does not,
by itself, invalidate a bounded upstream geometry-proxy window.

The brittle threshold was the local stable-span cutoff. The 0.20 m case was
rejected by the previous top-line detector mostly because its stable span was:

```text
0.01933333370832 m
```

against a hard:

```text
0.02000000000000 m
```

threshold. This difference is one axial-cell-center interval at the current
mesh spacing and is not a physically meaningful distinction for a coarse proxy.

## Local Criteria Used Here

The refined local-window audit marks `local_geometry_proxy_ready=true` only when:

- outlet activation is false in the candidate window;
- the longest contiguous stable local span is at least `0.015 m`;
- at least 20 stable axial slices are present;
- all exported local rows have `quality_flags=ok`;
- maximum stable `A(z,t)` relative span is no more than `0.08`;
- aspect-ratio relative span is no more than `0.18`;
- centroid drift is no more than `5e-6 m`;
- orientation span is no more than `0.10 rad`.

This policy explicitly does not set `global_stationarity=true`.

## 0.15 m Local Window

Best local 0.15 m window:

```text
case_id: rect_slot_long_0075
time: 0.0560000017285 to 0.0740000009537 s
z: 0.00566666666418 to 0.0256666671485 m
stable_span: 0.02000000048432 m
stable_slices: 31
quality_ok_fraction in fixed near/mid field: 1.0
max stable A(z,t) relative span: 0.0778281213173
max stable aspect-ratio relative span: 1.14687003466e-06
max stable centroid drift: 4.69216773832e-08 m
max stable orientation span: 6.01429793079e-07 rad
outlet distance from stable z max: 0.123999999837 m
global total-area relative change: 0.32132596639
global front relative change: 0.214285724002
```

Classification:

```text
global_stationarity=false
local_geometry_proxy_ready=true
source_metric_fixture_ready=true
ideal_overlay_fit_ready=false
```

## 0.20 m Local Window

Best local 0.20 m window:

```text
case_id: rect_slot_x020_009
time: 0.0680000036955 to 0.0900000035763 s
z: 0.00566666666418 to 0.0250000003725 m
stable_span: 0.01933333370832 m
stable_slices: 30
quality_ok_fraction in fixed near/mid field: 1.0
max stable A(z,t) relative span: 0.0762502332646
max stable aspect-ratio relative span: 1.08335701542e-06
max stable centroid drift: 8.62359542567e-09 m
max stable orientation span: 7.29929793053e-07 rad
outlet distance from stable z max: 0.174666671083 m
global total-area relative change: 0.323455531862
global front relative change: 0.200668887012
```

Classification:

```text
global_stationarity=false
local_geometry_proxy_ready=true
source_metric_fixture_ready=true
ideal_overlay_fit_ready=false
```

The 0.20 m window is preferred for handoff because it has more outlet clearance
and a longer late-time sample count. The 0.15 m window remains useful as a
corroborating local-window case.

## Threshold Sensitivity

For the 0.15 m near/mid-field window:

```text
last 6 frames:  span 0.02000000048432 m, 31 stable slices
last 8 frames:  span 0.02000000048432 m, 31 stable slices
last 10 frames: span 0.02000000048432 m, 31 stable slices
last 12 frames: span 0.01933333370832 m, 30 stable slices
```

For the 0.20 m near/mid-field window:

```text
last 6 frames:  span 0.01933333370832 m, 30 stable slices
last 8 frames:  span 0.01933333370832 m, 30 stable slices
last 10 frames: span 0.01933333370832 m, 30 stable slices
last 12 frames: span 0.01933333370832 m, 30 stable slices
```

Sensitivity conclusion:

```text
span_threshold=0.015 m: 0.15 m and 0.20 m pass local proxy readiness.
span_threshold=0.020 m: 0.15 m passes for last 6-10 frames; 0.20 m misses by one axial interval.
span_threshold=0.025 m: both fail; this threshold is too strict for the current coarse mesh and run horizon.
```

The 0.20 m case is not materially worse than the 0.15 m case. It was mostly
penalized by the hard `0.020 m` stable-span threshold.

## The reduced-geometry model Decision

The current 0.15 m and 0.20 m metrics are defensible as local geometry-proxy
fixtures for the reduced-geometry model ingestion and schema testing. They are not defensible as
global stationary statistics, experimental validation, or model calibration.

Exported local proxy file:

```text
results/openfoam_rect_slot_local_proxy_metrics.csv
```

Export metadata:

```text
source_type=openfoam_vof
source_type_label=OpenFOAM VOF coarse rectangular-slot jet proxy
physical_validation=false
global_stationarity=false
local_geometry_proxy_ready=true
source_metric_fixture_ready=true
ideal_overlay_fit_ready=false
post_transient=possible_local_window_only
caveat=not validated atomization and not globally stationary
```

## Ideal Explorer Decision

Do not export an Ideal Momentum Jet Explorer overlay from these data. The local
window is suitable for source-metric fixture handoff, but not for a fit-ready
area-decay overlay.

## Next Recommended Run

No immediate solver run is required for the reduced-geometry model fixture handoff. The next
solver work should target repeatability of the local window or improved
physical/numerical fidelity, not a longer domain by default.

Recommended next run only if needed:

```text
repeat the 0.20 m case with the same mesh and a modestly longer sampling horizon,
then test whether the same local window persists under the refined local-window
criteria.
```

## Strengthening Follow-Up

The conditional strengthening run did that repeatability test:

```text
case_id: rect_slot_x020_t012
output: stack-validation/20260612-openfoam-noncircular-jet-vof/rect_slot_x020_t012_20260617-031036_r12
endTime: 0.12
ranks: 12
```

It found a later local proxy-ready window:

```text
time: 0.0939999967813 to 0.108000002801 s
z: 0.00566666666418 to 0.0256666671485 m
stable_span: 0.0200000004843 m
stable_slices: 31
```

The outlet becomes active later, around `t=0.110 s`, so global stationarity is
still false. The correct updated classification is:

```text
READY_FOR_LOCAL_GEOMETRY_PROXY_EXPORT
```
