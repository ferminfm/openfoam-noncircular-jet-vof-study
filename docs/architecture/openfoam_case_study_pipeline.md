# OpenFOAM Case Study Pipeline Architecture

## Scope

This document describes the evidence pipeline for the OpenFOAM rectangular-slot
VOF diagnostic case study. It is a source/evidence workflow, not a new solver
run plan.

## Case Generation And Execution

```mermaid
flowchart LR
  A[Regime question] --> B[Nondimensional parameter design]
  B --> C[Rectangular-slot/nozzle-coupled case templates]
  C --> D[Bounded CPU/MPI OpenFOAM execution outside Git]
  D --> E[Compact summaries in results/]
  D --> F[Raw time, processor, log, and VTK-family outputs outside repo]
```

Controls:

- OpenFOAM is treated as CPU/MPI.
- Raw solver outputs remain under `stack-validation`, not in Git.

## Volume And Surface Extraction

```mermaid
flowchart TB
  A[alpha.water fields] --> B[alpha.water=0.5 VTP surfaces]
  A --> C[Diagnostic volume/surface reconstruction]
  B --> D[Topology audit]
  B --> E[Surface dimensionality audit]
  C --> F[Fidelity and visual review gates]
```

The reconstruction branch is explicitly diagnostic. It derives from existing
`alpha.water` data and adds no CFD resolution or new physics.

## Metric Computation

```text
OpenFOAM field outputs
  -> slice geometry metrics
  -> active axial extent and morphology summaries
  -> VTP topology components
  -> surface quality and dimensionality summaries
  -> compact CSV/JSON evidence
```

[Compact results](../../results/) include per-frame and per-component data.

## Regression Tests

```mermaid
flowchart LR
  A[Observed metric defects] --> B[Coordinate-frame tests]
  A --> C[Nearest-distance tests]
  A --> D[Strict-area tests]
  A --> E[Temporal-consistency tests]
  B --> F[Regression suite]
  C --> F
  D --> F
  E --> F
  G[Dataset and artifact checks] --> F
```

Run the tests from the repository root with
`python3 -m unittest discover -s tests -v`. These checks cover the analysis
code. They do not validate the underlying flow model.

## Visualization

The [reconstruction review](../showcase/openfoam_visual_line_human_decision.md)
compares the effects of cleaning, smoothing and remeshing on five frames.
The [connectivity assessment](../hp20_u12_surface_topology_assessment.md)
uses the original sampled surfaces.
