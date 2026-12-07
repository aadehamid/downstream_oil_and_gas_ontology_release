"""Exercise field-complete preservation and rejection of inconsistent identity traces."""

from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import runpy
import stat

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
    traced = report["identities"]
    assert len(traced) == len(original) == 707
    assert [row["historical"] for row in traced] == original
    assert [row["historical_pointer"] for row in traced] == [f"/{i}" for i in range(707)]
    assert Counter(key for row in original for key in row).most_common()[-5:] == [
        ("prior_name", 98), ("name_change_note", 98), ("scoped_historical_alias", 92),
        ("r1_migration", 43), ("placement_note", 4),
    ]
    assert all(row["historical"]["uri"] == row["current"]["baseline_iri"] for row in traced)


@pytest.mark.parametrize(("defect", "reason"), [
    ("missing historical field", "Unexpected fields"),
    ("missing nested field", "Unexpected historical migration fields"),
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


def test_private_output_cannot_overwrite_or_enter_repo(tmp_path, verifier, verified):
    report, _ = verified
    output = tmp_path / "private.json"
    verifier["write_private_audit"](output, report)
    assert json.loads(output.read_text(encoding="utf-8")) == report
    assert stat.S_IMODE(output.stat().st_mode) == 0o600
    with pytest.raises(FileExistsError):
        verifier["write_private_audit"](output, report)
    with pytest.raises(ValueError, match="outside the source checkout"):
        verifier["write_private_audit"](verifier["REPO"] / "test-private-identity.json", report)
