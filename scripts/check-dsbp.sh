#!/usr/bin/env bash
# The scoped check of a change to files under ds_business_process/ only (DSBP-DEC-0103): the DS_Business_Process
# tests, less the frozen batches' tests that frozen.sha256 lists while every file they read is unchanged
# (DSBP_FROZEN=1), the consistency graph, the check script's own tests and those of scripts/lane.sh, the suite's tests
# that read the DS_Business_Process documents, check V1 on the real releases, and the checks that read the whole tree.
# It leaves out the release builders and the rest of the test suite. scripts/check.sh --dsbp says exactly what it runs.
#
# Run it before you push a change to ds_business_process/ only; the pre-push hook picks it for such a push. Any other
# change needs scripts/check.sh. Start the full check in CI by hand at the end of each wave and before the release.
# DSBP_FROZEN=0 runs every batch test.
set -euo pipefail
exec bash "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/check.sh" --dsbp
