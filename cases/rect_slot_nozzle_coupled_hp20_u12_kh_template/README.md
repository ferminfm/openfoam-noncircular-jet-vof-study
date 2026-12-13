# High-Density Nozzle-Coupled KH Probe Template

This OpenFOAM `interFoam` case is a scaled high-density ambient gas proxy based
on the prior nozzle-coupled KH template.

Key changes from `rect_slot_nozzle_coupled_kh_probe_template`:

- same blockMesh topology and 16 x 12 slot resolution;
- liquid/nozzle inlet mean velocity increased from `U=8 m/s` to `U=12 m/s`;
- gas density increased from `rho=1 kg/m^3` to `rho=20 kg/m^3`;
- gas kinematic viscosity reduced to `nu=7.4e-07 m^2/s` so dynamic viscosity
  stays approximately `1.48e-5 Pa s`;
- downstream outlet and side patches remain open pressure/velocity boundaries,
  not forced high-velocity outlets;
- default `endTime=0.002 s` is for the required stability smoke.

This is not a 1-atm physical water-air validation case, not DNS/LES, not
production CFD, and not resolved atomization. It is a bounded VOF morphology
probe to test whether higher gas-side forcing produces stronger alpha.water
surface deformation.
