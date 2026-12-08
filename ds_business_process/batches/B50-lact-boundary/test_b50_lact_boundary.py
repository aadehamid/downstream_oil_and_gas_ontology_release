"""Tests for batch B50, where crude gathering meets the Upstream fence (H-10), written before the change (validation
first, DSBP-DEC-0011).

* The decision register holds DSBP-DEC-0130, quoting the owner's "All as recommended" of 2026-12-02, and naming the
  LACT unit and this batch's evidence.
* The scope review's H-10 row and its Upstream row place the boundary at the LACT unit, cite DSBP-DEC-0130, and no
  longer say that the boundary waits for an evidence row. The B50 snapshot still has NGL fractionation and power
  trading awaiting evidence.
* BUILD-STATUS says the boundary is set (DSBP-DEC-0130).
* Every evidence row names a source of this batch's `sources.csv` or, for the API catalogue and the three 10-Ks earlier batches list,
  of the source register; the boundary rests on a tier 1 regulator row, and the
  placement of crude gathering under Midstream & Logistics on the filings of 3 or more companies, each quoted.
  API's standards are cited by link and title only: their rows carry no passage.
* B50 has no build script, and its Core snapshot does not cite DSBP-DEC-0130.
"""
from __future__ import annotations

import csv
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
DSBP = HERE.parents[1]
REGISTER = DSBP / "registers" / "decision-register.md"
SOURCE_REGISTER = DSBP / "registers" / "sources.csv"
SCOPE = DSBP / "foundations" / "scope-review.md"
STATUS = DSBP / "BUILD-STATUS.md"
CORE = DSBP / "ontology" / "core" / "core.ttl"
DEC = "DSBP-DEC-0130"
B50_COMMIT = "48c136914376543e15e3d99dad9aca90beb420e1"
H10_ROW = "| Downstream-adjacent work from the vision (H-10)"


def rows(name: str) -> list[dict[str, str]]:
    with (HERE / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def single_row(text: str, starts: str) -> str:
    found = [line for line in text.splitlines() if line.startswith(starts)]
    assert len(found) == 1, f"expected one row starting {starts!r}, found {len(found)}"
    return found[0]


def table_row(path: Path, starts: str) -> str:
    return single_row(path.read_text(encoding="utf-8"), starts)


def b50_text(path: Path) -> str:
    repo = DSBP.parent
    return subprocess.check_output(
        ["git", "show", f"{B50_COMMIT}:{path.relative_to(repo).as_posix()}"],
        cwd=repo,
        encoding="utf-8",
    )


def test_the_register_records_the_owners_answer():
    row = table_row(REGISTER, f"| {DEC} |")
    assert '"All as recommended"' in row
    assert "2026-12-02" in row
    assert "LACT" in row
    assert "batches/B50-lact-boundary/" in row


def test_the_register_lists_the_decision_once_and_after_the_ones_before_it():
    text = REGISTER.read_text(encoding="utf-8")
    ids = re.findall(r"^\| (DSBP-DEC-\d{4}) \|", text, re.M)
    assert ids.count(DEC) == 1
    assert ids == sorted(ids)


def test_the_scope_reviews_h10_row_sets_the_boundary():
    row = table_row(SCOPE, H10_ROW)
    assert "LACT" in row and DEC in row
    assert "where crude gathering meets the Upstream fence, need" not in row


def test_the_b50_scope_review_leaves_later_additions_pending():
    row = single_row(b50_text(SCOPE), H10_ROW)
    assert "NGL fractionation" in row and "power trading" in row and "still need" in row


def test_the_scope_reviews_upstream_row_names_the_line():
    row = table_row(SCOPE, "| Upstream (exploration and production)")
    assert "LACT" in row and DEC in row
    assert "is set with the H-10 evidence row" not in row
    for label in ("Manage Lease Contract", "Perform Lease Actualization", "Settle First Purchaser/Leases",
                  "Manage Marketing Interests & Royalty Payments"):
        assert label in row, f"the Upstream row must keep {label} in the reference (no dilution)"
    assert "royalty measurement are Upstream" not in row


def test_build_status_says_the_boundary_is_set():
    text = STATUS.read_text(encoding="utf-8")
    assert DEC in text
    assert "which also sets where crude gathering meets the Upstream fence" not in text


SOURCE_COLUMNS = ["key", "url", "title", "publisher", "version", "issued", "access_date", "tier", "kind"]
EVIDENCE_COLUMNS = ["evidence_id", "claim", "source_key", "passage", "company", "read_via"]


def test_the_lists_have_their_columns():
    with (HERE / "sources.csv").open(encoding="utf-8") as f:
        assert next(csv.reader(f)) == SOURCE_COLUMNS
    with (HERE / "evidence.csv").open(encoding="utf-8") as f:
        assert next(csv.reader(f)) == EVIDENCE_COLUMNS


def all_sources() -> dict[str, dict[str, str]]:
    with SOURCE_REGISTER.open(encoding="utf-8", newline="") as f:
        found = {r["key"]: {**r, "url": r["address"]} for r in csv.DictReader(f)}
    found.update({r["key"]: r for r in rows("sources.csv")})
    return found


def test_every_evidence_row_names_a_listed_source():
    keys = all_sources()
    assert all(r["source_key"] in keys for r in rows("evidence.csv"))
    assert all(keys[r["source_key"]]["url"].startswith("https://") for r in rows("evidence.csv"))
    assert all(r["url"].startswith("https://") for r in rows("sources.csv"))


def test_the_boundary_rests_on_a_tier_1_regulator_quote():
    sources = all_sources()
    boundary = [r for r in rows("evidence.csv") if r["claim"] == "boundary"]
    assert any(sources[r["source_key"]]["tier"] == "1" and sources[r["source_key"]]["kind"] == "regulator"
               and "LACT" in r["passage"] for r in boundary)


def test_the_placement_rests_on_three_companies():
    placement = [r for r in rows("evidence.csv") if r["claim"] == "placement"]
    sources = all_sources()
    assert all(r["passage"] and r["company"] and sources[r["source_key"]]["tier"] == "2" for r in placement)
    assert len({r["company"] for r in placement}) >= 3


def test_api_standards_are_cited_by_link_and_title_only():
    sources = all_sources()
    api = [r for r in rows("evidence.csv") if sources[r["source_key"]]["publisher"] == "American Petroleum Institute"]
    assert len(api) == 2, "the batch cites API MPMS Chapters 6.4A and 18.1"
    assert all(r["passage"] == "" for r in api)


def test_the_batch_changes_no_text_of_the_core():
    assert not (HERE / "build_candidate.py").exists()
    assert DEC not in b50_text(CORE)
