# OpenFOAM Showcase Visual Diagnosis

## What The Current Particle-Like View Represents

The current clean animation is not a reconstructed 3D water surface. It reads
existing `foamToVTK` `internal.vtu` files and extracts the exported
`alpha.water` field at OpenFOAM cell centers. The renderer then plots selected
cell centers as small marks when the local water phase fraction passes a
threshold.

This is why the view looks like particles or samples. The marks are diagnostic
samples from finite-volume cells, not Lagrangian parcels, droplets, molecules,
or a meshed iso-surface.

## What The Two Views Mean

The source case is 3D with domain bounds approximately:

```text
x: -0.006 to 0.006 m
y: -0.004 to 0.004 m
z:  0.000 to 0.200 m
```

OpenFOAM `z` is the axial coordinate. The renderer makes two 2D projections of
the same 3D cell-center data:

- `z-x` width projection: axial coordinate versus slot width;
- `z-y` height projection: axial coordinate versus slot height.

These are projections through the third coordinate, not physical centerline
cuts and not separate simulations.

## What Alpha Means

`interFoam` is a VOF solver. In this case the exported phase fraction is:

```text
alpha.water ~= 1   liquid-rich water cell
alpha.water ~= 0   gas-rich air cell
0 < alpha.water < 1 mixed/interface cell
```

The current and revised renderer use thresholded diagnostic categories:

```text
alpha.water <= 0.05       air/gas-dominated cells, not drawn as points
0.05 < alpha.water < 0.95 mixed/interface band
alpha.water >= 0.5        liquid-rich/core overlay
```

The `alpha.water >= 0.5` overlay is a practical liquid-rich diagnostic, not a
claim of resolved droplet surfaces or atomization quality.

## Is Gas Simulated But Hidden?

Yes. This is a water-air VOF case, and air is represented by the complementary
gas fraction, approximately:

```text
alpha.air = 1 - alpha.water
```

The VTU files used here export `alpha.water`, not a separate rendered gas
surface. The original clean animation only drew liquid-rich and mixed/interface
cell centers, so gas appeared as empty white background. The revised v2
language treats the pale domain background as gas-dominated space and states
that air/gas cells are simulated but not drawn as marks.

## Available Fields

The inspected VTU frames contain:

```text
cell arrays:  alpha.water
point arrays: alpha.water
field arrays: TimeValue
```

No velocity, pressure, gas iso-surface, or precomputed interface mesh is
included in the current showcase export. The available visualization routes
without rerunning OpenFOAM are therefore:

- thresholded/projection diagnostics from `alpha.water`;
- alpha-area and geometry metrics from slice CSV files;
- optional offline iso-contour/iso-surface extraction from existing
  `alpha.water` VTU if implemented with available VTK tooling.

## What Can Be Improved Without New Solver Runs

The current output can be made clearer by:

- labeling the views as projected `z-x` and `z-y` cell-center diagnostics;
- explaining that air/gas is simulated but not plotted as particles;
- stating the alpha thresholds in the legend and title cards;
- explaining the moving current-frame marker in the metrics panels;
- renaming metrics panels to describe what they show;
- replacing internal handoff language with public-facing method and relevance
  text.

These changes are implemented in the v2 explained renderer.

## What Requires More Work

A stronger public CFD visualization would need at least one of:

- a true iso-surface extraction of `alpha.water = 0.5` from the existing VTU
  frames;
- a 3D volume/surface renderer with lighting and camera motion;
- additional exported fields such as velocity and pressure;
- mesh and numerical refinement if the intent shifts toward fluid-physics
  evidence rather than showcase/proxy explanation;
- experimental comparison or validation data before making physical claims.

The current case should remain framed as a coarse VOF geometry proxy.
