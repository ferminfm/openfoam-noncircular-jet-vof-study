# Rectangular-Slot Lagrangian Source Selection

Date: 2026-06-18 local workstation time.

## Selected Source

Chosen VOF source:

```text
stack-validation/20260617-openfoam-kh-primary-breakup-probe/kh_nozzle_u8_perturbed_20260617-232728_r4/case
```

Source classification:

```text
KH_PROBE_DEFORMED_BUT_NOT_BREAKUP
```

See the [U8 assessment](kh_primary_breakup_probe_assessment.md).

## Why This Source

This source was selected over the earlier nozzle-coupled, high-resolution, and
refined U=8 sources because it is the strongest available local VOF morphology
case:

- nozzle-coupled rectangular-slot geometry;
- U=8 m/s;
- controlled inlet perturbation;
- 16 x 12 slot cells;
- 661,248 hexahedral cells;
- reconstructed time directories are present;
- `alpha.water`, `U`, and `phi` fields are present;
- prior diagnostics showed connected deformation and waviness.

It is still not primary atomization. The prior classification explicitly states
deformation but no ligaments, detached volumes, droplets, or credible breakup.

## Available Times And Fields

Available reconstructed times used for the extraction attempt:

```text
0
0.0005
0.001
0.0015
0.002
0.0025
0.003
0.0035
0.004
```

Fields present in written time directories:

```text
alpha.water
U
phi
```

The original run reached `t=0.004 s`. The prior morphology report gave the
final active z range as approximately `-0.0146875` to `0.03433 m` and the final
liquid-rich z range as approximately `-0.0146875` to `0.03100 m`.

## Extraction Time And Collector Choice

The first collector was placed at:

```text
z = 0.020 m
```

Reason:

- it is downstream of the nozzle exit;
- it lies inside the final active/liquid-rich range;
- it avoids the final front and outlet;
- it is far enough downstream to test whether any VOF structure has become a
  collectible post-primary proxy.

The collector was created only in a copied workspace under the task output
root. The original source output was not modified.

## Source Decision

This was the right source for an honest extraction attempt. If this source does
not produce collected particles, weaker/smoother VOF sources are unlikely to
produce a more defensible rectangular-slot extracted parcel cloud without either
rerunning the solver with the extraction function active or changing the physics
setup.
