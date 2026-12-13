# Nozzle-Coupled VOF Probe Rationale

Date: 2026-06-17 local workstation time.

## Why Exit-Boundary Injection Is Limited

The previous rectangular-slot cases imposed the liquid jet directly at the
visible exit plane. That is useful for testing VOF plumbing, surface extraction,
and slice-based geometry metrics, but it bypasses the nozzle-exit physics. The
velocity and phase fraction are prescribed exactly where the external jet
starts, so there is no internal duct, wall boundary layer, exit-wall interaction,
or aperture face plate to influence the initial free surface.

The high-resolution U=8 case showed this limitation clearly:

```text
slot cells:       16 x 12
U:                8 m/s
classification:   HIGHRES_U8_PERTURBED_BUT_SMOOTH
surface status:   alpha.water 0.05/0.5/0.95 extraction succeeded
```

The result was stable and well bounded, but the interface stayed a connected
smooth rectangular front.

## Why A Short Internal Duct Helps

The nozzle-coupled test adds a short internal rectangular duct upstream of the
exit:

```text
z = -L_nozzle ... 0      internal water-rich rectangular slot duct
z = 0                   aperture into the external air domain
z = 0 ... L_external    still-air external domain
```

This does not make the case a resolved pressure atomizer. It does, however,
move the imposed inlet upstream of the visible jet exit and adds:

- no-slip internal nozzle walls;
- a physical aperture plane at `z=0`;
- a wall face plate around the slot;
- an initially air-filled external domain;
- a finite water volume inside the duct initialized with `setFields`.

This is a better morphology probe than applying the jet boundary condition
directly at the free-jet exit.

## What Would Count As Improvement

Credible improvement would require visible or metric-supported behavior beyond
smooth advection:

- asymmetric spreading at or just downstream of the exit;
- shear-layer growth or interface corrugation;
- meaningful surface-area growth relative to a smooth plug;
- persistent interface deformation not explained by projection/binning;
- ligaments or detached volumes, if they appear without numerical pathologies.

Even then, the correct wording would be `breakup-proxy candidate`, not validated
atomization.

## What Is Still Insufficient

The following would not support a breakup claim:

- a smooth slug or plug-like jet;
- a connected rectangular front with mild VOF smearing;
- projection aliasing that looks fragmented only in 2D plots;
- alpha overshoots, Courant spikes, or mesh artifacts;
- any result without bounded numerical behavior and surface diagnostics.

This remains an OpenFOAM interFoam VOF morphology probe, not validated
atomization, not resolved spray breakup, not DNS/LES-quality physics, not
production CFD, and not experimental agreement.
