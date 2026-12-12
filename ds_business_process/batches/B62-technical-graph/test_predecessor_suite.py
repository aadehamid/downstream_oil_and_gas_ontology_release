"""Verify the technical graph migration against the frozen example and test roster."""

import ast
import csv
from hashlib import sha256
import json
from pathlib import Path
import runpy

import pytest
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SH, SKOS

from ds_business_process.validation.dsbp_checks import evidence, read_map

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
TOOLS = runpy.run_path(str(HERE.parent / "B66-release-file-map/build_files_map.py"))
OLD = Namespace("https://w3id.org/mpc/ontology/modules/technical-graph/")
DS = Namespace("https://w3id.org/ds-bp/ontology/")
MODULE = "business_architecture/ontology/technical-graph"
EXAMPLE = f"{MODULE}/example/example-graph.ttl"
TESTS = f"{MODULE}/test_technical_graph.py"
PUBLISHED = "business_architecture/ontology/releases/technical-graph/1.1.0/technical-graph.ttl"
SHAPES = PROJECT / "ontology/technical-graph/technical-graph-shapes.ttl"
VOCAB = PROJECT / "ontology/technical-graph/technical-graph.ttl"
TERM_MAP = PROJECT / "migration/technical-graph-term-map.csv"


def frozen(path):
    return TOOLS["committed_blob"](TOOLS["REPO"], TOOLS["BASELINE"], path)


def verify_test_map(source, rows):
    expected = {f"{group.name}.{method.name}" for group in ast.parse(source).body
                if isinstance(group, ast.ClassDef)
                for method in group.body if isinstance(method, ast.FunctionDef) and method.name.startswith("test_")}
    if len(rows) != len(expected) or {row["predecessor"] for row in rows} != expected:
        raise ValueError("The crosswalk must cover every frozen test exactly once.")
    terms = {row["baseline_iri"].removeprefix(str(OLD)): row for row in read_map(TERM_MAP)}
    for row in rows:
        disposition, target = row["disposition"], row["evidence"]
        if disposition == "current":
            filename, separator, test = target.partition("::")
            path = HERE / filename
            if not separator or path.parent != HERE or not path.is_file():
                raise ValueError(f"Unknown successor test: {target}")
            functions = ast.parse(path.read_bytes()).body
            if not any(isinstance(fn, ast.FunctionDef) and fn.name == test for fn in functions):
                raise ValueError(f"Unknown successor test: {target}")
        elif disposition == "deployment":
            if target not in terms or terms[target]["status"] != "excluded":
                raise ValueError(f"Expected a documented deployment-specific term: {target}")
        elif disposition != "frozen" or target not in {TESTS, EXAMPLE}:
            raise ValueError(f"Unknown historical disposition: {target}")
        if not row["reason"].strip():
            raise ValueError(f"Missing migration rationale: {row['predecessor']}")


@pytest.fixture(scope="module")
def crosswalk():
    with (HERE / "predecessor-tests.csv").open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        assert reader.fieldnames == ["predecessor", "disposition", "evidence", "reason"]
        return list(reader)


def test_crosswalk_covers_every_frozen_test(crosswalk):
    verify_test_map(frozen(TESTS), crosswalk)
    with pytest.raises(ValueError, match="every frozen test exactly once"):
        verify_test_map(frozen(TESTS), [*crosswalk[1:], crosswalk[-1]])
    sample = next(i for i, row in enumerate(crosswalk) if row["disposition"] == "current")
    broken = list(crosswalk)
    broken[sample] = dict(broken[sample], evidence="test_measure_lineage.py::test_unrecorded")
    with pytest.raises(ValueError, match="Unknown successor test"):
        verify_test_map(frozen(TESTS), broken)


