# hp20/U12 Surface Topology Assessment

## Classification

`HP20_U12_SMALL_ARTIFACT_COMPONENTS`

The hp20/U12 alpha.water = 0.5 surface is dominated by one connected 3D
component in every parsed frame. Intermittent disconnected components exist, but
they are small, nonpersistent, and the larger detached-size candidates occur at
or near the outlet plane after the jet front has reached the downstream boundary.
This does not support a breakup-proxy upgrade.

## Evidence

Primary alpha.water = 0.5 topology:

- alpha.water = 0.5 VTP files found: 25
- frames analyzed: 25
- max component count: 26
- max detached-size component candidate count in any one frame: 1
- max persistent detached-candidate run length: 1 frame
- minimum largest-component face fraction: 0.9791207244404824
- final largest-component face fraction: 0.9791207244404824
- outlet touched: true

The largest alpha.water = 0.5 component remains at least about 97.9% of all
surface faces. That is consistent with a connected deformed jet core rather than
a fragmented interface.

## Intermittent Components

Most non-largest components are tiny. Several early small components have only
about 12 faces each. Two detached-size candidates appear:

- `t = 0.009 s`: one non-largest component with 580 faces, near `z = 0.0582` to
  `0.0600 m`
- `t = 0.012 s`: one non-largest component with 1492 faces, near `z = 0.0574`
  to `0.0600 m`

Both are downstream/outlet-adjacent. They do not persist in consecutive saved
frames and should be treated as outlet/threshold topology artifacts or late
boundary-contaminated pieces, not as resolved detached droplets.

## Threshold Sensitivity

Optional alpha-level checks show stronger fragmentation at off-interface
thresholds:

- alpha.water = 0.05: many components, persistent by the same size rule
- alpha.water = 0.95: multiple liquid-rich threshold surfaces, persistent by the
  same size rule

These thresholds are useful diagnostics, but they are not the primary
alpha.water = 0.5 interface topology. Their fragmentation does not override the
alpha.water = 0.5 result because thresholded envelopes/cores can split inside a
connected VOF structure.

## Interpretation

The previous projection diagnostic reported up to 12 projected liquid
components. The 3D surface audit shows that this is not persistent 3D breakup of
the alpha.water = 0.5 interface. The projection count is mainly a projection,
threshold, and downstream boundary artifact.

The hp20/U12 case remains useful as a high-density gas VOF KH morphology proxy:
it shows connected waviness and deformation. It is not validated atomization,
not DNS/LES-quality breakup, not production CFD, not experimental agreement, and
not statistically stationary.

## Breakup-Proxy Decision

Breakup-proxy support: false.

The result remains:

`HIGH_PRESSURE_KH_DEFORMED_BUT_NOT_BREAKUP`
