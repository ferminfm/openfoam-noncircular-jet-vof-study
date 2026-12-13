# KH / Primary-Breakup Case Decision

Date: 2026-06-17 local workstation time.

## Selected Candidate

```text
Candidate A - nozzle-coupled U=8 with stronger controlled perturbation
```

Template:

```text
cases/rect_slot_nozzle_coupled_kh_probe_template
```

## Candidate Comparison

Candidate A reuses the mesh from the previously run nozzle-coupled U=8 case.
It applies the built-in `turbulentInlet` boundary condition at the upstream
end of the internal duct.

```text
mean U:             8 m/s
fluctuationScale:   (0.08 0.08 0.08)
alpha:              0.1
endTime:            0.004 s
writeInterval:      0.0005 s
maxDeltaT:          3.125e-06 s
mesh cells:         661,248
```

This is the safest final OpenFOAM laptop test because it adds a stronger
instability trigger without changing the already checked blockMesh topology.

Candidate B, nozzle-coupled U=12, would test stronger inertia but would tighten
the time step to about 2.083e-6 s or smaller. Since U=8 already stayed smooth,
U=12 is a higher-risk stability probe rather than the clearest first test of
perturbation growth.

Candidate C, an explicit gas-shear or crossflow KH proxy, is physically
interesting but changes the problem definition from still-air rectangular-slot
injection to wind-induced breakup. It also needs more boundary-condition design
to avoid misrepresenting a pressure atomizer.

Candidate D, stopping OpenFOAM escalation, remains the recommended outcome if
Candidate A stays smooth or only mildly deformed.

## Why This Is Still A Proxy

The selected case is an OpenFOAM interFoam VOF morphology probe. It does not
model real injector internals, cavitation, turbulent nozzle development,
experimental pressure atomization, or DNS/LES-quality breakup. The perturbation
is a controlled numerical morphology trigger, not turbulence validation.

## Decision Rule

If this single bounded Candidate A run produces only a connected smooth or
mildly rounded front, the project should stop escalating laptop OpenFOAM
atomization cases and move primary-breakup development to Basilisk/liquid-gas
or HPC. The OpenFOAM branch can still remain valuable as geometry-proxy and VOF
workflow evidence.
