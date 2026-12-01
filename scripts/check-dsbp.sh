#!/usr/bin/env bash
# The scoped check of a change to files under ds_business_process/ only (DSBP-DEC-0103): the DS_Business_Process
# tests, with the frozen batches' rebuilds left out (DSBP_FROZEN=1), the consistency graph, the check script's own
# tests, and the checks that read the whole tree. It leaves out the release builders and the test suite of the
# ontology and the scripts. scripts/check.sh --dsbp says exactly what it runs.
#
# Run it before you push a change to ds_business_process/ only. Any other change needs scripts/check.sh, and CI runs
# the full check at the end of each wave, every night and at the release. DSBP_FROZEN=0 rebuilds every batch.
set -euo pipefail
exec bash "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/check.sh" --dsbp
