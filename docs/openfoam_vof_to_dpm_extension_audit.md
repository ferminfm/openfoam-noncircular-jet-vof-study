# OpenFOAM VOF-To-DPM / Extension Audit

Date: 2026-06-18 local workstation time.

## Scope

This audit separates three different ideas:

1. local OpenFOAM v2406 capabilities confirmed on this machine;
2. public forum/literature hints that require later verification;
3. future routes that may need installation, source search, HPC, or a different
   solver family.

No new VOF, sprayFoam, DPMFoam, or reactingParcelFoam simulations were run.

## Confirmed Local Capability

The local OpenFOAM v2406 installation includes a tutorial family at:

```text
/usr/lib/openfoam/openfoam2406/tutorials/multiphase/interFoam/laminar/vofToLagrangian
```

The `eulerianInjection` case uses `interFoam` with an
`extractEulerianParticles` functionObject:

```text
type            extractEulerianParticles;
libs            (fieldFunctionObjects);
faceZone        collector;
alpha           alpha.water;
alphaThreshold  0.1;
nLocations      20;
```

The follow-up `lagrangianParticleInjection` and
`lagrangianDistributionInjection` cases use `sprayFoam` and copy Lagrangian
data from the Eulerian case. Their `sprayCloudProperties` use
`injectedParticleInjection` and `cloud eulerianParticleCloud`.

This is the strongest local path for a later VOF-to-Lagrangian audit. It is not
yet proven for the rectangular-slot case and should not be claimed as a finished
VOF-to-DPM coupling branch.

## CFD-Online Thread Summary

Reference:

```text
https://www.cfd-online.com/Forums/openfoam-solving/257216-openfoam-vof-dpm.html
```

The thread is a forum source, not official documentation. It is still useful as
manual follow-up because it discusses:

- OpenFOAM has `interFoam` and DPM-style particle solvers;
- users ask whether VOF-to-DPM conversion exists in OpenFOAM;
- a publication is mentioned: "3D-coupling of Volume-of-Fluid and Lagrangian
  particle tracking for spray atomization simulation in OpenFOAM";
- a public solver is reported in the thread, but also described as not part of
  official OpenFOAM releases;
- private or industrial solvers may exist but must not be assumed available.

Treat all external solver claims as manual follow-up until source, license,
OpenFOAM-version compatibility, and build requirements are verified.

## Candidate Routes

| Route | Physics value | Installation risk | Laptop feasibility | Metric handoff | Overclaiming risk |
| --- | --- | --- | --- | --- | --- |
| Local `vofToLagrangian` tutorial | Converts Eulerian alpha.water structures to particle injection data | Low for tutorial, unknown for adaptation | Good for a bounded smoke | Good for parcel geometry schema | Medium if described as validated coupling |
| `sprayFoam` | Post-primary Lagrangian spray proxy with breakup models | Low locally | Good for tutorial smoke | Good for parcel penetration/spread/SMD | High if used as primary atomization proof |
| `DPMFoam` | Particle-laden flow and coupled solids/cloud transport | Low locally | Good for tutorial smoke | Moderate | Medium; not liquid breakup |
| `reactingParcelFoam` | Complex reacting/evaporating parcel sprays | Low locally, high setup complexity | Possible but heavy | Good if parcel fields exported | High for current non-reacting objective |
| Public VOF-LPT solver | Potentially closest to VOF-to-DPM conversion | Unknown source/build risk | Unknown | Potentially high | High until verified |
| `varRhoTurbVOF` | Variable-density turbulence route for VOF | Unknown source/build risk | Unknown | Same alpha.water metrics | High unless verified |
| `voFoam` / geometrical VOF with AMR | Better interface advection/refinement candidate | Unknown install/build risk | Probably not immediate | High for surfaces/metrics | Medium |
| `twoPhaseInterTrackFoam` | Interface tracking candidate | Unknown local availability | Unknown | Unknown | Medium |
| Basilisk liquid-gas | Strong candidate for primary atomization morphology | Separate toolchain | Likely better than laptop OpenFOAM for AMR | Needs new metric export | Lower if caveated correctly |
| HPC OpenFOAM VOF | Retains OpenFOAM branch with more mesh/time | Requires HPC | Not laptop-feasible | High | Medium if validation caveats kept |

## Compatibility Notes

- `sprayFoam`, `DPMFoam`, `reactingParcelFoam`, `extractEulerianParticles`, and
  `vofToLagrangian` tutorials are locally present in OpenFOAM v2406.
- The audit did not install or build any public third-party VOF-to-DPM solver.
- No package installation, source build, or system OpenFOAM patching was
  performed.
- The GitLab sprayFoam documentation URL supplied for manual reading should be
  checked in a later source-search task if internet verification is required:
  `https://gitlab.com/openfoam/documentation/-/blob/main/content/tools/processing/solvers/rtm/lagrangian-particle/sprayFoam.md`

## Decision

The local `vofToLagrangian` tutorial family justifies a future bounded audit:
copy the tutorial outside Git, run only a dry-run or very short smoke, identify
the particle files produced from `extractEulerianParticles`, and decide whether
the rectangular-slot VOF alpha.water output can feed `injectedParticleInjection`
without custom solver work.

This should be treated as a post-primary conversion/proxy experiment, not a
claim that primary breakup has been solved.
