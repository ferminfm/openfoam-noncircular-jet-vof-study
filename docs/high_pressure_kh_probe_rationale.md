# High-Pressure KH Probe Rationale

Date: 2026-06-18 local workstation time.

## Why This Probe Exists

The prior nozzle-coupled KH probe reached stable connected deformation and
surface waviness, but not ligaments, detached liquid volumes, droplets, or a
credible primary-breakup proxy. The key parameter-design finding was that
`U=8 m/s` is high by liquid Weber number but weak by gas-side aerodynamic Weber
number.

Using the verified repository baseline,

```text
D_h = 1.333333e-3 m
rho_g = 1 kg/m^3
sigma = 0.072 N/m
```

the aerodynamic Weber number is approximately:

```text
We_g(U=8,  rho_g=1)  = 1.19
We_g(U=12, rho_g=1)  = 2.67
We_g(U=12, rho_g=20) = 53.33
```

The high-density case directly targets gas-side Kelvin-Helmholtz forcing
without requiring a very high one-atmosphere liquid velocity. It is therefore a
scaled high-density gas proxy, not a 1-atm physical water-air atomization case.

## Why Increase Gas Density

For wind-induced or KH-like breakup, the gas inertia enters through a gas-side
or aerodynamic Weber number,

```text
We_g = rho_g U_rel^2 D_h / sigma.
```

The previous U=8 and U=12 one-atmosphere cases can have large liquid Weber
numbers while still having weak gas-side forcing. Increasing gas density by a
factor of 20 moves `U=12 m/s` into the heuristic breakup-proxy candidate band
used by the parameter-design audit, while keeping the same mesh and similar
convective time-step scale.

## Why U=12 Instead Of Much Higher 1-atm Velocity

A physical one-atmosphere route would need much larger velocities, roughly
`U=40-60 m/s`, plus finer mesh to interpret primary-breakup morphology. The
parameter-design audit estimated that serious physical OpenFOAM VOF cases are
local-borderline to HPC-scale. The high-density probe tested how the interface
responded to stronger gas-side forcing within the available runtime.

## Why Units Alone Do Not Reduce Cost

Changing labels or units does not change the Courant constraint. The solver
cost remains controlled by mesh spacing, local velocity, capillary time scale,
write frequency, and stability limits. This probe keeps the prior mesh and uses
a lower velocity than the physical U=40/U=60 route, so the staged smoke and
continuation remain cost-controlled.

## Why The Outlet Is Not Velocity-Forced

The physics target is a liquid jet exiting a short internal duct into an ambient
high-density gas proxy. Imposing a high downstream outlet velocity would change
the problem into a forced coflow/outflow condition and could contaminate the
interpretation. The template keeps pressure/open outlet and side boundaries so
the liquid/nozzle inlet is the controlled velocity source.

## Caveat

This is an OpenFOAM `interFoam` VOF morphology probe. Even if the morphology
becomes ligament-like, the result is not validated atomization, not DNS/LES,
not production CFD, not experimental agreement, and not statistical stationarity.
