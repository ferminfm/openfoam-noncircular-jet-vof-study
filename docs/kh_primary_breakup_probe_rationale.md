# KH / Primary-Breakup Probe Rationale

Date: 2026-06-17 local workstation time.

## Why Prior Probes Stayed Smooth

The previous OpenFOAM VOF sequence established a stable rectangular-slot
liquid-air proxy, but it did not produce credible primary-breakup morphology.

The refined U=8 smoke raised the Weber number to about 1185 on an 8 x 6 slot
mesh. It remained stable, but the slot resolution was still too coarse to
discuss breakup.

The later high-resolution U=8 case used 16 x 12 slot cells and a 2% built-in
`turbulentInlet` perturbation. It produced alpha.water surfaces and clean
diagnostics, but the front stayed smooth and connected:

```text
classification: HIGHRES_U8_PERTURBED_BUT_SMOOTH
cell count:     1,094,400
slot cells:     16 x 12
U:              8 m/s
```

The nozzle-coupled U=8 case moved the imposed feed upstream into a short duct
and added a wall-bounded aperture into an initially air-filled external domain.
That was a better physical setup than imposing the jet at the visible exit
plane, but it only produced mild connected spreading and a rounded front:

```text
classification: NOZZLE_U8_DEFORMED_BUT_NOT_BREAKUP
cell count:     661,248
slot cells:     16 x 12
U:              8 m/s
```

## Why Higher Velocity Alone Is Not Enough

For this laptop-scale structured OpenFOAM case, simply increasing U is not a
reliable path to primary breakup. Higher velocity increases Reynolds and Weber
numbers, but it also tightens the Courant-limited time step and can convert the
task into a numerical-stability test rather than a morphology test.

The previous runs suggest that the missing ingredient is not just inertia. The
interface needs a resolved instability trigger and enough downstream time for
that perturbation to grow. Without that, the VOF solution advects a connected
liquid plug/front even at high Weber number.

## What A KH-Like Probe Needs

A defensible KH-like morphology probe needs:

- resolved gas-liquid interface cells;
- shear or perturbation at the inlet or near the nozzle exit;
- enough simulated time for perturbations to convect and amplify;
- bounded Courant and alpha.water behavior;
- surface diagnostics that distinguish real interface deformation from
  projection artifacts.

The probe tests a single stronger perturbation using the geometry of the
previously run nozzle-coupled U=8 case. It is still not a pressure atomizer,
DNS, LES, or experimental validation.

## Improvement Criteria

Evidence that would count as improvement:

- interface corrugation at or downstream of the aperture;
- surface roll-up or asymmetric shear-layer deformation;
- ligament-like connected extensions;
- detached liquid volumes;
- rapid interface-area or interface-band growth that is not just front advance;
- projected connected-component changes confirmed by surface/contact-sheet
  inspection.

Evidence that would not count:

- a smooth rounded front;
- numerical noise or projection-bin aliasing;
- a single connected plug with mild widening;
- alpha overshoot/undershoot or Courant spikes that make morphology unreliable;
- any claim of validated atomization or resolved spray breakup.
