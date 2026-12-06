"""Check where each question in the protected regression roster went."""

from collections import Counter
import csv
from io import StringIO
import json
from pathlib import PurePosixPath

from build_files_map import BASELINE, PROJECT, REPO, baseline_git, collect

REGRESSION = "business_architecture/ontology/regression"
ROSTER = f"{REGRESSION}/expected.csv"
QUERY_PREFIX = f"{REGRESSION}/queries/"
CURRENT = "ds_business_process/regression"
PARTY_CONTROLS = {
    f"ds_business_process/batches/B32-party-module/negative-queries/{name}.rq"
    for name in ("q21c-no-ship-to-role", "q24b-no-customer-class")
}
CORE_DEFINITION_CHECK = "ds_business_process/validation/dsbp_checks.py"


def check(roster, rows, cases, repo):
    """Account for every legacy query without treating parked or excluded work as replayed."""
    dispositions = {}
    for row in rows:
        path = row["path"]
        if not path.startswith(QUERY_PREFIX):
            continue
        if path in dispositions:
            raise ValueError(f"Duplicate predecessor query disposition: {path}")
        dispositions[path] = row

    keys = Counter(query for case in cases.values() for query in case["queries"])
    seen = set()
    counts = Counter()
    parked = {}
    for row in roster:
        number = row["question"]
        names = row["queries"].split(";") if row["queries"] else []
        if row["status"].startswith("parked:") and row["waits_for"] and not names:
            parked[number] = row["waits_for"]
            continue
        if row["status"] != "answerable" or not names or row["waits_for"]:
            raise ValueError(f"Unexpected predecessor question state: {number}")

        for name in names:
            old = QUERY_PREFIX + name
            if old in seen or old not in dispositions:
                raise ValueError(f"Predecessor query needs one disposition: {old}")
            seen.add(old)
            entry = dispositions[old]
            target = entry["target_path"]
            if entry["disposition"] == "exclude":
                if target or not entry["basis"]:
                    raise ValueError(f"Excluded predecessor query has no usable record: {old}")
                counts["excluded"] += 1
                continue
            if entry["disposition"] not in {"migrate-generalized", "superseded"}:
                raise ValueError(f"Unknown predecessor query disposition: {old}")
            if target in PARTY_CONTROLS or (target == CORE_DEFINITION_CHECK and number == "43"):
                if not (repo / target).is_file():
                    raise ValueError(f"Predecessor validation target is missing: {target}")
                counts["module or validation check"] += 1
                continue
            query = PurePosixPath(target)
            if (query.parent.as_posix() != f"{CURRENT}/queries" or query.suffix != ".rq"
                    or keys[query.stem] != 1 or not (repo / target).is_file()
                    or not (repo / CURRENT / "answers" / f"{query.stem}.csv").is_file()):
                raise ValueError(f"Predecessor query has no registered replay: {old} -> {target}")
            counts["package replay"] += 1

    if seen != dispositions.keys():
        raise ValueError(f"Query dispositions outside the predecessor roster: {sorted(dispositions.keys() - seen)}")
    return counts, parked


def main():
    original = baseline_git(REPO, "cat-file", "blob", f"{BASELINE}:{ROSTER}").decode("utf-8")
    roster = list(csv.DictReader(StringIO(original, newline="")))
    cases = json.loads((PROJECT / "regression/cases.json").read_text(encoding="utf-8"))
    rows = collect(sorted((PROJECT / "migration").glob("*-files.csv")))
    counts, parked = check(roster, rows, cases, REPO)
    print(f"{len(roster)} predecessor questions and {sum(counts.values())} query files.")
    for label, count in sorted(counts.items()):
        print(f"{label}: {count}")
    for number, reason in parked.items():
        print(f"Parked question {number}: {reason}")


if __name__ == "__main__":
    main()
