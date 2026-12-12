"""Exercise field-complete preservation and rejection of inconsistent identity traces."""

from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import runpy
import subprocess
import sys

import pytest

HERE = Path(__file__).resolve().parent


@pytest.fixture(scope="module")
def verifier():
    return runpy.run_path(str(HERE / "trace_predecessor_identity.py"))


@pytest.fixture(scope="module")
def verified(verifier):
    report = verifier["verify"]()
    raw = verifier["committed_blob"](verifier["REPO"], verifier["BASELINE"], verifier["SOURCE"])
    return report, raw


def test_every_historical_value_and_pointer_round_trips(verified):
    report, raw = verified
    original = json.loads(raw)
    assert report["source_sha256"] == sha256(raw).hexdigest()
    assert report["source_sha256"] == "d9466cce768a4dd29df6fc6ee81bc5c589e5b5e5ddb5b77faaca64108e62f091"
    assert report["source_commit"] == "ddf6b68b614c8ae5cdaeb935fe435562bf2678d0"
    assert report["source_path"] == "business_architecture/ontology/build/output/step2-identity-map.json"
    traced = report["identities"]
    assert len(traced) == len(original) == 707
    assert [row["historical"] for row in traced] == original
    assert [row["historical_pointer"] for row in traced] == [f"/{i}" for i in range(707)]
    assert Counter(key for row in original for key in row).most_common()[-5:] == [
        ("prior_name", 98), ("name_change_note", 98), ("scoped_historical_alias", 92),
        ("r1_migration", 43), ("placement_note", 4),
    ]
    assert all(row["historical"]["uri"] == row["current"]["baseline_iri"] for row in traced)
    by_slug = {row["slug"]: row["uri"] for row in original}
    assert [row["historical_parent_iri"] for row in traced] == [
        by_slug[row["parent_slug"]] if row["parent_slug"] is not None else None
        for row in original
    ]
    assert sum("scoped_historical_alias" in row and row["scoped_historical_alias"] is None for row in original) == 86


@pytest.mark.parametrize(("defect", "reason"), [
    ("missing historical field", "Unexpected fields"),
    ("missing nested field", "Unexpected historical migration fields"),
    ("blank historical name", "Invalid historical text"),
    ("move target mismatch", "Historical move disagrees"),
    ("invalid move level", "Invalid historical value"),
    ("optional text null", "Invalid historical text"),
    ("extra csv cell", "Invalid current migration row"),
    ("missing csv cell", "Invalid current migration row"),
    ("blank target", "Invalid current migration row"),
    ("blank exclusion note", "Missing exclusion note"),
    ("bad parent", "Unresolved or inconsistent historical parent"),
    ("duplicate target", "Duplicate or blank current target"),
    ("missing disposition", "current disposition set differ"),
    ("revived retired row", "Invalid disposition"),
])
def test_broken_copy_fails(verified, verifier, defect, reason):
    report, raw = verified
    legacy = json.loads(raw)
    rows = [deepcopy(row["current"]) for row in report["identities"]]
    if defect == "missing historical field":
        legacy[0].pop("proposed_repo_id")
    elif defect == "missing nested field":
        row = next(row for row in legacy if "r1_migration" in row)
        row["r1_migration"].pop("package")
    elif defect == "blank historical name":
        legacy[0]["name"] = "  "
    elif defect in {"move target mismatch", "invalid move level"}:
        move = next(row["r1_migration"] for row in legacy
                    if "to_level" in row.get("r1_migration", {}))
        move["to_level"] = move["to_level"] + 1 if defect == "move target mismatch" else -1
    elif defect == "optional text null":
        legacy[0]["prior_name"] = None
    elif defect == "extra csv cell":
        rows[0][None] = ["surplus"]
    elif defect == "missing csv cell":
        rows[0]["note"] = None
    elif defect == "blank target":
        rows[0]["new_iri"] = "  "
    elif defect == "blank exclusion note":
        next(row for row in rows if row["status"] == "excluded")["note"] = ""
    elif defect == "bad parent":
        next(row for row in legacy if row["parent_slug"])["parent_slug"] = "absent-slug"
    elif defect == "duplicate target":
        first, second, *_ = (row for row in rows if row["new_iri"])
        second["new_iri"] = first["new_iri"]
    elif defect == "missing disposition":
        rows.pop()
    else:
        index = next(i for i, row in enumerate(legacy) if row["deprecated"])
        rows[index]["status"] = "retained"
        rows[index]["new_iri"] = "https://example.test/incorrectly-revived"
    with pytest.raises(ValueError, match=reason):
        verifier["trace"](json.dumps(legacy).encode(), rows)


def test_cli_only_reports_count_and_fixity(tmp_path):
    command = [sys.executable, str(HERE / "trace_predecessor_identity.py")]
    result = subprocess.run(command, cwd=tmp_path, capture_output=True, text=True, check=True)
    assert result.stdout.splitlines() == [
        "707 historical identities trace to the current dispositions.",
        "Protected source SHA-256: d9466cce768a4dd29df6fc6ee81bc5c589e5b5e5ddb5b77faaca64108e62f091",
    ]
    output = tmp_path / "private.json"
    refused = subprocess.run([*command, "--out", str(output)], cwd=tmp_path, capture_output=True)
    assert refused.returncode == 2
    assert not output.exists()
