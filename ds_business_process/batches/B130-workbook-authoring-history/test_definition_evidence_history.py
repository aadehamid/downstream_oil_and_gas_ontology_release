"""Trace the archived definition evidence to process dispositions without republishing its text."""

from collections import Counter
import csv
from hashlib import sha256
from io import BytesIO, StringIO
import json
from pathlib import Path
import runpy

from openpyxl import load_workbook
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
MIGRATION = PROJECT / "migration"
LEDGER = MIGRATION / "definition-authoring-files.csv"
ARCHIVE = runpy.run_path(str(HERE.parent / "B78-core-structure-regression/trace_predecessor_identity.py"))
FILE_MAP = runpy.run_path(str(HERE.parent / "B66-release-file-map/build_files_map.py"))
BUILD = "business_architecture/ontology/build"
OUTPUTS = (
    "step3b-adoptions.json",
    "step3b-definition-review.csv",
    "step3b-web-input.json",
    "step3b-web-validations-manual.json",
    "step3b-web-validations.json",
    "step3c-authored-definitions.json",
    "step3c-definition-authoring-workbook.xlsx",
)
PATHS = {f"{BUILD}/output/{name}" for name in OUTPUTS} | {
    f"{BUILD}/step3b-definition-triangulation.py", f"{BUILD}/step3b-merge-validations.py",
}


def frozen(path):
    return ARCHIVE["committed_blob"](ARCHIVE["REPO"], ARCHIVE["BASELINE"], path)


def read_json(name):
    return json.loads(frozen(f"{BUILD}/output/{name}"))


def unique_rows(rows):
    indexed = {row["slug"]: row for row in rows}
    assert len(rows) == len(indexed) and all(indexed)
    return indexed


def test_every_original_file_has_a_receipt_and_proposed_disposition():
    with (HERE / "definition-history.csv").open(newline="", encoding="utf-8") as stream:
        receipts = list(csv.DictReader(stream))
    assert {row["path"] for row in receipts} == PATHS and len(receipts) == len(PATHS)
    for row in receipts:
        data = frozen(row["path"])
        assert len(data) == int(row["bytes"])
        assert sha256(data).hexdigest() == row["sha256"]

    ledger = FILE_MAP["collect"]([LEDGER])
    assert {row["path"] for row in ledger} == PATHS and len(ledger) == len(PATHS)
    for row in ledger:
        assert (row["disposition"], row["kind"]) == ("superseded", "excluded")
        assert row["basis"] == "DSBP-DEC-0277 (exclusion awaits owner approval)"
    resolved, missing, findings = FILE_MAP["audit"](ledger, PATHS, FILE_MAP["REPO"])
    assert not missing and not findings and resolved == ledger


def test_definition_evidence_joins_through_the_curated_identity():
    slugs = unique_rows(read_json("step2-identity-map.json"))
    with (MIGRATION / "core-process-map.csv").open(newline="", encoding="utf-8") as stream:
        dispositions = {row["baseline_iri"] for row in csv.DictReader(stream)}
    review_text = frozen(f"{BUILD}/output/step3b-definition-review.csv").decode()
    review = unique_rows(list(csv.DictReader(StringIO(review_text))))
    assert len(review) == 503
    assert Counter(row["Decision"] for row in review.values()) == {
        "REVIEW LINK": 290, "NO SOURCE": 124, "NO CANDIDATE": 78, "REJECTED": 10, "ADOPTED": 1,
    }
    requested = unique_rows(read_json("step3b-web-input.json"))
    automated = read_json("step3b-web-validations.json")
    manual = read_json("step3b-web-validations-manual.json")
    assert set(requested) == {slug for slug, row in review.items() if row["triage"] == "STRONG"}
    assert (len(requested), len(automated), len(manual), len(automated.keys() & manual.keys())) == (131, 111, 11, 10)
    assert automated.keys() | manual.keys() <= requested.keys()
    rejected = {slug for slug, row in manual.items() if row.get("verdict") == "reject"}
    assert len(rejected) == 5 and all(review[slug]["Decision"] == "REJECTED" for slug in rejected)

    authored = unique_rows(read_json("step3c-authored-definitions.json"))
    assert len(authored) == 14 and all(row["status"] == "approved" for row in authored.values())
    book = load_workbook(BytesIO(frozen(f"{BUILD}/output/step3c-definition-authoring-workbook.xlsx")),
                         read_only=True, data_only=True)
    try:
        header, *rows = book["Review & authoring"].values
        entries = unique_rows([dict(zip(header, row)) for row in rows if row[0]])
    finally:
        book.close()
    assert Counter(row["status"] for row in entries.values()) == {"approved": 503, "pending": 17, "blocked": 1, "retired": 1}
    adoption = read_json("step3b-adoptions.json")
    assert adoption.keys() == {slug for slug, row in review.items() if row["Decision"] == "ADOPTED"}
    [selected] = adoption
    assert entries[selected]["status"] == "approved"
    assert entries[selected]["definition"] == adoption[selected]["definition"]
    historical = Graph().parse(data=frozen(f"{BUILD}/output/step3-taxonomy.ttl"), format="turtle")
    subject = URIRef(slugs[selected]["uri"])
    assert historical.value(subject, SKOS.definition) == Literal(adoption[selected]["definition"], lang="en")
    workbook_title = Literal("Step 3c definition workbook, approved row", lang="en")
    assert any((source, DCTERMS.title, workbook_title) in historical
               for source in historical.objects(subject, DCTERMS.source))
    all_slugs = review.keys() | requested.keys() | automated.keys() | manual.keys() | authored.keys() | entries.keys()
    assert {slugs[slug]["uri"] for slug in all_slugs} <= dispositions
