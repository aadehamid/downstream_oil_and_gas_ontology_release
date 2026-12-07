#!/usr/bin/env bash
# Build a pack with an external role, export the browser answer and check the result.
set -euo pipefail

if [[ "$#" -lt 3 || "$#" -gt 4 || ( "$#" -eq 4 && "$4" != --preview ) ]]; then
  echo "Usage: bash rehearse_added_role.sh BUNDLE INDEX NEW_WORK_DIRECTORY [--preview]" >&2
  exit 2
fi

root=$(cd "$(dirname "$0")/../../.." && pwd -P)
bundle=$(cd "$1" && pwd -P)
index=$(cd "$(dirname "$2")" && pwd -P)/$(basename "$2")
work=$(cd "$(dirname "$3")" && pwd -P)/$(basename "$3")
case "$work/" in
  "$root/"*|"$bundle/"*)
    echo "Use a new work directory outside the source checkout and reference bundle." >&2
    exit 2
    ;;
esac
mkdir "$work"
intake="$root/ds_business_process/intake"
settings="$work/settings.toml"
pack="$work/intake"
answer="$work/sample-review-measure.kpi-intake.json"
report="$work/answer-check.txt"
cp "$intake/settings.toml" "$settings"
cat >> "$settings" <<'TOML'

[[pick_list.roles.add]]
id = "sample-review-coordinator"
label = "Sample Review Coordinator"
TOML

printf 'Source commit: %s\nWorkspace: %s\n' "$(git -C "$root" rev-parse HEAD)" "$work"
python=(uv run --no-project --with rdflib==7.6.0 --with openpyxl==3.1.5 python -B)
selection=(--source "$bundle" --index "$index" --settings "$settings")
if [[ "$#" -eq 4 ]]; then
  selection+=(--preview)
fi
"${python[@]}" "$intake/render_pack.py" "${selection[@]}" --out "$pack"
node "$root/ds_business_process/batches/B83-intake-pack/test_intake_browser.mjs" \
  "$pack/kpi-intake-form.html" --added-role-output "$answer"

status=0
"${python[@]}" "$intake/check_answers.py" "${selection[@]}" --pack "$pack" "$answer" > "$report" 2>&1 || status=$?
printf 'Answer checker status: %s\n' "$status"
test "$status" -eq 1
grep -F 'No answer routes this request elsewhere.' "$report"
grep -F 'For the Architect: 6.1 names "Sample Review Coordinator".' "$report"
