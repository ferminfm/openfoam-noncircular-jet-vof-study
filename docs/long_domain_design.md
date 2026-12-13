# Long-Domain Rectangular-Slot Design

## Purpose

The 100 mm extended-domain case delayed outlet contamination through `t=0.05 s`
but was still filling the domain: at the final frame, the alpha-positive front
reached about `z=0.0903 m`, with the outlet at `z=0.0997 m`. A longer domain is
needed before any longer-time geometry-history assessment can avoid immediate
outlet effects.

This remains a coarse OpenFOAM VOF geometry proxy, not validated atomization,
production CFD, DNS/LES-quality breakup, or experimental agreement.

## Template

```text
cases/rect_slot_jet_vof_long_template
```

The template is generated from the original rectangular-slot template with:

```bash
python3 scripts/make_rect_slot_domain_variant.py \
  --base-template cases/rect_slot_jet_vof_template \
  --output-template cases/rect_slot_jet_vof_long_template \
  --axial-length 0.15 \
  --axial-cells 225 \
  --label "long rectangular-slot" \
  --force
```

## Domain And Mesh Design

```text
short axial length: 0.04 m
extended axial length: 0.10 m
long axial length: 0.15 m
long/short length ratio: 3.75
long/extended length ratio: 1.5
short axial cells: 60
long axial cells: 225
expected long cell count: 102,600 hexahedra
```

The axial cell spacing remains approximately `6.67e-4 m`, matching the short
and 100 mm extended cases. The rectangular inlet, transverse mesh, boundary
condition types, phase properties, surface tension, and laminar model remain
unchanged.

## Time-Of-Flight Implication

The 100 mm case showed `z_max_alpha_positive ~ 0.0903 m` at `t=0.05 s`. A
simple extrapolation suggests that a 150 mm domain should leave outlet margin
for a bounded `t=0.075 s` development run. This is only a planning estimate;
the OpenFOAM metric output remains the evidence source.

## Risks

- The jet front may still reach the 150 mm outlet if the run is extended too
  far.
- Total alpha-integrated area can keep increasing while the domain fills, so a
  stable local geometry interval is not automatically a stationary global run.
- The interface is coarse and alpha-diffusive at this mesh resolution.
- The case remains laminar and proxy-scale; it is not an atomization-resolved
  DNS/LES case.
- Open side and outlet boundary behavior can still affect downstream geometry.

## First Run Outcome

The first bounded 4-rank long-domain run used:

```text
END_TIME=0.075
WRITE_INTERVAL=0.002
RANKS=4
```

It produced a 102,600-cell mesh, completed successfully, and wrote 8,550 metric
rows from 38 frames. The outlet was not active by the final written frame, but
the alpha-positive front reached `z≈0.133 m`, leaving only about 17 mm to the
outlet. The case is useful for local quasi-steady geometry-window detection,
but still not for a global stationarity claim.

## 0.20 m Follow-Up

The 0.20 m variant extends the same sequence to:

```text
template: cases/rect_slot_jet_vof_x020_template
axial length: 0.20 m
axial cells: 300
cell count: 136,800 hexahedra
```

It completed a bounded `0.09 s` development run without outlet activation, but
the objective detector classified it as `NOT_READY_TRANSIENT_ONLY`. The best
late window was still short and near the inlet region, with 30 stable slices
over `z≈0.0057-0.0250 m`. The current evidence suggests that simply extending
the domain again is not the immediate priority; the next step should refine the
local proxy-window policy and only then decide whether a longer 0.20 m sampling
run is useful.
