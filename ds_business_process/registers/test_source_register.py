"""Tests for the combined source register, written before it (validation first, DSBP-DEC-0011).

* `sources.csv` and `sources.md` are what `build_source_register.py` writes from the lists it reads, byte for byte,
  so the register cannot drift from them.
* Every source the working release (the core and its modules) cites (`dcterms:source`) has a row, and each row's count of what cites it is right.
* Each key and each address is on one row only.
* A source to confirm or replace is flagged: 1.2's partial, unverified, not-found and paywalled sources, APQC's
  framework (a crosswalk only), and the source author's answers 1.2 cites.
* Every row of the survey register's two tables and batch source lists is read. B93 corrects three B91 records.
* The build refuses a cited source that no list holds, an address on two rows, and a survey row it cannot read.
* A surveyed standard that a batch's list also holds keeps its survey row, with its address on the batch's row
  (ISO 14224, batch B37, DSBP-DEC-0112), but only under a key named in `HANDOVER`; a batch key not named there that
  takes a survey row's address is refused as an address on two rows.
"""
from __future__ import annotations

import csv
import importlib.util
from collections import Counter
from pathlib import Path

import pytest
import rdflib
from rdflib.namespace import DCTERMS, OWL, RDF, SKOS

HERE = Path(__file__).resolve().parent

_spec = importlib.util.spec_from_file_location("build_source_register", HERE / "build_source_register.py")
reg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(reg)


@pytest.fixture(scope="module")
def core():
    """The working release: the core and every module after it (batch B29)."""
    return reg.working_release()


@pytest.fixture(scope="module")
def rows(core):
    return reg.build_rows(core)


def test_files_are_what_the_script_writes(rows):
    csv_text, md_text = reg.render(rows)
    assert reg.OUT_CSV.read_text(encoding="utf-8") == csv_text, "sources.csv is stale: run build_source_register.py"
    assert reg.OUT_MD.read_text(encoding="utf-8") == md_text, "sources.md is stale: run build_source_register.py"

    expected_log = reg.render_csv([row for row in rows if row["cited_by"] != "0"])
    assert reg.OUT_LOG.read_bytes() == expected_log.encode("utf-8"), "source-log.csv is stale"



