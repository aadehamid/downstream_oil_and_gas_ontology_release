"""Check the disposition of the inherited data-product terms."""
from collections import Counter
from pathlib import Path
import csv

from rdflib import Graph, Literal, Namespace, RDF, URIRef
from rdflib.namespace import DCTERMS, OWL, RDFS, SKOS

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BASELINE = ROOT / "business_architecture/ontology/releases/data-product/1.2.0/data-product.ttl"
OLD = Namespace("https://w3id.org/mpc/ontology/modules/data-product/")


def test_baseline_terms_each_have_one_disposition():
    baseline = Graph().parse(BASELINE, format="turtle")
    terms = {
        str(subject) for subject in baseline.subjects(RDF.type, None)
        if isinstance(subject, URIRef) and str(subject).startswith(str(OLD))
    }
    with (HERE / "dispositions.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))

    assert len(terms) == 149
    assert Counter(row["baseline_iri"] for row in rows) == Counter(terms)
    assert Counter(row["disposition"] for row in rows) == {
        "company layer": 146,
        "standard successor": 1,
        "retire reference predicate": 2,
    }
    assert all(row["reason"] for row in rows)
    assert {
        (row["baseline_iri"], row["reference_successor"]) for row in rows if row["reference_successor"]
    } == {
        (str(OLD.DataProduct), "https://www.omg.org/spec/DPROD/DataProduct"),
        (str(OLD.consumedBy), "https://w3id.org/ds-bp/ontology/consumes"),
        (str(OLD.producedBy), "https://w3id.org/ds-bp/ontology/produces"),
    }


def test_data_product_cross_module_links_each_have_a_disposition():
    data_product = Graph().parse(BASELINE, format="turtle")
    value_stream = Graph().parse(
        ROOT / "business_architecture/ontology/releases/value-stream/1.2.0/value-stream.ttl",
        format="turtle",
    )
    legacy_base = "https://w3id.org/mpc/ontology/"
    target_prefixes = (
        legacy_base + "process/",
        legacy_base + "modules/core/",
        legacy_base + "modules/kpi/",
        legacy_base + "modules/system/",
    )
    value_stream_ns = Namespace(legacy_base + "modules/value-stream/")
    expected = {
        ("data-product", str(subject), str(predicate), str(obj))
        for subject, predicate, obj in data_product
        if isinstance(subject, URIRef) and str(subject).startswith(str(OLD))
        and isinstance(obj, URIRef) and str(obj).startswith(target_prefixes)
    } | {
        ("value-stream", str(subject), str(predicate), str(obj))
        for predicate in (value_stream_ns.produces, value_stream_ns.consumes)
        for subject, obj in value_stream.subject_objects(predicate)
        if isinstance(obj, URIRef) and str(obj).startswith(str(OLD))
    }
    with (HERE / "relationship-dispositions.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))

    assert Counter(link[0] for link in expected) == {"data-product": 40, "value-stream": 46}
    assert Counter(tuple(row[k] for k in ("baseline_module", "subject", "predicate", "object"))
                   for row in rows) == Counter(expected)
    assert all(row["disposition"] == "company layer" and row["reason"] for row in rows)


def test_companion_source_and_schema_references_are_reviewed():
    releases = ROOT / "business_architecture/ontology/releases"
    manifest_index = ROOT / "ds_business_process/registers/baseline-manifests.csv"
    with manifest_index.open(newline="", encoding="utf-8") as stream:
        packages = {Path(row["manifest"]).parent for row in csv.DictReader(stream)}
    baseline = Graph().parse(BASELINE)
    source_iris = {s for s in baseline.subjects(RDF.type, DCTERMS.BibliographicResource)
                   if str(s).startswith("https://w3id.org/mpc/ontology/source/")}
    expected = set()
    for package in packages:
        module = package.parent.name
        if module == "data-product":
            continue
        graph = Graph().parse(releases / package / f"{module}.ttl")
        for triple in graph:
            if module == "value-stream" and str(triple[1]).rsplit("/", 1)[-1] in {"produces", "consumes"}:
                continue
            if any(isinstance(term, URIRef) and (str(term).startswith(str(OLD)) or term in source_iris)
                   for term in triple):
                expected.add((module, *map(str, triple)))
    with (HERE / "companion-dispositions.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(expected) == 83
    assert Counter(tuple(row[column] for column in ("module", "subject", "predicate", "object"))
                   for row in rows) == Counter(expected)
    assert all(row["disposition"] and row["reason"] for row in rows)
    assert Counter(row["disposition"] for row in rows) == {
        "deployment layer": 2,
        "company layer": 1,
        "reference successor": 2,
        "verified dependency": 2,
        "dependency not carried forward": 2,
        "company evidence": 57,
        "retire legacy evidence association": 16,
        "predecessor package history": 1,
    }
    assert {
        row["subject"].rsplit("/", 1)[1]: row["disposition"]
        for row in rows
        if row["disposition"] in {"deployment layer", "company layer", "reference successor"}
    } == {
        "publishesMeasure": "deployment layer",
        "value-through-bound-view": "deployment layer",
        "anchoredIn": "company layer",
        "consumedBy": "reference successor",
        "producedBy": "reference successor",
    }


def schema_references():
    from rdflib.compare import to_canonical_graph

    releases = ROOT / "business_architecture/ontology/releases"
    manifest_index = ROOT / "ds_business_process/registers/baseline-manifests.csv"
    with manifest_index.open(newline="", encoding="utf-8") as stream:
        packages = {Path(row["manifest"]).parent for row in csv.DictReader(stream)}
    ontology = URIRef(str(OLD).rstrip("/"))
    references = set()
    for package in packages:
        path = releases / package / "shapes.ttl"
        if package.parent.name == "data-product" or not path.exists():
            continue
        graph = to_canonical_graph(Graph().parse(path))
        for triple in graph:
            if any(isinstance(term, URIRef) and (str(term).startswith(str(OLD)) or term == ontology)
                   for term in triple):
                references.add((path.relative_to(ROOT).as_posix(), *(term.n3() for term in triple)))

    graph = Graph().parse(BASELINE)
    references.update((BASELINE.relative_to(ROOT).as_posix(), ontology.n3(), DCTERMS.requires.n3(), target.n3())
                      for target in graph.objects(ontology, DCTERMS.requires))
    return references


def test_companion_shapes_and_outgoing_package_requirements_are_accounted_for():
    with (HERE / "schema-references.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    assert Counter((row["path"], row["subject"], row["predicate"], row["object"]) for row in rows) == Counter(
        schema_references()
    )
    assert all(row["review_action"].strip() for row in rows)


def test_profile_and_queries_keep_declarations_separate_from_run_records():
    from pyshacl import validate

    dprod = Namespace("https://www.omg.org/spec/DPROD/")
    dsbp = Namespace("https://w3id.org/ds-bp/ontology/")
    example = Namespace("https://example.org/data-product-fixture/")
    fixture = HERE / "fixtures" / "data-products.ttl"
    graph = Graph().parse(fixture)
    project = ROOT / "ds_business_process"
    module = project / "ontology/data-product"
    ontology = Graph().parse(module / "data-product.ttl")
    shapes = Graph().parse(module / "data-product-shapes.ttl")
    core = Graph().parse(project / "ontology/core/core.ttl")
    assert validate(graph + ontology + core, shacl_graph=shapes, inference="none")[0]
    value_stream_shapes = Graph().parse(project / "ontology/value-stream/value-stream-shapes.ttl")
    assert validate(graph, shacl_graph=value_stream_shapes, inference="none")[0]
    core_process = URIRef("https://w3id.org/ds-bp/ontology/process/DSBP-P-000217")
    direct_process = URIRef("https://w3id.org/ds-bp/ontology/process/DSBP-P-000840")
    assert core.value(direct_process, dsbp.taxonomyLevel) is not None
    assert core.value(direct_process, dsbp.conceptKind) is None

    def answers(name):
        source = (project / "regression" / "queries" / f"{name}.rq").read_text(encoding="utf-8")
        return {tuple(row) for row in (graph + core).query(source)}

    assert answers("q07a-process-data-products") == {
        (core_process, example.reviewProcess, example.owned, dsbp.produces),
        (direct_process, None, example.directlyOwned, dsbp.produces),
        (core_process, example.reviewProcess, example.consumerOnly, dsbp.consumes),
    }
    ownerless = {(example.consumerOnly,), (example.unowned,), (example.runOnly,)}
    assert answers("q07b-no-owning-process") == ownerless
    capability = URIRef("https://w3id.org/ds-bp/ontology/process/DSBP-P-000109")
    assert (capability, dsbp.conceptKind, dsbp["concept-kind/capability"]) in core
    graph.add((capability, dsbp.produces, example.unowned))
    assert (capability, None, example.unowned, dsbp.produces) in answers("q07a-process-data-products")
    assert answers("q07b-no-owning-process") == ownerless - {(example.unowned,)}
    assert validate(graph + core + ontology, shacl_graph=shapes, inference="none")[0]
    graph.remove((capability, dsbp.produces, example.unowned))
    graph.add((example.untypedProducer, dsbp.produces, example.runOnly))
    assert answers("q07b-no-owning-process") == ownerless
    anchor = next(subject for subject in core.subjects(
        dsbp.conceptKind, dsbp["concept-kind/structural-anchor"]
    ) if core.value(subject, dsbp.taxonomyLevel) is not None)
    graph.add((anchor, dsbp.produces, example.runOnly))
    graph.add((example.reviewProcess, dsbp.realizes, anchor))
    graph.add((example.reviewProcess, dsbp.realizes, URIRef("https://w3id.org/ds-bp/ontology/process/DSBP-P-999999")))
    placed = answers("q07a-process-data-products")
    assert {process for process, step, _, _ in placed if step == example.reviewProcess} == {core_process}
    assert (anchor, None, example.runOnly, dsbp.produces) not in answers("q07a-process-data-products")
    assert answers("q07b-no-owning-process") == ownerless
    graph.add((example.reviewProcess, dsbp.produces, example.runOnly))
    assert answers("q07b-no-owning-process") == ownerless - {(example.runOnly,)}

    graph.add((example.unmappedStep, RDF.type, dsbp.ValueStreamProcess))
    graph.add((example.unmappedStep, dsbp.produces, example.unowned))
    graph.add((example.unmappedStep, dsbp.realizes, anchor))
    graph.add((direct_process, RDF.type, dsbp.ValueStreamProcess))
    assert (None, example.unmappedStep, example.unowned, dsbp.produces) in answers("q07a-process-data-products")
    assert (None, direct_process, example.directlyOwned, dsbp.produces) not in answers("q07a-process-data-products")
    assert (example.unowned,) not in answers("q07b-no-owning-process")
    graph.add((direct_process, OWL.deprecated, Literal(True)))
    graph.add((example.unmappedStep, OWL.deprecated, Literal(True)))
    assert (direct_process, None, example.directlyOwned, dsbp.produces) not in answers("q07a-process-data-products")
    assert (example.directlyOwned,) in answers("q07b-no-owning-process")
    assert (example.unowned,) in answers("q07b-no-owning-process")

    assert answers("q59a-declared-input-status-domain") == {
        (example.owned, example.declaredInput, dprod.inputDataset, example.active, example.finance),
        (example.owned, example.declaredPort, dprod.inputPort, example.active, example.finance),
        (example.consumerOnly, example.declaredInput, dprod.inputDataset, None, None),
        (example.directlyOwned, None, None, None, None),
        (example.unowned, None, None, None, None),
        (example.runOnly, None, None, None, None),
    }


def test_profile_rejects_invalid_nodes_and_properties():
    from pyshacl import validate
    from rdflib import BNode

    dprod = Namespace("https://www.omg.org/spec/DPROD/")
    example = Namespace("https://example.org/data-product-fixture/")
    module = ROOT / "ds_business_process/ontology/data-product"
    ontology = Graph().parse(module / "data-product.ttl")
    shapes = Graph().parse(module / "data-product-shapes.ttl")
    core = Graph().parse(module.parent / "core/core.ttl")
    sh = Namespace("http://www.w3.org/ns/shacl#")
    for field in ("inputDataset", "inputPort", "outputDataset", "outputPort", "lifecycleStatus", "domain"):
        graph = Graph().parse(HERE / "fixtures" / "data-products.ttl")
        graph.set((example.owned, dprod[field], Literal("A literal where the profile expects an IRI.")))
        conforms, report, _ = validate(graph + ontology + core, shacl_graph=shapes, inference="none")
        assert not conforms, field
        assert any((result, sh.resultPath, dprod[field]) in report
                   for result in report.subjects(sh.focusNode, example.owned)), field

    graph = Graph().parse(HERE / "fixtures" / "data-products.ttl")
    for field in ("inputDataset", "inputPort", "outputDataset", "outputPort", "lifecycleStatus"):
        graph.set((example.owned, dprod[field], example.mistypedNode))
        conforms, report, _ = validate(graph + ontology + core, shacl_graph=shapes, inference="none")
        assert not conforms, field
        assert any((result, sh.resultPath, dprod[field]) in report
                   and report.value(result, sh.sourceConstraintComponent) == sh.ClassConstraintComponent
                   for result in report.subjects(sh.focusNode, example.owned)), field
        graph.remove((example.owned, dprod[field], example.mistypedNode))

    graph = Graph().parse(HERE / "fixtures" / "data-products.ttl")
    graph.add((BNode(), RDF.type, dprod.DataProduct))
    assert not validate(graph + ontology + core, shacl_graph=shapes, inference="none")[0]

    dsbp = Namespace("https://w3id.org/ds-bp/ontology/")
    direct_process = URIRef("https://w3id.org/ds-bp/ontology/process/DSBP-P-000840")
    for relation in (dsbp.produces, dsbp.consumes):
        graph = Graph().parse(HERE / "fixtures" / "data-products.ttl")
        graph.set((direct_process, relation, example.mistypedNode))
        conforms, report, _ = validate(graph + ontology + core, shacl_graph=shapes, inference="none")
        assert not conforms
        assert [(report.value(result, sh.focusNode), report.value(result, sh.resultPath),
                 report.value(result, sh.sourceConstraintComponent))
                for result in report.subjects(RDF.type, sh.ValidationResult)] == [
            (direct_process, relation, sh.ClassConstraintComponent),
        ]


def test_profile_rejects_anonymous_producers_and_consumers():
    from pyshacl import validate
    from rdflib import BNode

    dsbp = Namespace("https://w3id.org/ds-bp/ontology/")
    sh = Namespace("http://www.w3.org/ns/shacl#")
    module = ROOT / "ds_business_process/ontology/data-product"
    ontology = Graph().parse(module / "data-product.ttl")
    shapes = Graph().parse(module / "data-product-shapes.ttl")
    core = Graph().parse(module.parent / "core/core.ttl")
    product = URIRef("https://example.org/data-product-fixture/owned")
    for relation in (dsbp.produces, dsbp.consumes):
        graph = Graph().parse(HERE / "fixtures" / "data-products.ttl")
        anonymous = BNode()
        graph.add((anonymous, relation, product))
        conforms, report, _ = validate(graph + ontology + core, shacl_graph=shapes, inference="none")
        assert not conforms
        assert any(report.value(result, sh.focusNode) == anonymous and
                   report.value(result, sh.sourceConstraintComponent) == sh.NodeKindConstraintComponent
                   for result in report.subjects(RDF.type, sh.ValidationResult))


def test_process_product_link_shape_rejects_invalid_subjects_and_step_targets():
    from pyshacl import validate

    dsbp = Namespace("https://w3id.org/ds-bp/ontology/")
    process = Namespace("https://w3id.org/ds-bp/ontology/process/")
    example = Namespace("https://example.org/data-product-fixture/")
    sh = Namespace("http://www.w3.org/ns/shacl#")
    folder = ROOT / "ds_business_process/ontology"
    profile = Graph().parse(folder / "data-product/data-product.ttl")
    shapes = Graph().parse(folder / "data-product/data-product-shapes.ttl")
    core = Graph().parse(folder / "core/core.ttl")
    anchor = next(core.subjects(dsbp.conceptKind, dsbp["concept-kind/structural-anchor"]))
    retired = process["DSBP-P-000840"]
    missing = process["DSBP-P-999999"]
    fixture = Graph().parse(HERE / "fixtures" / "data-products.ttl")
    valid = profile + core + fixture
    assert validate(valid, shacl_graph=shapes, inference="none")[0]
    for subject in (example.untypedProducer, anchor, retired, missing):
        for relation in (dsbp.produces, dsbp.consumes):
            data = valid + Graph()
            data.add((retired, OWL.deprecated, Literal(True)))
            data.add((subject, relation, example.runOnly))
            ok, report, _ = validate(data, shacl_graph=shapes, inference="none")
            assert not ok
            assert any(report.subjects(sh.focusNode, subject))
    for target in (anchor, retired, missing, example.untypedTarget):
        data = valid + Graph()
        data.add((retired, OWL.deprecated, Literal(True)))
        data.set((example.reviewProcess, dsbp.realizes, target))
        ok, report, _ = validate(data, shacl_graph=shapes, inference="none")
        assert not ok
        assert any(report.subjects(sh.focusNode, example.reviewProcess))


def test_baseline_sources_have_exactly_one_disposition():
    baseline = Graph().parse(BASELINE, format="turtle")
    sources = {str(iri) for iri in baseline.subjects(RDF.type, DCTERMS.BibliographicResource)
               if str(iri).startswith("https://w3id.org/mpc/ontology/source/")}
    with (HERE / "source-dispositions.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(sources) == 8
    assert Counter(row["baseline_iri"] for row in rows) == Counter(sources)
    assert all(row["status"] == "excluded" and row["note"] and not row["new_iri"] for row in rows)


def test_manifest_and_term_map_match_a_fresh_build(tmp_path):
    import json
    import subprocess
    import sys

    batch = HERE / "build_candidate.py"
    subprocess.run([sys.executable, str(batch), "--out-dir", str(tmp_path)], check=True)
    project = ROOT / "ds_business_process"
    for path in ("ontology/data-product/manifest.json", "migration/data-product-term-map.csv"):
        assert (tmp_path / path).read_bytes() == (project / path).read_bytes()

    manifest = json.loads((project / "ontology/data-product/manifest.json").read_text(encoding="utf-8"))
    listed_queries = {f"{query}.rq" for queries in manifest["questions"].values() for query in queries}
    regression = project / "regression"
    assert len(listed_queries) == 3
    assert all((regression / "queries" / query).is_file() for query in listed_queries)
    assert all((regression / "answers" / query.replace(".rq", ".csv")).is_file() for query in listed_queries)
    with (project / "migration/data-product-term-map.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    ontology = Graph().parse(project / "ontology/data-product/data-product.ttl")
    assert all(row["status"] == "excluded" and row["note"] and not row["new_iri"] for row in rows)
    for row in rows:
        iri = URIRef(row["baseline_iri"])
        assert not any(ontology.triples((iri, None, None)))
        assert not any(ontology.triples((None, iri, None)))
        assert not any(ontology.triples((None, None, iri)))


def validation_command():
    import sys

    project = ROOT / "ds_business_process"
    module = project / "ontology" / "data-product"
    script = project / "validation" / "dsbp_checks.py"
    return [
        sys.executable, str(script), "--module", "data-product",
        "--candidate", str(module / "data-product.ttl"),
        "--shapes", str(module / "data-product-shapes.ttl"),
        "--map", str(project / "migration" / "core-process-map.csv"),
        "--term-map", str(project / "migration" / "data-product-term-map.csv"),
        "--approved", str(project / "migration" / "data-product-approved.txt"),
        "--queries", str(project / "regression" / "queries"),
        "--answers", str(project / "regression" / "answers"),
    ]


def test_normal_validation_checks_the_fixture_with_the_profile(tmp_path):
    import subprocess

    cmd = validation_command() + ["--skip", "V8"]
    fixture = HERE / "fixtures" / "data-products.ttl"
    positive = subprocess.run(cmd + ["--query-fixture", str(fixture)], capture_output=True, text=True)
    assert positive.returncode == 0, positive.stdout + positive.stderr
    for flags, error in (
        (["--skip", "V5"], "V4, V5 and V9 enabled"),
        (["--module", "value-stream"], "only for profile modules"),
        (["--shapes", str(tmp_path / "unused.ttl")], "needs the profile shapes beside"),
    ):
        rejected = subprocess.run(cmd + ["--query-fixture", str(fixture)] + flags, capture_output=True, text=True)
        assert rejected.returncode == 2 and error in rejected.stderr
    for number in (1, 2, 3, 4, 5, 6, 7, 9):
        assert f"V{number}: pass" in positive.stdout

    broken = tmp_path / "broken.ttl"
    broken.write_text(fixture.read_text(encoding="utf-8").replace(
        "dprod:outputDataset ex:runOutput", 'dprod:outputDataset "an invalid output"'
    ), encoding="utf-8")
    negative = subprocess.run(cmd + ["--query-fixture", str(broken)], capture_output=True, text=True)
    assert negative.returncode == 1, negative.stdout + negative.stderr
    assert "V4: FAIL" in negative.stdout and "V9: pass" in negative.stdout

    missing = subprocess.run(cmd, capture_output=True, text=True)
    assert missing.returncode == 2 and "needs --query-fixture" in missing.stderr


def test_profile_reasoner_loads_the_core_and_detects_a_cross_module_contradiction(tmp_path):
    import shutil
    import subprocess

    import pytest

    pytest.importorskip("owlready2")
    java = shutil.which("java")
    if java is None:
        pytest.skip("V8 requires Java")
    try:
        result = subprocess.run([java, "-version"], capture_output=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        pytest.skip("V8 requires a working Java installation")
    if result.returncode:
        pytest.skip("V8 requires a working Java installation")

    fixture = HERE / "fixtures" / "data-products.ttl"
    cmd = validation_command() + ["--query-fixture"]
    positive = subprocess.run(cmd + [str(fixture)], capture_output=True, text=True)
    assert positive.returncode == 0 and "V8: pass" in positive.stdout, positive.stdout + positive.stderr

    broken = tmp_path / "contradiction.ttl"
    broken.write_text(fixture.read_text(encoding="utf-8") + '''
<https://example.org/FixtureClass> a <http://www.w3.org/2002/07/owl#Class> ;
    <http://www.w3.org/2002/07/owl#disjointWith> <http://www.w3.org/2004/02/skos/core#Concept> .
<https://w3id.org/ds-bp/ontology/process/DSBP-P-000840> a <https://example.org/FixtureClass> .
''', encoding="utf-8")
    negative = subprocess.run(cmd + [str(broken)], capture_output=True, text=True)
    assert negative.returncode == 1 and "V8: FAIL" in negative.stdout, negative.stdout + negative.stderr
    assert "V4: pass" in negative.stdout and "V9: pass" in negative.stdout


def test_published_artifact_and_version_iri_are_recorded(tmp_path):
    import json

    project = ROOT / "ds_business_process"
    module = project / "ontology" / "data-product"
    graph = Graph().parse(module / "data-product.ttl")
    manifest = json.loads((module / "manifest.json").read_text(encoding="utf-8"))
    header = URIRef(manifest["ontology_iri"])
    version = URIRef(manifest["reference_vocabulary"]["version_iri"])
    assert set(graph.objects(header, DCTERMS.references)) == {version}
    with (HERE / "sources.csv").open(encoding="utf-8", newline="") as handle:
        row, = csv.DictReader(handle)
    source = URIRef(row["url"])
    assert set(graph.objects(header, DCTERMS.source)) == {source}
    assert (source, RDF.type, DCTERMS.BibliographicResource) in graph
    for prop, field in ((DCTERMS.title, "title"), (DCTERMS.publisher, "publisher"),
                        (DCTERMS.hasVersion, "version"),
                        (Namespace("https://w3id.org/ds-bp/ontology/").accessDate, "access_date")):
        assert [str(value) for value in graph.objects(source, prop)] == [row[field]]


def test_v6_requires_complete_profile_header_citations():
    import importlib.util

    project = ROOT / "ds_business_process"
    spec = importlib.util.spec_from_file_location("b60_profile_validator", project / "validation/dsbp_checks.py")
    validation = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(validation)
    graph = Graph().parse(project / "ontology/data-product/data-product.ttl")
    header = URIRef("https://w3id.org/ds-bp/ontology/modules/data-product")
    source, = graph.objects(header, DCTERMS.source)
    assert validation.profile_evidence(graph, graph, "data-product") == []
    for field in (DCTERMS.publisher, validation.DSBP.accessDate):
        missing = graph + Graph()
        missing.remove((source, field, None))
        assert len(validation.profile_evidence(missing, missing, "data-product")) == 1
    malformed = graph + Graph()
    malformed.set((source, validation.DSBP.accessDate, Literal("2026-02-31")))
    assert "access date" in validation.profile_evidence(malformed, malformed, "data-product")[0]
    internal = URIRef("urn:private:vendor")
    malformed.set((header, DCTERMS.source, internal))
    assert "internal" in validation.profile_evidence(malformed, malformed, "data-product")[0]
    malformed.remove((header, DCTERMS.source, internal))
    assert "needs a public source" in validation.profile_evidence(malformed, malformed, "data-product")[0]


def test_data_product_uses_companion_shapes_beside_selected_core(tmp_path):
    import shutil
    import subprocess

    project = ROOT / "ds_business_process"
    layout = tmp_path / "ontology"
    core = layout / "core/core.ttl"
    core.parent.mkdir(parents=True)
    shutil.copyfile(project / "ontology/core/core.ttl", core)
    companion = layout / "value-stream/value-stream-shapes.ttl"
    companion.parent.mkdir()
    companion.write_text(
        "@prefix sh: <http://www.w3.org/ns/shacl#> . \n"
        "<urn:fixture:shape> a sh:NodeShape ; sh:targetNode <urn:fixture:node> ;\n"
        "sh:class <urn:fixture:class> .",
        encoding="utf-8",
    )
    fixture = HERE / "fixtures/data-products.ttl"
    run = subprocess.run(validation_command() + ["--skip", "V8", "--core", str(core), "--query-fixture", str(fixture)],
                         capture_output=True, text=True)
    assert run.returncode == 1 and "V4: FAIL" in run.stdout and "urn:fixture:shape" in run.stdout, run.stdout + run.stderr
    assert "V6: pass" in run.stdout and "V9: pass" in run.stdout



def test_declared_product_links_preserve_core_and_product_types_after_rdfs():
    from owlrl import DeductiveClosure, RDFS_Semantics

    dsbp = Namespace("https://w3id.org/ds-bp/ontology/")
    dprod = Namespace("https://www.omg.org/spec/DPROD/")
    example = Namespace("https://example.org/data-product-fixture/")
    folder = ROOT / "ds_business_process/ontology/value-stream"
    graph = Graph().parse(folder / "value-stream.ttl")
    graph.parse(HERE / "fixtures/data-products.ttl")
    process = URIRef("https://w3id.org/ds-bp/ontology/process/DSBP-P-000840")
    graph.add((process, RDF.type, SKOS.Concept))
    graph.add((process, dsbp.consumes, example.declaredInputProduct))
    graph.add((example.declaredInputProduct, RDF.type, dprod.DataProduct))

    DeductiveClosure(RDFS_Semantics).expand(graph)
    assert (process, RDF.type, dsbp.ValueStreamProcess) not in graph
    for product in (example.directlyOwned, example.declaredInputProduct):
        assert (product, RDF.type, SKOS.Concept) not in graph
    assert (dsbp.feeds, RDFS.domain, dsbp.ValueStreamProcess) in graph


def test_projection_checks_the_selected_data_product_shape_without_range_inference(monkeypatch):
    import json

    from pyshacl import validate
    from rdflib.namespace import SH

    monkeypatch.syspath_prepend(str(ROOT / "skills/ontology-to-lpg/scripts"))
    import check_projection_rules as rules

    project = ROOT / "ds_business_process"
    ontology = project / "ontology"
    dsbp = Namespace("https://w3id.org/ds-bp/ontology/")
    dprod = Namespace("https://www.omg.org/spec/DPROD/")
    example = Namespace("https://example.org/data-product-fixture/")
    data = Graph()
    for name in ("core", "value-stream", "data-product"):
        data.parse(ontology / name / f"{name}.ttl")
    data.parse(HERE / "fixtures/data-products.ttl")
    shapes = Graph().parse(ontology / "data-product/data-product-shapes.ttl")
    cfg = rules.Config(json.loads((project / "projection/reference-profile.json").read_bytes()))
    assert set(cfg.shape_targets) == {dsbp.consumes, dsbp.produces}

    process = URIRef("https://w3id.org/ds-bp/ontology/process/DSBP-P-000840")
    product = example.declaredInputProduct
    data.add((product, RDF.type, dprod.DataProduct))
    for predicate in sorted(cfg.shape_targets):
        assert not list(data.objects(predicate, RDFS.range))
        data.add((process, predicate, product))
    assert validate(data, shacl_graph=shapes, inference="none")[0]
    assert not rules.check_shape_object_targets(data, shapes, cfg)

    parent, _ = cfg.shape_targets[dsbp.consumes]
    prop = next(prop for prop in shapes.objects(parent, SH.property)
                if (prop, SH.path, dsbp.consumes) in shapes)
    incomplete_shape = shapes + Graph()
    incomplete_shape.remove((prop, SH["class"], None))
    assert len(rules.check_shape_object_targets(data, incomplete_shape, cfg)) == 1

    data.remove((product, RDF.type, dprod.DataProduct))
    assert not validate(data, shacl_graph=shapes, inference="none")[0]
    assert len(rules.check_shape_object_targets(data, shapes, cfg)) == 2