def test_frozen_example_identity_and_inventory():
    TOOLS["verify_commit"](TOOLS["REPO"], TOOLS["BASELINE"])
    source = frozen(EXAMPLE)
    for path, contents in ((EXAMPLE, source), (TESTS, frozen(TESTS))):
        assert f"| `{path}` | `{sha256(contents).hexdigest()}` |" in (HERE / "README.md").read_text(encoding="utf-8")
    graph = Graph().parse(data=source, format="turtle")
    assert len(graph) == 422
    assert len(set(graph.subjects(RDF.type, OLD.Table))) == 21
    assert len(set(graph.subjects(RDF.type, OLD.QualityCheck))) == 7
    raw = Graph().parse(data=frozen(PUBLISHED), format="turtle")
    used = {iri for iri in set(graph.predicates()) | set(graph.objects(None, RDF.type))
            if isinstance(iri, URIRef) and str(iri).startswith(str(OLD))}
    assert used <= set(raw.subjects())


def test_predecessor_example_and_test_dispositions():
    rows = TOOLS["collect"](sorted((PROJECT / "migration").glob("*-files.csv")))
    paths = {EXAMPLE: HERE / "README.md", TESTS: Path(__file__)}
    selected = [row for row in rows if row["path"] in paths]
    assert len(selected) == len(paths)
    for row in selected:
        target = paths[row["path"]].relative_to(TOOLS["REPO"]).as_posix()
        assert (row["disposition"], row["kind"], row["target_path"]) == ("superseded", "excluded", target)
        assert "DSBP-DEC-0274 (file exclusion awaits owner approval)" in row["basis"]
    _, missing, findings = TOOLS["audit"](selected, set(paths), TOOLS["REPO"].resolve())
    assert not missing and not findings


def test_current_vocabulary_invariants():
    graph = Graph().parse(VOCAB)
    baseline = Graph().parse(data=frozen(PUBLISHED), format="turtle")
    requires = json.loads(VOCAB.with_name("manifest.json").read_bytes())["requires"]
    records = graph + Graph()
    for dependency in requires.values():
        records.parse(PROJECT.parent / dependency["path"])
    assert not evidence(baseline, graph, read_map(TERM_MAP), OLD, records)
    owned = set(graph.subjects(SKOS.definition, None))
    assert owned
    for term in owned:
        labels = set(graph.objects(term, SKOS.prefLabel)) | set(graph.objects(term, RDFS.label))
        assert any(isinstance(label, Literal) and label.language == "en" and str(label).strip() for label in labels), term
        assert any(graph.objects(term, DCTERMS.source)), term
    properties = set(graph.subjects(RDF.type, OWL.ObjectProperty)) | set(graph.subjects(RDF.type, OWL.DatatypeProperty))
    assert not {term for term in properties if any(word in str(term).lower() for word in ("owner", "accountab"))}
    schemes = set(graph.subjects(RDF.type, SKOS.ConceptScheme))
    assert schemes and all("layer" not in str(scheme).lower() for scheme in schemes)
    for scheme in schemes:
        expected = set(graph.subjects(SKOS.inScheme, scheme))
        assert expected and expected == set(graph.objects(scheme, SKOS.hasTopConcept))
        assert expected == set(graph.subjects(SKOS.topConceptOf, scheme))
        assert all(len(set(graph.objects(term, SKOS.prefLabel))) == 1 for term in expected)
    assert {(DS.Job, RDFS.subClassOf, DS.Builder), (DS.Pipeline, RDFS.subClassOf, DS.Builder),
            (DS.Builder, RDFS.subClassOf, DS.TechnicalObject)} <= set(graph)
    shapes = Graph().parse(SHAPES)
    for predicate in (DS.builtBy, DCTERMS.replaces, DS.implements, DS.standsFor, DS.checks, DS.checkResult):
        assert any((shape, SH.minCount, None) in shapes or (shape, SH.maxCount, None) in shapes
                   for shape in shapes.subjects(SH.path, predicate)), predicate
    assert all("'" not in str(message) for message in shapes.objects(None, SH.message))
