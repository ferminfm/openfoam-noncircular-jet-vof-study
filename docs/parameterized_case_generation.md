# Parameterized Rectangular-Slot Case Generation

## Script

Use:

```text
scripts/make_rect_slot_domain_variant.py
```

The script copies an existing case template and patches controlled parameters:

```text
--axial-length
--axial-cells
--x-cell-factor
--y-cell-factor
--inlet-velocity
--delta-t
--end-time
--write-interval
--max-delta-t
--label
```

It does not mutate the base template.

## Git Policy

Generated run cases for smoke tests should normally be written outside Git:

```text
stack-validation/20260612-openfoam-noncircular-jet-vof/generated_templates
```

Only stable, intentionally curated templates should be committed under
`cases/`.

## Example: U=4 m/s 0.20 m Smoke Template

Command used for the bounded velocity smoke:

```bash
python3 scripts/make_rect_slot_domain_variant.py \
  --base-template cases/rect_slot_jet_vof_x020_template \
  --output-template stack-validation/20260612-openfoam-noncircular-jet-vof/generated_templates/rect_slot_x020_u4_smoke_template \
  --axial-length 0.20 \
  --axial-cells 300 \
  --inlet-velocity 4 \
  --end-time 0.004 \
  --write-interval 0.002 \
  --max-delta-t 2.5e-05 \
  --label "x020 U4 smoke" \
  --force
```

The generated template was then run through the existing bounded runner:

```bash
CASE_TEMPLATE_DIR=stack-validation/20260612-openfoam-noncircular-jet-vof/generated_templates/rect_slot_x020_u4_smoke_template \
RUN_LABEL=rect_slot_x020_u4_smoke \
SOURCE_ID=rect_slot_x020_u4_smoke \
RUN_KIND=atomization_parameter_smoke \
END_TIME=0.004 \
WRITE_INTERVAL=0.002 \
RANKS=4 \
TIMEOUT_SECONDS=600 \
bash scripts/run_rect_slot_geometry_data.sh
```

## Next Example: U=8 m/s Micro-Smoke Planning

If a `U=8 m/s` test is approved, keep it short and explicitly non-stationary:

```bash
python3 scripts/make_rect_slot_domain_variant.py \
  --base-template cases/rect_slot_jet_vof_x020_template \
  --output-template stack-validation/20260612-openfoam-noncircular-jet-vof/generated_templates/rect_slot_x020_u8_micro_template \
  --axial-length 0.20 \
  --axial-cells 300 \
  --inlet-velocity 8 \
  --end-time 0.002 \
  --write-interval 0.001 \
  --max-delta-t 1.25e-05 \
  --label "x020 U8 micro" \
  --force
```

This would only test stability and initial interface response. It would not be
a stationarity run or validation-quality atomization result.

## Refined U=8 Micro-Smoke Template

The refined template is generated in Git because it is a curated case template:

```bash
python3 scripts/make_rect_slot_domain_variant.py \
  --base-template cases/rect_slot_jet_vof_x020_template \
  --output-template cases/rect_slot_jet_vof_x020_refined_template \
  --axial-length 0.20 \
  --axial-cells 300 \
  --x-cell-factor 2 \
  --y-cell-factor 2 \
  --label "x020 refined rectangular-slot" \
  --force
```

For bounded smoke runs, write velocity-specific generated templates outside
Git under the task output root:

```bash
python3 scripts/make_rect_slot_domain_variant.py \
  --base-template cases/rect_slot_jet_vof_x020_refined_template \
  --output-template stack-validation/20260617-openfoam-refined-slot-u8-micro-smoke/generated_templates/rect_slot_x020_refined_u8_micro_template \
  --axial-length 0.20 \
  --axial-cells 300 \
  --inlet-velocity 8 \
  --delta-t 6.25e-06 \
  --end-time 0.002 \
  --write-interval 0.001 \
  --max-delta-t 6.25e-06 \
  --label "x020 refined U8 micro" \
  --force
```

The refined `U=8` time step is smaller than the coarse-template example
because the refined slot height cell size is `1.667e-4 m`, giving an estimated
`maxCo=0.3` transverse limit near `6.25e-6 s`.
