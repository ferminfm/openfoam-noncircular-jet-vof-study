#!/usr/bin/env bash
set -euo pipefail

OPENFOAM_BASHRC="${OPENFOAM_BASHRC:-/usr/lib/openfoam/openfoam2406/etc/bashrc}"
MIN_ROOT_FREE_KB="${MIN_ROOT_FREE_KB:-5242880}"

if [[ ! -r "$OPENFOAM_BASHRC" ]]; then
  echo "ERROR: OpenFOAM bashrc is not readable: $OPENFOAM_BASHRC" >&2
  exit 2
fi

root_free_kb="$(df -Pk / | awk 'NR == 2 {print $4}')"
if [[ "$root_free_kb" -lt "$MIN_ROOT_FREE_KB" ]]; then
  echo "ERROR: root partition has less than 5 GB free: ${root_free_kb} KB" >&2
  exit 3
fi

set +e +u
# shellcheck source=/usr/lib/openfoam/openfoam2406/etc/bashrc
source "$OPENFOAM_BASHRC"
source_status=$?
set -euo pipefail

if [[ "$source_status" -ne 0 ]]; then
  echo "ERROR: failed to source OpenFOAM bashrc: $OPENFOAM_BASHRC" >&2
  exit 4
fi

echo "OpenFOAM bashrc: $OPENFOAM_BASHRC"
echo "WM_PROJECT_VERSION=${WM_PROJECT_VERSION:-unset}"
echo "WM_PROJECT_DIR=${WM_PROJECT_DIR:-unset}"
echo "FOAM_APPBIN=${FOAM_APPBIN:-unset}"
echo "FOAM_TUTORIALS=${FOAM_TUTORIALS:-unset}"
echo "root_free_kb=$root_free_kb"

if command -v foamVersion >/dev/null 2>&1; then
  foamVersion
else
  echo "foamVersion command: unavailable"
fi

echo
echo "Solver availability:"
for solver in interFoam multiphaseInterFoam compressibleInterFoam interIsoFoam sprayFoam reactingParcelFoam; do
  if command -v "$solver" >/dev/null 2>&1; then
    echo "  $solver: yes ($(command -v "$solver"))"
  else
    echo "  $solver: no"
  fi
done

if [[ ! -d "${FOAM_TUTORIALS:-}" ]]; then
  echo "ERROR: FOAM_TUTORIALS is not a directory" >&2
  exit 5
fi

if ! command -v interFoam >/dev/null 2>&1; then
  echo "ERROR: interFoam is unavailable" >&2
  exit 6
fi

echo
echo "Preflight OK for bounded CPU/MPI interFoam smoke work."
