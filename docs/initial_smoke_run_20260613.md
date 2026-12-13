# Initial Rectangular-Slot Smoke Run - 2026-06-13

## Run Root

```text
stack-validation/20260612-openfoam-noncircular-jet-vof/rect_slot_smoke_20260613-174244_r1
```

Runner:

```bash
bash scripts/run_rect_slot_smoke.sh
```

Environment:

```text
OpenFOAM bashrc: /usr/lib/openfoam/openfoam2406/etc/bashrc
WM_PROJECT_VERSION=v2406
RANKS=1
TIMEOUT_SECONDS=180
```

## Mesh Result

`blockMesh` completed.

```text
boundingBox: (-0.006 -0.004 0) (0.006 0.004 0.04)
nCells: 27360
nFaces: 85116
nInternalFaces: 79044
patches: inletSlot, inletAmbient, outlet, sides
```

## Solver Result

`interFoam` completed the bounded smoke interval.

```text
endTime: 0.002
last logged Time: 0.002
last max Courant Number: 0.102639
last max alpha.water: 1
last min alpha.water: -2.00174e-10
final cumulative continuity error: 3.15165e-06
wall clock: about 5 s
```

Output footprint:

```text
13M
```

Generated time directories remained outside Git:

```text
case/0.001
case/0.002
```

## Interpretation

This confirms that the template is syntactically and operationally coherent for
a very short serial `interFoam` smoke run. It does not establish stationarity,
mesh convergence, atomization fidelity, turbulent breakup quality, or
experimental agreement.
