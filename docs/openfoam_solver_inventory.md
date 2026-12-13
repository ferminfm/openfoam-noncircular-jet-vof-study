# Local OpenFOAM Solver Inventory

Inventory date: 2026-06-13

Process-local source:

```bash
source /usr/lib/openfoam/openfoam2406/etc/bashrc
```

## Environment

Observed after sourcing:

```text
WM_PROJECT_VERSION=v2406
WM_PROJECT_DIR=/usr/lib/openfoam/openfoam2406
FOAM_APPBIN=/usr/lib/openfoam/openfoam2406/platforms/linux64GccDPInt32Opt/bin
FOAM_TUTORIALS=/usr/lib/openfoam/openfoam2406/tutorials
```

`foamVersion` was not available as a command in this installation, so
`WM_PROJECT_VERSION` is the recorded version source.

Root disk stop condition was not triggered during initialization:

```text
/ available: 13G
/home available: 250G
```

## Solver Executables Found

Relevant executable matches under `$FOAM_APPBIN`:

```text
MPPICInterFoam
compressibleInterFoam
compressibleMultiphaseInterFoam
icoReactingMultiphaseInterFoam
icoUncoupledKinematicParcelDyMFoam
icoUncoupledKinematicParcelFoam
interFoam
kinematicParcelFoam
multiphaseEulerFoam
multiphaseInterFoam
reactingHeterogenousParcelFoam
reactingMultiphaseEulerFoam
reactingParcelFoam
simpleCoalParcelFoam
simpleReactingParcelFoam
simpleSprayFoam
sprayDyMFoam
sprayFoam
uncoupledKinematicParcelDyMFoam
uncoupledKinematicParcelFoam
```

Explicit availability checks:

```text
interFoam: yes
multiphaseInterFoam: yes
compressibleInterFoam: yes
sprayFoam: yes
reactingParcelFoam: yes
reactingFoam: yes
interIsoFoam: yes
twoPhaseEulerFoam: yes
```

## Relevant Tutorial Families

VOF and multiphase tutorials found:

```text
/usr/lib/openfoam/openfoam2406/tutorials/multiphase/interFoam/LES/nozzleFlow2D
/usr/lib/openfoam/openfoam2406/tutorials/multiphase/interFoam/laminar/capillaryRise
/usr/lib/openfoam/openfoam2406/tutorials/multiphase/interFoam/laminar/damBreak/damBreak
/usr/lib/openfoam/openfoam2406/tutorials/multiphase/interFoam/laminar/sloshingTank3D
/usr/lib/openfoam/openfoam2406/tutorials/multiphase/interFoam/laminar/vofToLagrangian/eulerianInjection
/usr/lib/openfoam/openfoam2406/tutorials/multiphase/interIsoFoam/damBreak
/usr/lib/openfoam/openfoam2406/tutorials/multiphase/interIsoFoam/sphereInReversedVortexFlow
/usr/lib/openfoam/openfoam2406/tutorials/multiphase/multiphaseInterFoam/laminar/damBreak4phase
```

Spray/parcel/Lagrangian tutorials found:

```text
/usr/lib/openfoam/openfoam2406/tutorials/lagrangian/sprayFoam/aachenBomb
/usr/lib/openfoam/openfoam2406/tutorials/lagrangian/reactingParcelFoam/movingInjectorBox
/usr/lib/openfoam/openfoam2406/tutorials/lagrangian/reactingParcelFoam/rectangularChannel
/usr/lib/openfoam/openfoam2406/tutorials/lagrangian/kinematicParcelFoam/pitzDailyWithSprinklers
/usr/lib/openfoam/openfoam2406/tutorials/lagrangian/MPPICFoam/injectionChannel
```

Other jet/nozzle-named tutorials found, but not directly selected:

```text
/usr/lib/openfoam/openfoam2406/tutorials/compressible/acousticFoam/obliqueAirJet
/usr/lib/openfoam/openfoam2406/tutorials/compressible/rhoCentralFoam/LadenburgJet60psi
/usr/lib/openfoam/openfoam2406/tutorials/combustion/reactingFoam/RAS/chokedNozzle
```

## Inventory Conclusion

`interFoam` is available and has local VOF tutorials using the expected
`alpha.<phase>`, `U`, `p_rgh`, and `constant/transportProperties` file layout.
That makes it the best first solver for a small non-circular liquid-air VOF
geometry proxy.

The spray/parcel solvers are available, but they are Lagrangian spray models
rather than a first source for VOF cross-section area metrics. They remain
future comparison or hybrid-workflow candidates, not the first case.
