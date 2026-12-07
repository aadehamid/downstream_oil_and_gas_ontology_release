"""Verify Step 2 identities against the current disposition of every process."""

from argparse import ArgumentParser
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "B66-release-file-map"))
try:
    from build_files_map import BASELINE, PROJECT, REPO, committed_blob, verify_commit
finally:
    sys.path.pop(0)

SOURCE = "business_architecture/ontology/build/output/step2-identity-map.json"
REQUIRED = {"uri", "slug", "level", "name", "skos_notation", "parent_slug", "minted", "proposed_repo_id", "deprecated"}
OPTIONAL = {"prior_name", "name_change_note", "scoped_historical_alias", "r1_migration", "placement_note"}
MOVE = {"package", "date", "from_level", "from_parent", "historical_breadcrumb", "to_level", "to_parent"}
CHANGE = {"package", "date", "change", "note"}
STATUSES = {"retained", "relabeled", "modified", "deprecated", "excluded"}
MAP_FIELDS = ("baseline_iri", "new_iri", "status", "note")


def nonblank(value):
    return isinstance(value, str) and bool(value.strip())


def unique(rows, field, label):
    index = {row[field]: row for row in rows}
    if len(index) != len(rows) or any(not nonblank(key) for key in index):
        raise ValueError(f"Duplicate or blank {label}.")
    return index


def validate_history(identity, index):
    keys = identity.keys()
    if not REQUIRED <= keys or keys - REQUIRED - OPTIONAL:
        raise ValueError(f"Unexpected fields at historical identity /{index}.")
    text_fields = {"uri", "slug", "name", "proposed_repo_id"} | (keys & {"prior_name", "name_change_note", "placement_note"})
    if any(not nonblank(identity[key]) for key in text_fields):
        raise ValueError(f"Invalid historical text at /{index}.")
    if (type(identity["level"]) is not int or identity["level"] < 0
            or type(identity["minted"]) is not bool or type(identity["deprecated"]) is not bool
            or any(identity[key] is not None and not nonblank(identity[key])
                   for key in ("skos_notation", "parent_slug", "scoped_historical_alias") if key in identity)
            or identity["minted"] != (identity["skos_notation"] is None)):
        raise ValueError(f"Invalid historical identity or level at /{index}.")
    if "r1_migration" in identity:
        history = identity["r1_migration"]
        if not isinstance(history, dict) or set(history) not in (MOVE, CHANGE):
            raise ValueError(f"Unexpected historical migration fields at /{index}/r1_migration.")
        for key, value in history.items():
            valid = type(value) is int and value >= 0 if key in {"from_level", "to_level"} else nonblank(value)
            if not valid:
                raise ValueError(f"Invalid historical value at /{index}/r1_migration/{key}.")
        if set(history) == MOVE and (history["to_level"], history["to_parent"]) != (
                identity["level"], identity["parent_slug"]):
            raise ValueError(f"Historical move disagrees with /{index}/level or parent_slug.")


def snapshot_index(identities):
    if not isinstance(identities, list) or not identities or any(not isinstance(row, dict) for row in identities):
        raise ValueError("Expected historical identity records.")
    for index, identity in enumerate(identities):
        validate_history(identity, index)
        proposed = identity["skos_notation"] or identity["slug"]
        if identity["proposed_repo_id"] != proposed:
            raise ValueError(f"Invalid proposed ID at historical identity /{index}.")
    by_slug = unique(identities, "slug", "predecessor slug")
    by_iri = unique(identities, "uri", "predecessor IRI")
    unique(identities, "proposed_repo_id", "historical proposed ID")
    for index, identity in enumerate(identities):
        slug = identity["parent_slug"]
        parent = by_slug.get(slug)
        if ((slug is None and identity["level"] != 0)
                or (slug is not None and (parent is None or parent["level"] + 1 != identity["level"]))):
            raise ValueError(f"Unresolved or inconsistent historical parent at /{index}/parent_slug.")
    return by_iri, by_slug


def trace(contents, current):
    identities = json.loads(contents)
    if not isinstance(identities, list) or len(identities) != 707 or any(not isinstance(row, dict) for row in identities):
        raise ValueError("Expected the 707 historical identity records.")
    current = list(current)
    for index, row in enumerate(current, start=2):
        if (set(row) != set(MAP_FIELDS) or any(not isinstance(value, str) for value in row.values())
                or any(value and not value.strip() for value in row.values())):
            raise ValueError(f"Invalid current migration row {index}.")
        if row["status"] == "excluded" and not nonblank(row["note"]):
            raise ValueError(f"Missing exclusion note in current migration row {index}.")
    by_iri, by_slug = snapshot_index(identities)
    dispositions = unique(current, "baseline_iri", "baseline disposition")
    if dispositions.keys() != by_iri.keys():
        raise ValueError("The predecessor identities and the current disposition set differ.")
    active = [row for row in current if row["status"] != "excluded"]
    unique(active, "new_iri", "current target IRI")

    traced = []
    for index, identity in enumerate(identities):
        slug = identity["parent_slug"]
        parent = by_slug.get(slug)
        current_row = dispositions[identity["uri"]]
        status = current_row["status"]
        if (status not in STATUSES or bool(current_row["new_iri"]) == (status == "excluded")
                or (identity["deprecated"] and status not in {"excluded", "deprecated"})):
            raise ValueError(f"Invalid disposition for historical identity /{index}.")
        traced.append({
            "historical_pointer": f"/{index}",
            "historical_parent_iri": parent["uri"] if parent else None,
            "historical": identity,
            "current": current_row,
        })
    return {
        "source_commit": BASELINE,
        "source_path": SOURCE,
        "source_sha256": sha256(contents).hexdigest(),
        "identities": traced,
    }


def verify():
    verify_commit(REPO, BASELINE)
    contents = committed_blob(REPO, BASELINE, SOURCE)
    with (PROJECT / "migration/core-process-map.csv").open(encoding="utf-8", newline="") as stream:
        rows = csv.DictReader(stream)
        if rows.fieldnames != list(MAP_FIELDS):
            raise ValueError("Unexpected current migration columns.")
        return trace(contents, rows)


def main():
    ArgumentParser(description=__doc__).parse_args()
    try:
        report = verify()
    except (OSError, ValueError) as error:
        raise SystemExit(str(error)) from error
    print(f"{len(report['identities'])} historical identities trace to the current dispositions.")
    print(f"Protected source SHA-256: {report['source_sha256']}")


if __name__ == "__main__":
    main()
