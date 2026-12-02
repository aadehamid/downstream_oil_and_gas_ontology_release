#!/usr/bin/env bash
# Prints the lane of the change from BASE to HEAD (DSBP-DEC-0103): "dsbp" when every file it changes, adds, deletes
# or renames (both names) is under ds_business_process/ and none is a file of the frozen batches' machinery (a file
# straight in ds_business_process/batches/, such as frozen.sha256, batch_suite.py or conftest.py) or a pytest setting
# (a conftest.py, pytest.ini, pyproject.toml, setup.cfg or tox.ini at any depth); otherwise "full".
# A change Git cannot list, or one with no file, is "full". The CI workflow's scope job and scripts/hooks/pre-push
# use it; scripts/test_lane.py tests it.
#   bash scripts/lane.sh BASE HEAD
set -uo pipefail
base="${1:-}" head="${2:-}"
say() { echo "$1"; exit 0; }
[ -n "$base" ] && [ -n "$head" ] || say full
files="$(git -c core.quotePath=true diff --name-only --no-renames "$base...$head" 2>/dev/null)" || say full
[ -n "$files" ] || say full
while IFS= read -r f; do
  case "${f##*/}" in
    conftest.py|pytest.ini|pyproject.toml|setup.cfg|tox.ini) say full ;;
  esac
  case "$f" in
    ds_business_process/batches/*/*) ;;
    ds_business_process/batches/*) say full ;;
    ds_business_process/*) ;;
    *) say full ;;
  esac
done <<<"$files"
say dsbp
