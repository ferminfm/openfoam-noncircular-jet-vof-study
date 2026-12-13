#!/usr/bin/env bash
set -euo pipefail

OPENFOAM_BASHRC="${OPENFOAM_BASHRC:-/usr/lib/openfoam/openfoam2406/etc/bashrc}"
OUTPUT_ROOT="${OUTPUT_ROOT:-$HOME/stack-validation/openfoam-rect-slot}"
RANKS="${RANKS:-1}"
TIMEOUT_SECONDS="${TIMEOUT_SECONDS:-180}"
MIN_ROOT_FREE_KB="${MIN_ROOT_FREE_KB:-5242880}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
TEMPLATE_DIR="$REPO_ROOT/cases/rect_slot_jet_vof_template"

if [[ "$RANKS" != "1" && "$RANKS" != "4" ]]; then
  echo "ERROR: smoke runner only allows RANKS=1 or RANKS=4" >&2
  exit 2
fi

if [[ ! -r "$OPENFOAM_BASHRC" ]]; then
  echo "ERROR: OpenFOAM bashrc is not readable: $OPENFOAM_BASHRC" >&2
  exit 3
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

if ! command -v blockMesh >/dev/null 2>&1; then
  echo "ERROR: blockMesh is unavailable after sourcing OpenFOAM" >&2
  exit 6
fi

if ! command -v interFoam >/dev/null 2>&1; then
  echo "ERROR: interFoam is unavailable after sourcing OpenFOAM" >&2
  exit 7
fi

run_id="rect_slot_smoke_$(date +%Y%m%d-%H%M%S)_r${RANKS}"
run_root="$OUTPUT_ROOT/$run_id"
case_dir="$run_root/case"

mkdir -p "$case_dir"
cp -a "$TEMPLATE_DIR/." "$case_dir/"

cat >"$run_root/SMOKE_RUN_INFO.txt" <<INFO
run_id=$run_id
repo_root=$REPO_ROOT
template_dir=$TEMPLATE_DIR
case_dir=$case_dir
openfoam_bashrc=$OPENFOAM_BASHRC
WM_PROJECT_VERSION=${WM_PROJECT_VERSION:-unset}
ranks=$RANKS
timeout_seconds=$TIMEOUT_SECONDS
root_free_kb=$root_free_kb
claim=bounded smoke only; not validation or stationarity
INFO

(
  cd "$case_dir"
  timeout "$TIMEOUT_SECONDS" blockMesh
) >"$run_root/log.blockMesh" 2>&1

if [[ "$RANKS" == "1" ]]; then
  (
    cd "$case_dir"
    timeout "$TIMEOUT_SECONDS" interFoam
  ) >"$run_root/log.interFoam" 2>&1
else
  if ! command -v mpirun >/dev/null 2>&1; then
    echo "ERROR: mpirun is unavailable for RANKS=4" >&2
    exit 8
  fi
  (
    cd "$case_dir"
    timeout "$TIMEOUT_SECONDS" decomposePar
  ) >"$run_root/log.decomposePar" 2>&1
  (
    cd "$case_dir"
    timeout "$TIMEOUT_SECONDS" mpirun -np "$RANKS" interFoam -parallel
  ) >"$run_root/log.interFoam.parallel" 2>&1
fi

echo "Smoke run completed: $run_root"
echo "Case directory: $case_dir"
