"""Check the complete predecessor fact trace and CSV preservation."""

import pytest

import verify_core_fact_history as history


def test_published_fact_rows_all_keep_their_predecessor_provenance():
    rows, digests = history.verify()
    assert len(rows) == 640
    assert len({row["baseline_iri"] for row in rows}) == 640
    assert set(rows[0]) == set(history.FIELDS + history.DISPOSITION_FIELDS)
    assert set(digests) == {"canonical-facts.csv", "counts.json"}


def test_history_join_preserves_trace_fields_and_rejects_a_missing_mapping():
    table = (
        b"subject,predicate,object,mention_count,row_ids,raw_verbs,notes\n"
        b'old1,core:precedes,old2,2,REL-01;REL-02,precedes;follows,"original, verified"\n'
    )
    disposition = {
        "baseline_iri": f"{history.OLD_FACT}old1--precedes--old2",
        "new_iri": "",
        "status": "excluded",
        "note": "Example disposition.",
    }
    (row,) = history.rows_for_history(table, [disposition])
    assert tuple(row[key] for key in history.FIELDS) == (
        "old1", "core:precedes", "old2", "2", "REL-01;REL-02", "precedes;follows", "original, verified",
    )
    with pytest.raises(ValueError, match="Missing unique disposition"):
        history.rows_for_history(table, [])
