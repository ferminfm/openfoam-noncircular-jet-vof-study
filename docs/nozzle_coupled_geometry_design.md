# Nozzle-Coupled Geometry Design

Date: 2026-06-17 local workstation time.

## Selected Topology

The first nozzle-coupled case uses a blockMesh-only topology:

```text
z = -0.015 m                         z = 0                         z = 0.060 m
[ internal duct, 2 mm x 1 mm ] ---> [ external domain, 12 mm x 8 mm ]
                                    aperture feeds central external block
```

The internal duct exists only over the rectangular slot footprint:

```text
x = -0.001 ... 0.001 m
y = -0.0005 ... 0.0005 m
z = -0.015 ... 0 m
```

The external domain starts at the exit plane and uses the same 3 x 3 transverse
block layout as previous rectangular-slot cases:

```text
x = -0.006 ... 0.006 m
y = -0.004 ... 0.004 m
z = 0 ... 0.060 m
```

The internal duct outlet face shares the central external block face at `z=0`,
so it is an internal mesh connection. The remaining eight `z=0` faces around
the aperture are a wall face plate.

## Patch List

```text
inletNozzle       upstream duct inlet at z=-0.015 m
nozzleWalls       four side walls of the internal rectangular duct
nozzleFacePlate   wall plate at z=0 outside the slot aperture
outlet            downstream external boundary at z=0.060 m
sides             lateral external boundaries
```

Boundary-condition intent:

```text
inletNozzle:       U fixedValue (0 0 8), alpha.water fixedValue 1
nozzleWalls:       noSlip U, zeroGradient alpha.water, fixedFluxPressure p_rgh
nozzleFacePlate:   noSlip U, zeroGradient alpha.water, fixedFluxPressure p_rgh
outlet/sides:      open pressure/velocity/alpha conditions
```

## Mesh Estimate

Cell layout:

```text
internal duct: 16 x 12 x 24 cells = 4,608 cells
external:      3 x 3 block layout, 90 axial cells = 656,640 cells
total:         661,248 cells expected
slot cells:    16 x 12
```

The selected mesh is below the 1.5M-cell stop threshold. It is also smaller
than the prior 1,094,400-cell high-resolution exit-boundary case, which makes a
bounded smoke feasible on the laptop.

## Mesh Check Result

The first mesh-check run succeeded under:

```text
stack-validation/20260617-openfoam-nozzle-coupled-vof-probe/nozzle_mesh_check_20260617-222734
```

The solver-run copy reproduced the same mesh statistics:

```text
points:                684,983
faces:                 2,007,192
cells:                 661,248 hexahedra
boundary patches:      5
max aspect ratio:      8
max non-orthogonality: 0
max skewness:          8.32667e-14
regions:               1
checkMesh:             Mesh OK
```

## Initialization

The template uses `setFields`:

```text
default alpha.water = 0
default U = (0 0 0)
internal duct alpha.water = 1
internal duct U = (0 0 8)
```

This initializes a water-rich duct and still-air external domain. It is a
startup proxy, not an internal-nozzle validation.

The first `setFields` check selected 4,608 internal duct cells, matching the
16 x 12 x 24 duct block.

## Why This Is Closer To Nozzle-Exit Physics

The imposed liquid feed is now upstream of the visible exit. The liquid must
travel through a short no-slip duct and then pass through an aperture into an
air domain. That gives the model a wall-defined exit plane and a face plate,
which the prior exit-boundary case did not have.

The setup still does not resolve a pressure atomizer, turbulence development,
needle/sac geometry, cavitation, or experimental injection hardware. It is a
bounded VOF morphology probe.
