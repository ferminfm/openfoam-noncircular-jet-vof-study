#!/usr/bin/env bash
set -euo pipefail

OPENFOAM_BASHRC="${OPENFOAM_BASHRC:-/usr/lib/openfoam/openfoam2406/etc/bashrc}"
OUTPUT_ROOT="${OUTPUT_ROOT:-$HOME/stack-validation/openfoam-rect-slot}"
RANKS="${RANKS:-4}"
TIMEOUT_SECONDS="${TIMEOUT_SECONDS:-900}"
END_TIME="${END_TIME:-0.012}"
WRITE_INTERVAL="${WRITE_INTERVAL:-0.002}"
MIN_ROOT_FREE_KB="${MIN_ROOT_FREE_KB:-5242880}"
SOURCE_ID="${SOURCE_ID:-rect_slot_geometry_data}"
EXPORT_IDEAL_OVERLAY="${EXPORT_IDEAL_OVERLAY:-0}"
RUN_LABEL="${RUN_LABEL:-rect_slot_geometry_data}"
RUN_KIND="${RUN_KIND:-geometry_data}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
if [[ -n "${CASE_TEMPLATE_DIR:-}" ]]; then
  if [[ "$CASE_TEMPLATE_DIR" = /* ]]; then
    TEMPLATE_DIR="$CASE_TEMPLATE_DIR"
  else
    TEMPLATE_DIR="$REPO_ROOT/$CASE_TEMPLATE_DIR"
  fi
else
  TEMPLATE_DIR="$REPO_ROOT/cases/rect_slot_jet_vof_template"
fi

if [[ "$RANKS" != "1" && "$RANKS" != "4" && "$RANKS" != "12" ]]; then
  echo "ERROR: geometry runner only allows RANKS=1, RANKS=4, or RANKS=12" >&2
  exit 2
fi

if [[ ! -r "$OPENFOAM_BASHRC" ]]; then
  echo "ERROR: OpenFOAM bashrc is not readable: $OPENFOAM_BASHRC" >&2
  exit 3
fi

if [[ ! -d "$TEMPLATE_DIR" ]]; then
  echo "ERROR: case template directory does not exist: $TEMPLATE_DIR" >&2
  exit 8
fi

root_free_kb="$(df -Pk / | awk 'NR == 2 {print $4}')"
if [[ "$root_free_kb" -lt "$MIN_ROOT_FREE_KB" ]]; then
  echo "ERROR: root partition has less than 5 GB free: ${root_free_kb} KB" >&2
  exit 4
fi

set +e +u
# shellcheck source=/usr/lib/openfoam/openfoam2406/etc/bashrc
source "$OPENFOAM_BASHRC"
source_status=$?
set -euo pipefail

if [[ "$source_status" -ne 0 ]]; then
  echo "ERROR: failed to source OpenFOAM bashrc: $OPENFOAM_BASHRC" >&2
  exit 5
fi

for tool in blockMesh checkMesh decomposePar reconstructPar foamToVTK interFoam; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    echo "ERROR: required OpenFOAM tool is unavailable after sourcing: $tool" >&2
    exit 6
  fi
done

if [[ "$RANKS" != "1" ]] && ! command -v mpirun >/dev/null 2>&1; then
  echo "ERROR: mpirun is unavailable for parallel run" >&2
  exit 7
fi

run_id="${RUN_LABEL}_$(date +%Y%m%d-%H%M%S)_r${RANKS}"
run_root="$OUTPUT_ROOT/$run_id"
case_dir="$run_root/case"
metrics_dir="$run_root/metrics"

mkdir -p "$case_dir" "$metrics_dir"
cp -a "$TEMPLATE_DIR/." "$case_dir/"

export END_TIME WRITE_INTERVAL
perl -0pi -e 's/endTime\s+[-+0-9.eE]+;/endTime         $ENV{END_TIME};/' "$case_dir/system/controlDict"
perl -0pi -e 's/writeInterval\s+[-+0-9.eE]+;/writeInterval   $ENV{WRITE_INTERVAL};/' "$case_dir/system/controlDict"

if [[ "$RANKS" == "12" ]]; then
  DECOMP_N="(3 2 2)"
else
  DECOMP_N="(2 2 1)"
fi

export DECOMP_N RANKS
perl -0pi -e 's/numberOfSubdomains\s+\d+;/numberOfSubdomains $ENV{RANKS};/' "$case_dir/system/decomposeParDict"
perl -0pi -e 's/n\s+\([^)]+\);/n           $ENV{DECOMP_N};/' "$case_dir/system/decomposeParDict"

cat >"$run_root/RUN_INFO.txt" <<INFO
run_id=$run_id
run_kind=$RUN_KIND
repo_root=$REPO_ROOT
template_dir=$TEMPLATE_DIR
case_dir=$case_dir
openfoam_bashrc=$OPENFOAM_BASHRC
WM_PROJECT_VERSION=${WM_PROJECT_VERSION:-unset}
ranks=$RANKS
timeout_seconds=$TIMEOUT_SECONDS
end_time=$END_TIME
write_interval=$WRITE_INTERVAL
export_ideal_overlay=$EXPORT_IDEAL_OVERLAY
root_free_kb=$root_free_kb
claim=bounded geometry-data proxy only; not validation or stationarity
INFO

(
  cd "$case_dir"
  timeout "$TIMEOUT_SECONDS" blockMesh
) >"$run_root/log.blockMesh" 2>&1

(
  cd "$case_dir"
  timeout "$TIMEOUT_SECONDS" checkMesh -allTopology -allGeometry
) >"$run_root/log.checkMesh" 2>&1

if [[ "$RANKS" == "1" ]]; then
  (
    cd "$case_dir"
    timeout "$TIMEOUT_SECONDS" interFoam
  ) >"$run_root/log.interFoam" 2>&1
else
  (
    cd "$case_dir"
    timeout "$TIMEOUT_SECONDS" decomposePar
  ) >"$run_root/log.decomposePar" 2>&1
  (
    cd "$case_dir"
    timeout "$TIMEOUT_SECONDS" mpirun -np "$RANKS" interFoam -parallel
  ) >"$run_root/log.interFoam.parallel" 2>&1
  (
    cd "$case_dir"
    timeout "$TIMEOUT_SECONDS" reconstructPar
  ) >"$run_root/log.reconstructPar" 2>&1
fi

(
  cd "$case_dir"
  timeout "$TIMEOUT_SECONDS" foamToVTK -fields "(alpha.water)" -time "0:"
) >"$run_root/log.foamToVTK" 2>&1

python3 "$REPO_ROOT/scripts/postprocess_slice_metrics.py" \
  --input-vtu-glob "$case_dir/VTK/*/internal.vtu" \
  --output "$metrics_dir/rect_slot_slice_metrics.csv" \
  --source-id "$SOURCE_ID" \
  --threshold 0.5

if [[ "$EXPORT_IDEAL_OVERLAY" == "1" ]]; then
  python3 "$REPO_ROOT/scripts/export_ideal_overlay.py" \
    --input "$metrics_dir/rect_slot_slice_metrics.csv" \
    --output-dir "$metrics_dir/ideal_overlay" \
    --source-label "OpenFOAM rectangular-slot VOF coarse proxy" \
    --fit-readiness blocked_pending_stationary_window
else
  echo "Ideal overlay export skipped: transient geometry metrics are not fit-ready." \
    >"$metrics_dir/ideal_overlay_skipped.txt"
fi

echo "Geometry-data run completed: $run_root"
echo "Metrics: $metrics_dir/rect_slot_slice_metrics.csv"
