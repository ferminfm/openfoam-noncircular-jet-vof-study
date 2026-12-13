# Rectangular-Slot Domain Sequence Design

## Purpose

The rectangular-slot VOF sequence increases only the downstream axial domain
while preserving the inlet, transverse mesh, approximate axial spacing, phase
properties, surface tension, boundary condition types, and conservative
numerical settings. The goal is to separate startup/front propagation from
outlet contamination before any geometry-window averaging is attempted.

This remains a coarse OpenFOAM VOF geometry proxy. It is not validated
atomization, production CFD, DNS/LES-quality breakup, or experimental
agreement.

## Sequence

```text
0.04 m: 60 axial cells, 27,360 total cells
0.10 m: 150 axial cells, 68,400 total cells
0.15 m: 225 axial cells, 102,600 total cells
0.20 m: 300 axial cells, 136,800 total cells
```

The axial spacing stays near `6.67e-4 m`.

## Why 0.20 m

The 0.15 m run found only local quasi-steadiness. Its candidate window was
`t≈0.056-0.074 s` and `z≈0.0057-0.0257 m`, while total area and front extent
continued to change strongly. At the latest written frame, the alpha-positive
front had reached `z≈0.133 m` in a `0.15 m` domain.

The 0.20 m case tests whether additional outlet clearance lets the local window
grow or whether the same inlet-region window remains the only stable geometry
region.

## Current Outcome

The 0.20 m run delayed outlet activation through `t≈0.09 s`, but the objective
detector still classified it as `NOT_READY_TRANSIENT_ONLY`. The best late
window had 30 stable slices over `z≈0.0057-0.0250 m`, spanning
`0.01933 m`, which is just below the configured `0.020 m` threshold. Total
area and front extent also remained strongly transient.

The 12-rank timing duplicate was only modestly faster than 4 ranks:

```text
4 ranks: 663.63 s wall
12 ranks: 555.69 s wall
```

Compact comparison table:

```text
results/domain_sequence_comparison.csv
```

## Next Design Choice

The next work should not simply make the domain longer. The 0.20 m run shows
the limiting issue is not immediate outlet activation; it is that only a short
near-inlet/mid-inlet region satisfies the current local stability tests while
global filling continues.

Recommended next step: improve the local-window analysis and sampling policy
before another heavy run. A later 0.20 m rerun with a longer horizon may be
reasonable only if the accepted output is explicitly local geometry proxy
statistics rather than a global stationarity claim.