def test_historical_source_lookup_uses_the_mapped_addresses(tmp_path, monkeypatch):
    source_map = tmp_path / "source-map.csv"
    old = "https://example.org/earlier/source-one"
    successor = "https://example.org/current/revised-source"
    header = "baseline_iri,new_iri,status,note\n"
    source_map.write_text(header + f"{old},{successor},retained,test\n", encoding="utf-8")
    monkeypatch.setattr(reg, "SOURCE_MAP", source_map)
    assert reg._historical_addresses() == {"source-one": (old, successor)}
    source_map.write_text(
        header + f"{old},{successor},retained,test\nhttps://example.org/other/source-one,,excluded,test\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="identify each source once"):
        reg._historical_addresses()


def test_core_source_trace_has_every_process_edge_and_preserves_evidence_status(rows):
    graph = rdflib.Graph().parse(reg.CORE)
    scheme, = graph.subjects(RDF.type, OWL.Ontology)
    expected = {
        (str(graph.value(process, SKOS.notation, any=False)), relation, str(target))
        for process in graph.subjects(SKOS.inScheme, scheme)
        for predicate, relation in ((DCTERMS.source, "source"), (DCTERMS.references, "comparison"))
        for target in graph.objects(process, predicate)
    }
    trace = reg.render_core_trace(graph, rows)
    assert reg.OUT_TRACE.read_text(encoding="utf-8") == trace
    records = list(csv.DictReader(trace.splitlines()))
    assert {(r["process_id"], r["relation"], r["target"]) for r in records} == expected
    assert len(records) == len(expected)
    by_key = {row["key"]: row for row in rows}
    for record in records:
        if record["relation"] == "source":
            source = by_key[record["source_key"]]
            assert record["target"] in {source["address"], *source["also_cited_as"].split()}
            assert (record["source_status"], record["source_flag"]) == (source["status"], source["flag"])
    assert any(r["relation"] == "source" and r["source_status"] == "crosswalk only" for r in records)
    assert any(r["relation"] == "comparison" and not r["source_key"] for r in records)


def test_every_cited_source_has_a_row_with_the_right_count(core, rows):
    cited = Counter()
    for s, o in set(core.subject_objects(DCTERMS.source)):
        cited[str(o)] += 1
    by_address = {}
    for r in rows:
        for a in [r["address"], *filter(None, r["also_cited_as"].split(" "))]:
            by_address[a] = r
    missing = sorted(set(cited) - set(by_address))
    assert not missing, f"cited but in no list: {missing}"
    for r in rows:
        n = sum(cited[a] for a in [r["address"], *filter(None, r["also_cited_as"].split(" "))])
        assert int(r["cited_by"]) == n, r["key"]


def test_keys_and_addresses_are_unique(rows):
    keys = Counter(r["key"] for r in rows)
    assert not [k for k, n in keys.items() if n > 1]
    addresses = Counter(a for r in rows for a in [r["address"], *filter(None, r["also_cited_as"].split(" "))] if a)
    assert not [a for a, n in addresses.items() if n > 1]


def test_sources_to_confirm_or_replace_are_flagged(rows):
    for r in rows:
        unfit = r["status"] in {"partial", "unverified", "not-found", "verified-paywalled", "crosswalk only",
                                "author's answer"}
        assert bool(r["flag"]) == unfit, r["key"]
    flagged = Counter(r["status"] for r in rows if r["flag"])
    # Batch B22 (DSBP-DEC-0093) removed the scoped sequences, the only records citing the 2 author's answers.
    assert flagged == Counter({"partial": 9, "unverified": 7, "verified-paywalled": 4, "not-found": 2,
                               "crosswalk only": 1})


# Preserve the surveyed entries when the generator is rerun after an accidental deletion.
# Additions can pass this guard. Review a removal before updating the expected keys.
REQUIRED_SURVEY_KEYS = {
    "module-assets-and-maintenance",
    "module-data-products",
    "module-finance-and-trading",
    "module-information-objects-and-logical-model",
    "module-leads-from-the-ontology-pipeline",
    "module-market-data",
    "module-measures-and-kpis",
    "module-organization-roles-and-raci",
    "module-processes",
    "module-supply-chain-and-logistics",
    "survey-apqc-financial-management-definitions",
    "survey-apqc-pcf-downstream-petroleum",
    "survey-bitol-open-data-product-standard",
    "survey-em-kpi",
    "survey-fibo",
    "survey-foaf-vocabulary-specification",
    "survey-gs1-epcis-2-0-and-core-business",
    "survey-holy-hydrogen-ontology",
    "survey-iof-core",
    "survey-iof-maintenance",
    "survey-iof-production-planning-the-production",
    "survey-iof-supply-chain",
    "survey-iso-14224-2016",
    "survey-iso-22400-1-2014",
    "survey-iso-22400-2-2014",
    "survey-kpionto",
    "survey-o-net-soc-taxonomy-and-o-net-database",
    "survey-omg-data-product-ontology",
    "survey-open-data-product-specification",
    "survey-open-energy-ontology",
    "survey-osdu-data-definitions-reference-value",
    "survey-osdu-ontology",
    "survey-osdu-reference-data-as-microsoft-s",
    "survey-petroleum-abstracts-exploration",
    "survey-posc-caesar-reference-data-libraries",
    "survey-qudt",
    "survey-w3c-organization-ontology",
    "survey-w3c-owl-2-rdf-prov-o-dcat-3-owl-time",
    "survey-w3c-skos-reference",
}


def test_every_list_row_is_read(rows):
    text = reg.SURVEY.read_text(encoding="utf-8")
    expected_survey_rows = 0
    for heading, width in (("Survey of public ontologies and code lists", 6), ("Standards by module", 3)):
        section = text.split(f"## {heading}", 1)[1].split("\n## ", 1)[0]
        table = [ln for ln in section.splitlines() if ln.lstrip().startswith("|") or " | " in ln]
        document_rows = len(table) - 2
        assert len(reg._table(text, heading, table[0][:12], width)) == document_rows
        expected_survey_rows += document_rows
    listed = Counter(r["listed_in"] for r in rows)
    assert listed["foundations/survey-register.md"] == expected_survey_rows
    actual_survey_keys = {row["key"] for row in rows if row["listed_in"] == "foundations/survey-register.md"}
    assert REQUIRED_SURVEY_KEYS <= actual_survey_keys, REQUIRED_SURVEY_KEYS - actual_survey_keys
    for path in reg.BATCHES.glob("*/sources.csv"):
        with path.open(newline="", encoding="utf-8") as fh:
            entries = list(csv.DictReader(fh))
        location = f"batches/{path.parent.name}/sources.csv"
        if location == "batches/B46-transport-lanes/sources.csv":
            shared, = (entry for entry in entries if entry["key"] == "ecfr-33-154-100")
            canonical, = (entry for entry in rows if entry["key"] == shared["key"])
            assert canonical["listed_in"] == "batches/B42-logistics-operations/sources.csv"
            assert canonical["address"] == shared["url"] and canonical["version"] == shared["version"]
            assert canonical["access_date"] == shared["access_date"]
            entries.remove(shared)
        for original_path, _, corrected_keys in reg.SOURCE_CORRECTIONS:
            if location == original_path:
                entries = [entry for entry in entries if entry["key"] not in corrected_keys]
        assert listed[location] == len(entries)
    with reg.B6.open(newline="", encoding="utf-8") as fh:
        assert listed["batches/B6-sources/register.csv"] == len(list(csv.DictReader(fh)))


def test_feedstock_filing_corrections_keep_current_and_original_provenance(rows):
    path = reg.ROOT / reg.FEEDSTOCK_ORIGINAL
    with path.open(newline="", encoding="utf-8") as stream:
        originals = {row["key"]: row for row in csv.DictReader(stream)}
    expected = {"valero-2022-feedstock-supply": ("valero-2022-feedstock-supply", "2023-02-23"),
                "par-pacific-2021-refining": ("par-pacific-2021-refining", "2022-02-25"),
                "vertex-equilon-2022-crude-supply": ("vertex-shell-2022-crude-feedstock-supply", "2022-04-26")}
    for old_key, (new_key, date) in expected.items():
        original = originals[old_key]
        canonical, = (row for row in rows if row["address"] == original["url"])
        assert canonical["key"] == new_key
        assert canonical["listed_in"] == reg.FEEDSTOCK_CORRECTION
        assert canonical["issued"] == date and original["issued"] != date
        assert canonical["note"] == f"Corrects {old_key} in {reg.FEEDSTOCK_ORIGINAL}."


def test_feedstock_correction_cannot_take_over_a_different_source(tmp_path, monkeypatch):
    batches = tmp_path / "batches"
    for relative in (reg.FEEDSTOCK_ORIGINAL, reg.FEEDSTOCK_CORRECTION):
        target = tmp_path / relative
        target.parent.mkdir(parents=True)
        target.write_bytes((reg.ROOT / relative).read_bytes())
    path = tmp_path / reg.FEEDSTOCK_CORRECTION
    content = path.read_text(encoding="utf-8")
    path.write_text(content.replace("/ex10-12.htm", "/ex10-13.htm"), encoding="utf-8")
    monkeypatch.setattr(reg, "BATCHES", batches)
    monkeypatch.setattr(reg, "SOURCE_CORRECTIONS", (
        (reg.FEEDSTOCK_ORIGINAL, reg.FEEDSTOCK_CORRECTION, reg.FEEDSTOCK_CORRECTED_KEYS),
    ))
    with pytest.raises(ValueError, match="must match the original source address in batches/B91-"):
        reg._batch_rows()


def test_a_cited_source_in_no_list_is_refused(core):
    g = rdflib.Graph()
    for t in core:
        g.add(t)
    g.add((rdflib.URIRef("https://example.org/p"), DCTERMS.source, rdflib.URIRef("https://example.org/unlisted")))
    with pytest.raises(ValueError, match="unlisted"):
        reg.build_rows(g)


def test_an_address_on_two_rows_is_refused(core, tmp_path, monkeypatch):
    batch = tmp_path / "batches" / "BX"
    batch.mkdir(parents=True)
    for path in reg.BATCHES.glob("*/sources.csv"):
        (tmp_path / "batches" / path.parent.name).mkdir(exist_ok=True)
        (tmp_path / "batches" / path.parent.name / "sources.csv").write_bytes(path.read_bytes())
    with reg.B6.open(newline="", encoding="utf-8") as fh:
        url = next(csv.DictReader(fh))["url"]
    (batch / "sources.csv").write_text("key,url,title,publisher,version,issued,access_date,tier,kind\n"
                                       f"dup,{url},T,P,1,,2026-11-29,1,web page\n", encoding="utf-8")
    monkeypatch.setattr(reg, "BATCHES", tmp_path / "batches")
    with pytest.raises(ValueError, match="on two rows"):
        reg.build_rows(core)


def test_a_surveyed_standard_a_batch_cites_keeps_its_row_with_its_address_on_the_batch_row(rows):
    by_key = {r["key"]: r for r in rows}
    survey, batch = by_key["survey-iso-14224-2016"], by_key["iso-14224-2016"]
    assert batch["address"] == "https://www.iso.org/standard/64076.html"
    assert batch["listed_in"] == "batches/B37-core-c2-processes/sources.csv"
    assert survey["address"] == "" and survey["cited_by"] == "0"
    assert survey["note"].endswith("Its address, https://www.iso.org/standard/64076.html, is on the row "
                                   "iso-14224-2016, which counts its citations.")


def test_dprod_survey_and_cited_artifact_have_distinct_addresses(rows):
    by_key = {row["key"]: row for row in rows}
    survey, artifact = by_key["survey-omg-data-product-ontology"], by_key["dprod-20260601"]
    assert survey["address"] == "https://www.omg.org/spec/DPROD/"
    assert artifact["address"] == "https://www.omg.org/spec/DPROD/20260601/dprod-ontology.ttl"
    assert "dprod-20260601" in survey["note"]
    assert int(artifact["cited_by"]) >= 1


def test_a_survey_address_a_batch_key_outside_the_handover_set_holds_is_refused(core, tmp_path, monkeypatch):
    for path in reg.BATCHES.glob("*/sources.csv"):
        (tmp_path / "batches" / path.parent.name).mkdir(parents=True, exist_ok=True)
        (tmp_path / "batches" / path.parent.name / "sources.csv").write_bytes(path.read_bytes())
    batch = tmp_path / "batches" / "BX"
    batch.mkdir()
    (batch / "sources.csv").write_text("key,url,title,publisher,version,issued,access_date,tier,kind\n"
                                       "relisted,https://www.iso.org/standard/64076.html,T,P,1,,2026-12-02,1,web page\n",
                                       encoding="utf-8")
    (tmp_path / "batches" / "B37-core-c2-processes" / "sources.csv").write_text(
        "key,url,title,publisher,version,issued,access_date,tier,kind\n", encoding="utf-8")
    monkeypatch.setattr(reg, "BATCHES", tmp_path / "batches")
    assert "relisted" not in reg.HANDOVER
    with pytest.raises(ValueError, match="on two rows"):
        reg.build_rows(core)


def test_a_survey_row_it_cannot_read_is_refused(core, tmp_path, monkeypatch):
    text = reg.SURVEY.read_text(encoding="utf-8")
    bad = tmp_path / "survey-register.md"
    for broken in ("|QUDT, ", " | QUDT, ", "QUDT, "):
        bad.write_text(text.replace("| QUDT, ", broken, 1), encoding="utf-8")
        monkeypatch.setattr(reg, "SURVEY", bad)
        with pytest.raises(ValueError, match="cannot read"):
            reg.build_rows(core)


def test_csv_columns():
    with reg.OUT_CSV.open(newline="", encoding="utf-8") as fh:
        assert csv.DictReader(fh).fieldnames == reg.COLUMNS
