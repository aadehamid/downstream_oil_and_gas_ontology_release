"""Verify source scope and metadata for the feedstock branch."""

import csv
import hashlib
import importlib.util
from pathlib import Path
import subprocess
import sys

import pytest
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, RDF, SKOS, XSD

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
DS = Namespace("https://w3id.org/ds-bp/ontology/")

SNAPSHOT_FILES = {
    "--out": PROJECT / "ontology/core/core.ttl",
    "--map-out": PROJECT / "migration/core-process-map.csv",
    "--approved-out": PROJECT / "migration/core-approved.txt",
    "--term-map-out": PROJECT / "migration/core-term-map.csv",
    "--source-map-out": PROJECT / "migration/core-source-map.csv",
    "--fact-map-out": PROJECT / "migration/core-fact-map.csv",
    "--removals-out": PROJECT / "migration/core-removals.txt",
}


@pytest.fixture(scope="module")
def fixture_paths(tmp_path_factory):
    directory = tmp_path_factory.mktemp("b91")
    paths = {flag: directory / file.name for flag, file in SNAPSHOT_FILES.items()}
    arguments = [value for flag, path in paths.items() for value in (flag, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *arguments], check=True)
    return paths


def test_the_feedstock_snapshot_is_what_the_script_writes(fixture_paths):
    paths = fixture_paths
    # Snapshot recorded at 7f417b4, before later Core changes.
    expected = {
        "core.ttl": "1b3ef848af5cef11d4e4db3fc4f8ad0a793497cdc1adbad77aa68a6f2ad07681",
        "core-process-map.csv": "e9d1e04448807aa15c21987164606b5c63b63e02bd2ee474ead13e04f4a25ac8",
        "core-approved.txt": "232a9a3bb86cd148791ddb6d98bc4728bc701a6ab61ea3ccd14fee890ad25148",
        "core-term-map.csv": "2348870649aea4c4208097ba757bc750d3729e5b7007d3daee6592a4a9aa2a91",
        "core-source-map.csv": "9419f2b14258f38b1115eba52676b2c675487e73b4137f62b848d1506a598fe1",
        "core-fact-map.csv": "525a413be1ee59c1e69c0c6bf5c23ae66ea9eaa6afed090686764ba4d781dbc3",
        "core-removals.txt": "05f7df059e6bee94fd0c9e381dfb60f4ea917d075a216b60bb770c8aa70311f4",
    }
    assert {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in paths.values()} == expected


def test_primary_evidence_supports_feedstock_planning_without_product_terminal_guidance(fixture_paths):
    with (HERE / "sources.csv").open(newline="", encoding="utf-8") as stream:
        sources = {row["key"]: row for row in csv.DictReader(stream)}
    graph = Graph().parse(fixture_paths["--out"])
    expected = {
        "imo-green-voyage-oil-terminal-call": ("DSBP-P-000373",),
        "src-berth-regulations-2021": ("DSBP-P-000373",),
        "valero-2022-feedstock-supply": ("DSBP-P-000374",),
        "par-pacific-2021-refining": ("DSBP-P-000374",),
        "vertex-equilon-2022-crude-supply": ("DSBP-P-000374",),
    }
    assert set(sources) == set(expected)
    expected_links = {
        "DSBP-P-000373": set(),
        "DSBP-P-000374": {URIRef("https://www.sciencedirect.com/science/article/pii/S2214716021000129")},
        "DSBP-P-000376": {
            URIRef("https://www.eia.gov/survey/form/eia_810/instructions.pdf"),
            URIRef("https://www.api.org/-/media/files/publications/2025-catalog/03_measurement_2025.pdf"),
        },
    }
    for key, processes in expected.items():
        row = sources[key]
        source = URIRef(row["url"])
        for process in processes:
            expected_links[process].add(source)
        assert (source, RDF.type, DCTERMS.BibliographicResource) in graph
        for field, predicate in (
            ("title", DCTERMS.title), ("publisher", DCTERMS.publisher),
            ("version", DCTERMS.hasVersion),
        ):
            assert graph.value(source, predicate, any=False) == Literal(row[field], lang="en")
        assert graph.value(source, DS.accessDate, any=False) == Literal(row["access_date"], datatype=XSD.date)
        date_type = XSD.date if len(row["issued"]) == 10 else XSD.gYearMonth
        issued = Literal(row["issued"], datatype=date_type) if row["issued"] else None
        assert graph.value(source, DCTERMS.issued, any=False) == issued
    for ident, links in expected_links.items():
        assert set(graph.objects(DS[f"process/{ident}"], DCTERMS.source)) == links


def test_core_changes_only_the_recorded_feedstock_evidence(tmp_path, fixture_paths):
    previous = HERE.parent / "B90-plant-dispatch" / "build_candidate.py"
    paths = {flag: tmp_path / file.name for flag, file in SNAPSHOT_FILES.items()}
    arguments = [value for flag, path in paths.items() for value in (flag, str(path))]
    subprocess.run([sys.executable, str(previous), *arguments], check=True)
    old = Graph().parse(paths["--out"])
    new = Graph().parse(fixture_paths["--out"])
    with (HERE / "sources.csv").open(newline="", encoding="utf-8") as stream:
        sources = {URIRef(row["url"]) for row in csv.DictReader(stream)}

    removed_text = " EI HM 32 daily stock-control practice context."
    inventory = DS["process/DSBP-P-000376"]
    original = old.value(inventory, SKOS.editorialNote, any=False)
    assert removed_text in str(original)
    assert new.value(inventory, SKOS.editorialNote, any=False) == Literal(
        str(original).replace(removed_text, ""), lang="en",
    )
    note = Literal("B91 corrects source scope under the evidence policy in DSBP-DEC-0002.", lang="en")
    for notation in ("DSBP-P-000373", "DSBP-P-000374", "DSBP-P-000376"):
        process = DS[f"process/{notation}"]
        assert (process, SKOS.changeNote, note) in new
        new.remove((process, SKOS.changeNote, note))
        if notation != "DSBP-P-000373":
            scoped = Literal(
                "B91 narrows public evidence to physical purchasing and stock reporting under DSBP-DEC-0218.",
                lang="en",
            )
            assert (process, SKOS.changeNote, scoped) in new
            new.remove((process, SKOS.changeNote, scoped))
        for graph in (old, new):
            graph.remove((process, DCTERMS.source, None))
    for graph in (old, new):
        graph.remove((inventory, SKOS.editorialNote, None))
    for source in sources:
        assert not (source, None, None) in old
        new.remove((source, None, None))
    assert isomorphic(old, new)


@pytest.mark.parametrize(("updates", "row_note", "match"), [
    ([("old", "new"), ("old", "new")], "prior", "Duplicate parent trace"),
    ([("old", "new")], "altered", "Preceding parent trace differs"),
    ([("unmapped", "new")], "prior", "Parent traces have no preceding row"),
])
def test_parent_trace_refuses_wrong_predecessor_records(tmp_path, monkeypatch, updates, row_note, match):
    spec = importlib.util.spec_from_file_location("feedstock_sources_builder", HERE / "build_candidate.py")
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    monkeypatch.setattr(builder, "HERE", tmp_path)
    with (tmp_path / "parent-trace-notes.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(("baseline_iri", "new_iri", "before", "after"))
        writer.writerows((old, new, "prior", "updated") for old, new in updates)
    with pytest.raises(ValueError, match=match):
        builder.apply_parent_trace_notes([{"baseline_iri": "old", "new_iri": "new", "note": row_note}])
