# Rectangular-Slot Nondimensional Regime Audit

Audit date: 2026-06-17 local workstation time.

## Source Case

Current template:

```text
cases/rect_slot_jet_vof_x020_template
```

Best existing data source:

```text
stack-validation/20260612-openfoam-noncircular-jet-vof/rect_slot_x020_t012_20260617-031036_r12
```

This audit is for a coarse CPU/MPI OpenFOAM `interFoam` rectangular-slot
liquid-air VOF geometry proxy. It is not validated atomization, production CFD,
DNS/LES-quality breakup, experimental agreement, or global statistical
stationarity.

## Geometry And Fluid Properties

The axial coordinate is `z`. The slot is centered at `z=0`.

```text
slot width, w:             0.002 m
slot height, h:            0.001 m
slot area, A:              2.0e-6 m^2
wetted perimeter, P:       0.006 m
hydraulic diameter, D_h:   0.001333333333 m
domain length, L:          0.20 m
L / D_h:                   150
```

Water and air properties from `constant/transportProperties`:

```text
rho_l:       1000 kg/m^3
nu_l:        1.0e-6 m^2/s
mu_l:        rho_l * nu_l = 0.001 Pa s
sigma:       0.072 N/m
```

Current inlet velocity from `0/U`:

```text
U: 2 m/s
```

## Nondimensional Numbers

Definitions:

```text
Re = rho_l U D_h / mu_l
We = rho_l U^2 D_h / sigma
Oh = mu_l / sqrt(rho_l sigma D_h)
```

Current values:

```text
Re = 2666.67
We = 74.07
Oh = 0.00322749
```

The current case is a mild geometry-proxy jet. It is useful for VOF field
handling, local-window metric extraction, and the reduced-geometry model fixture preparation, but
it is not an atomization-regime simulation.

## Mesh Relative To Slot Scale

The 0.20 m template uses 300 axial cells and 136,800 hexahedral cells. The
slot-region cell counts are:

```text
cells across slot width:   4
cells across slot height:  3
axial cells:               300
```

Cell sizes in the slot block:

```text
dx in slot width:          5.000e-4 m
dy in slot height:         3.333e-4 m
dz axial:                  6.667e-4 m
dx / D_h:                  0.375
dy / D_h:                  0.25
dz / D_h:                  0.5
```

This is adequate for a bounded VOF smoke and coarse slice metrics, but too
coarse for a defensible primary-breakup or atomization claim. The slot has only
`4 x 3` cells across the inlet, so interface curvature, liquid-sheet edges, and
ligament/droplet scales are unresolved.

## Courant Planning

The template uses:

```text
adjustTimeStep yes
maxCo          0.3
maxAlphaCo     0.3
maxDeltaT      2.5e-05 s
```

Approximate maximum time-step estimates using `maxCo=0.3`:

```text
U (m/s)   Re        We        dt_z limit       dt_y limit
2         2666.67   74.07     1.00e-4 s       5.00e-5 s
4         5333.33   296.30    5.00e-5 s       2.50e-5 s
8         10666.7   1185.19   2.50e-5 s       1.25e-5 s
12        16000.0   2666.67   1.67e-5 s       8.33e-6 s
16        21333.3   4740.74   1.25e-5 s       6.25e-6 s
```

At `U=4 m/s`, the existing `maxDeltaT=2.5e-05 s` remains consistent with the
transverse Courant estimate. At `U=8 m/s` and above, the time step should be
expected to reduce below the current `maxDeltaT`, increasing runtime. Higher
velocity also shortens the outlet time-of-flight, so the current 0.20 m domain
becomes less useful for long histories unless the run is restricted to a local
near-field window or the axial length is increased.
