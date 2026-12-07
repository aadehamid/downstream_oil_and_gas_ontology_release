"""Check that intake preserves the distinction between nature, role and process."""

import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

import pytest
from rdflib import Graph, Literal
from rdflib.namespace import DCTERMS, ORG, OWL, RDF, RDFS, SKOS, XSD

SCRIPT = Path(__file__).resolve().parents[2] / "intake" / "build_picklists.py"
SPEC = importlib.util.spec_from_file_location("dsbp_intake", SCRIPT)
BUILD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BUILD)
DS = BUILD.DS


@pytest.fixture
def graphs():
    core = Graph()
    kpi = Graph()
    for term, label, level in ((DS.root, "Root", 0), (DS.activity, "Activity", 1)):
        core.add((term, DS.taxonomyLevel, Literal(level)))
        core.add((term, SKOS.notation, Literal(label)))
        core.add((term, SKOS.prefLabel, Literal(label, lang="en")))
    core.add((DS.activity, SKOS.broader, DS.root))
    core.add((DS.activity, DS.businessDomain, DS.operations))
    core.add((DS.operations, SKOS.inScheme, DS.BusinessDomain))
    core.add((DS.operations, SKOS.prefLabel, Literal("Operations", lang="en")))
    for term, scheme in ((DS.observation, DS.MeasureNature),
                         (DS.analysis, DS.MeasureRole),
                         (DS.typical, DS.MeasureRole)):
        kpi.add((term, SKOS.inScheme, scheme))
        kpi.add((term, SKOS.prefLabel, Literal(str(term).rsplit("/", 1)[-1], lang="en")))
    for predicate, value in (
        (RDF.type, DS.MeasureDefinition), (SKOS.prefLabel, Literal("Activity count", lang="en")),
        (SKOS.altLabel, Literal("Activity total", lang="en")),
        (SKOS.notation, Literal("DSBP-M-000001")), (SKOS.definition, Literal("Count of activities", lang="en")),
        (DS.isMeasureOf, DS.activity), (DS.informsProcess, DS.root), (DS.measureNature, DS.observation),
        (DS.measureRole, DS.analysis), (DS.measureRole, DS.typical),
    ):
        kpi.add((DS.activityCount, predicate, value))
    return core, kpi


def test_publishes_both_roles_and_keeps_context_separate_from_the_measured_process(graphs):
    lists = BUILD.pick_lists(*graphs)
    measure, = lists["measures"]
    assert measure["nature"] == str(DS.observation)
    assert measure["roles"] == [str(DS.analysis), str(DS.typical)]
    assert measure["process"] == str(DS.activity)
    assert measure["informs"] == [str(DS.root)]
    activity = next(row for row in lists["processes"] if row["id"] == measure["process"])
    assert activity["parent"] == str(DS.root)
    assert activity["level"] == 1
    assert activity["area"] == str(DS.operations)
    parent = next(row for row in lists["processes"] if row["id"] == activity["parent"])
    assert parent["area"] == ""
    assert parent["areas"] == [str(DS.operations)]
    assert lists["business-areas"][0]["in_use"] is True
    assert measure["other_names"] == ["Activity total"]


def test_refuses_a_cycle_in_the_process_filter_hierarchy(graphs):
    core, kpi = graphs
    core.add((DS.root, SKOS.broader, DS.activity))
    with pytest.raises(ValueError, match="invalid parent for taxonomy level"):
        BUILD.pick_lists(core, kpi)


def test_module_choices_keep_roles_steps_and_system_capabilities_distinct(graphs):
    _, kpi = graphs
    org, system, stream = Graph(), Graph(), Graph()
    for graph, term, label in ((org, DS.registeredRole, "analyst"), (kpi, DS.planningRole, "Analyst")):
        graph.add((term, RDF.type, ORG.Role))
        graph.add((term, SKOS.prefLabel, Literal(label)))
    system.add((DS.capability, RDF.type, DS.SystemCapability))
    system.add((DS.capability, SKOS.prefLabel, Literal("Scheduling")))
    stream.add((DS.stream, DS.hasStage, DS.stage))
    stream.add((DS.stage, DS.hasProcess, DS.step))
    stream.add((DS.step, RDF.type, DS.ValueStreamProcess))
    for term, label in ((DS.stream, "Order to cash"), (DS.stage, "Billing"), (DS.step, "Send invoice")):
        stream.add((term, SKOS.prefLabel, Literal(label)))
    lists = BUILD.module_lists(org, kpi, system, stream)
    assert [row["label"] for row in lists["roles"]] == ["analyst", "Analyst (planning persona)"]
    assert lists["systems"] == []
    assert lists["value-stream-steps"] == [{
        "id": str(DS.step), "label": "Send invoice", "group": "Order to cash", "stage": "Billing",
    }]


def test_term_conflicts_include_other_modules_and_skip_known_measures(graphs):
    _, kpi = graphs
    system = Graph()
    system.add((DS.legacyLabel, RDFS.label, Literal("Activity total")))
    system.add((DS.legacyLabel, SKOS.altLabel, Literal("Old name")))
    system.add((DS.publicProductPage, RDF.type, DCTERMS.BibliographicResource))
    system.add((DS.publicProductPage, RDFS.label, Literal("Example product")))
    kpi.add((DS.publicProductPage, SKOS.prefLabel, Literal("Product reference")))
    system.add((DS.companionOntology, RDFS.label, Literal("Companion ontology")))
    kpi.add((DS.companionOntology, RDF.type, OWL.Ontology))
    terms = BUILD.term_index({"kpi": kpi, "system": system}, {str(DS.activityCount)})
    assert all(row["id"] != str(DS.activityCount) for row in terms)
    assert all(row["id"] not in {str(DS.publicProductPage), str(DS.companionOntology)} for row in terms)
    assert next(row for row in terms if row["module"] == "system")["names"] == ["Activity total", "Old name"]


def test_effective_area_follows_the_nearest_assignment_and_ancestors_cover_their_subtree(graphs):
    core, kpi = graphs
    core.add((DS.root, DS.businessDomain, DS.finance))
    core.add((DS.finance, SKOS.inScheme, DS.BusinessDomain))
    core.add((DS.finance, SKOS.prefLabel, Literal("Finance")))
    for predicate, value in (
        (DS.taxonomyLevel, Literal(2)), (SKOS.broader, DS.activity),
        (SKOS.notation, Literal("DSBP-P-000009")), (SKOS.prefLabel, Literal("Subactivity")),
        (OWL.deprecated, Literal(True)),
    ):
        core.add((DS.subactivity, predicate, value))
    process_rows = BUILD.pick_lists(core, kpi)["processes"]
    by_id = {row["id"]: row for row in process_rows}
    assert by_id[str(DS.root)]["areas"] == sorted([str(DS.finance), str(DS.operations)])
    assert by_id[str(DS.subactivity)]["business_domain"] is None
    assert by_id[str(DS.subactivity)]["area"] == str(DS.operations)
    assert by_id[str(DS.subactivity)]["label"].endswith(" (deprecated)")
    assert process_rows == sorted(process_rows, key=lambda row: (row["label"].casefold(), row["id"]))


def test_final_labels_are_unique_even_when_a_numbered_label_already_exists():
    rows = [{"id": "a", "label": "Same"}, {"id": "b", "label": "same"}, {"id": "c", "label": "Same [1]"}]
    assert [row["label"] for row in BUILD.unique_items(rows)] == ["Same [1]", "Same [2]", "same [3]"]


@pytest.mark.parametrize("predicate,value,error", [
    (DS.isMeasureOf, DS.absent, "absent from the selected Core"),
    (DS.isMeasureOf, Literal(str(DS.activity)), "IRI values"),
    (DS.informsProcess, DS.activity, "repeats the measured process"),
    (DS.measureNature, DS.typical, "unknown nature or role"),
    (DS.measureRole, DS.absent, "unknown nature or role"),
])
def test_refuses_candidates_with_inconsistent_measure_links(graphs, predicate, value, error):
    core, kpi = graphs
    kpi.set((DS.activityCount, predicate, value))
    with pytest.raises(ValueError, match=error):
        BUILD.pick_lists(core, kpi)


def test_market_measures_cannot_claim_the_typical_kpi_role(graphs):
    core, kpi = graphs
    kpi.add((BUILD.MARKET, SKOS.inScheme, DS.MeasureNature))
    kpi.add((BUILD.MARKET, SKOS.prefLabel, Literal("Market")))
    kpi.add((BUILD.TYPICAL_KPI, SKOS.inScheme, DS.MeasureRole))
    kpi.add((BUILD.TYPICAL_KPI, SKOS.prefLabel, Literal("Typical KPI")))
    kpi.set((DS.activityCount, DS.measureNature, BUILD.MARKET))
    kpi.add((DS.activityCount, DS.measureRole, BUILD.TYPICAL_KPI))
    with pytest.raises(ValueError, match="typical KPI role"):
        BUILD.pick_lists(core, kpi)


def test_measures_cannot_link_to_structural_anchors(graphs):
    core, kpi = graphs
    core.add((DS.root, DS.conceptKind, BUILD.ANCHOR))
    with pytest.raises(ValueError, match="structural anchor"):
        BUILD.pick_lists(core, kpi)


@pytest.mark.parametrize("level,error", [
    (Literal("1"), "nonnegative integer"),
    (Literal(-1), "nonnegative integer"),
    (Literal(2), "invalid parent"),
])
def test_rejects_invalid_process_levels(graphs, level, error):
    core, kpi = graphs
    core.set((DS.activity, DS.taxonomyLevel, level))
    with pytest.raises(ValueError, match=error):
        BUILD.pick_lists(core, kpi)


def test_graph_reader_checks_the_same_bytes_it_parses(tmp_path):
    graph = tmp_path / "core.ttl"
    graph.write_text("<https://example.org/a> <https://example.org/b> <https://example.org/c> .")
    record = {"path": graph.name, "sha256": hashlib.sha256(graph.read_bytes()).hexdigest()}
    assert len(BUILD.read_graph(tmp_path, record)) == 1
    graph.write_text(graph.read_text().replace("/c>", "/d>"))
    with pytest.raises(ValueError, match="changed after verification"):
        BUILD.read_graph(tmp_path, record)

    with pytest.raises(ValueError, match="within the assembled release"):
        BUILD.read_graph(tmp_path, {**record, "path": "../core.ttl"})
    linked = tmp_path / "linked.ttl"
    try:
        linked.symlink_to(graph)
    except OSError:
        pytest.skip("This workstation does not allow symlinks.")
    with pytest.raises(ValueError, match="regular file"):
        BUILD.read_graph(tmp_path, {**record, "path": linked.name})


@pytest.mark.parametrize("value", [
    '"1_0"^^<http://www.w3.org/2001/XMLSchema#integer>',
    '"0"^^<http://www.w3.org/2001/XMLSchema#negativeInteger>',
])
def test_turtle_reader_keeps_invalid_integer_spelling_for_level_validation(tmp_path, value):
    graph = tmp_path / "core.ttl"
    graph.write_text(f"<{DS.activity}> <{DS.taxonomyLevel}> {value} .", encoding="utf-8")
    record = {"path": graph.name, "sha256": hashlib.sha256(graph.read_bytes()).hexdigest()}
    with pytest.raises(ValueError, match="nonnegative integer"):
        BUILD.process_level(BUILD.read_graph(tmp_path, record), DS.activity)


def test_cli_binds_the_pick_lists_to_the_reviewed_package_index(tmp_path, graphs):
    index = BUILD.package_index()
    version = "1.0.0-rc.1"
    packages = tmp_path / "packages"
    for module in index.MODULES:
        folder = packages / "releases" / module / version
        folder.mkdir(parents=True)
        ontology_iri = index.MODULE_NAMESPACE + module
        data = dict(zip(("core", "kpi"), graphs)).get(module, Graph())
        files = {f"{module}.ttl": data.serialize(format="turtle"), "catalog.ttl": "", "shapes.ttl": ""}
        for name, content in files.items():
            (folder / name).write_text(content, encoding="utf-8")
        manifest = {
            "module": module, "version": version, "ontology_iri": ontology_iri,
            "version_iri": f"{ontology_iri}/{version}", "depends_on": {},
            "files": {name: hashlib.sha256((folder / name).read_bytes()).hexdigest() for name in files},
        }
        (folder / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    reviewed = tmp_path / "reviewed.json"
    expected = index.release_index(packages, dict.fromkeys(index.MODULES, version), "a" * 40)
    index.write_outputs([(reviewed, expected)], verify=False)
    command = [sys.executable, str(SCRIPT), "--source", str(packages), "--index", str(reviewed)]
    output = tmp_path / "pick-lists.json"
    subprocess.run([*command, "--out", str(output)], check=True)
    data = json.loads(output.read_bytes())
    assert data["packageIndexSha256"] == hashlib.sha256(reviewed.read_bytes()).hexdigest()
    assert data["inputs"] == expected["inputs"]
    subprocess.run([*command, "--out", str(output), "--verify"], check=True)
    output.write_bytes(output.read_bytes().replace(b"\n", b"\r\n"))
    verify = subprocess.run([*command, "--out", str(output), "--verify"], capture_output=True, text=True)
    assert verify.returncode != 0 and "Selection changed" in verify.stderr
    protected = packages / "projection-template.json"
    protected.write_text("{}", encoding="utf-8")
    attempt = subprocess.run([*command, "--out", str(protected)], capture_output=True, text=True)
    assert attempt.returncode != 0 and "protected input" in attempt.stderr
    assert protected.read_text(encoding="utf-8") == "{}"

    incorrect_mode = subprocess.run(
        [*command, "--out", str(output), "--preview"], capture_output=True, text=True,
    )
    assert incorrect_mode.returncode != 0 and "marked preview index" in incorrect_mode.stderr

    (packages / "releases" / "data-product").rename(tmp_path / "unselected")
    pins = dict.fromkeys(index.MODULES - {"data-product"}, version)
    preview = {**index.release_index(packages, pins, "a" * 40), "preview": True}
    index.write_outputs([(reviewed, preview)], verify=False)
    refused = subprocess.run([*command, "--out", str(output)], capture_output=True, text=True)
    assert refused.returncode != 0 and "Use --preview" in refused.stderr
    subprocess.run([*command, "--out", str(output), "--preview"], check=True)
    data = json.loads(output.read_bytes())
    assert data["preview"] is True
    assert "data-product" not in data["versions"]
    assert data["packageIndexSha256"] == hashlib.sha256(reviewed.read_bytes()).hexdigest()
    subprocess.run([*command, "--out", str(output), "--preview", "--verify"], check=True)



def test_retired_process_domain_does_not_flow_to_live_choices_or_rollups(graphs):
    core, kpi = graphs
    core.add((DS.root, DS.businessDomain, DS.historic))
    core.add((DS.root, OWL.deprecated, Literal(True)))
    core.add((DS.historic, SKOS.inScheme, DS.BusinessDomain))
    core.add((DS.historic, SKOS.prefLabel, Literal("Historic")))
    lists = BUILD.pick_lists(core, kpi)
    areas = {row["id"]: row["in_use"] for row in lists["business-areas"]}
    root = next(row for row in lists["processes"] if row["id"] == str(DS.root))
    assert areas == {str(DS.historic): False, str(DS.operations): True}
    assert root["areas"] == [str(DS.operations)]



def test_reference_table_choices_use_the_selected_neutral_schema():
    graph = Graph()
    graph.bind("dsbp", DS)
    for cls in (DS.RecordedClass, DS.UnusedClass):
        graph.add((cls, RDF.type, OWL.Class))
        graph.add((cls, SKOS.definition, Literal("Example definition")))
    graph.add((DS.exampleItem, RDF.type, DS.RecordedClass))
    graph.add((DS.RecordedClass, RDFS.label, Literal("Recorded class")))
    for field, domain in ((DS.quantity, DS.RecordedClass), (DS.unusedField, DS.UnusedClass)):
        graph.add((field, RDF.type, OWL.DatatypeProperty))
        graph.add((field, RDFS.label, Literal(str(field).rsplit("/", 1)[-1])))
        graph.add((field, RDFS.domain, domain))
        graph.add((field, RDFS.range, XSD.integer))

    lists = BUILD.reference_table_lists({"lane": graph})
    assert lists["classes"] == [
        {"id": str(DS.RecordedClass), "label": "Recorded class (dsbp:RecordedClass)", "module": "lane"},
    ]
    domain_fields = [field for field in lists["properties"] if field["domain"]]
    assert domain_fields == [
        {"id": str(DS.quantity), "label": "quantity (dsbp:quantity)", "kind": "typed",
         "datatype": str(XSD.integer), "range": "", "domain": str(DS.RecordedClass)},
    ]


def test_deployment_choices_validate_against_indexed_shapes_and_keep_local_evidence_separate(tmp_path):
    project = SCRIPT.parents[1]
    package = tmp_path / "system-shapes.ttl"
    package.write_bytes((project / "ontology/system/system-shapes.ttl").read_bytes())
    index = {"packageRecords": {"system": {"shapes": {
        "path": package.name, "sha256": hashlib.sha256(package.read_bytes()).hexdigest(),
    }}}}
    deployment = tmp_path / "deployment.ttl"
    valid = """
        @prefix ds: <https://w3id.org/ds-bp/ontology/> .
        @prefix ex: <https://example.org/local/> .
        @prefix dct: <http://purl.org/dc/terms/> .
        @prefix skos: <http://www.w3.org/2004/02/skos/core#> .

        ex:ledger a ds:System ;
            skos:prefLabel "Ledger"@en ;
            ds:systemKind <https://w3id.org/ds-bp/ontology/system-kind/application> ;
            dct:source ex:registry .
        ex:registry a dct:BibliographicResource ; dct:title "System registry"@en .
    """
    graphs = {"system": Graph()}
    choices = {name: [] for name in
               ("systems", "system-sources", "table-sources", "sources", "data-products", "platform-tables")}
    deployment.write_text(valid, encoding="utf-8")
    digest = BUILD.deployment_options(str(deployment), tmp_path, index, graphs, choices)
    assert digest == hashlib.sha256(deployment.read_bytes()).hexdigest()
    assert choices["systems"] == [{"id": "https://example.org/local/ledger", "label": "Ledger", "names": ["Ledger"]}]
    assert choices["system-sources"] == [{"id": "https://example.org/local/registry", "label": "System registry"}]
    assert choices["sources"] == [] and not graphs["system"]

    deployment.write_text(valid.replace('/system-kind/application>', '/system-kind/invalid>'), encoding="utf-8")
    with pytest.raises(ValueError, match="fails system SHACL"):
        BUILD.deployment_options(deployment, tmp_path, index, graphs, choices)

    deployment.write_text(valid + '\n ds:BusinessDomain skos:prefLabel "Counterfeit"@en .', encoding="utf-8")
    with pytest.raises(ValueError, match="must not redefine a reference identifier"):
        BUILD.deployment_options(deployment, tmp_path, index, graphs, choices)

@pytest.mark.parametrize(("module", "kind"), [
    ("technical-graph", "https://w3id.org/ds-bp/ontology/Table"),
    ("data-product", "https://www.omg.org/spec/DPROD/DataProduct"),
])
def test_unlabelled_deployment_asset_is_refused_before_listing(tmp_path, module, kind):
    deployment = tmp_path / "deployment.ttl"
    deployment.write_text(f"<https://example.org/local/asset> a <{kind}> .", encoding="utf-8")
    with pytest.raises(ValueError, match=f"{module} choice needs a label or title"):
        BUILD.deployment_options(deployment, tmp_path, {}, {module: Graph()}, {})


@pytest.mark.parametrize("statement", [
    "<https://example.org/local/Class> a <http://www.w3.org/2002/07/owl#Class> .",
    "<https://example.org/local/Shape> a <http://www.w3.org/ns/shacl#NodeShape> .",
    "<https://example.org/local/link> <http://www.w3.org/2000/01/rdf-schema#domain> <https://example.org/local/Term> .",
    "<http://www.w3.org/2004/02/skos/core#Concept> <http://www.w3.org/2000/01/rdf-schema#label> \"Replacement\" .",
])
def test_deployment_overlay_cannot_add_schema_or_redefine_standard_terms(tmp_path, statement):
    deployment = tmp_path / "deployment.ttl"
    deployment.write_text(statement, encoding="utf-8")
    with pytest.raises(ValueError, match="without schema|must not redefine"):
        BUILD.deployment_options(deployment, tmp_path, {}, {}, {})


def test_build_refuses_deployment_input_inside_reference_tree(tmp_path):
    deployment = tmp_path / "deployment.ttl"
    deployment.write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match="outside the reference bundle"):
        BUILD.build(tmp_path, tmp_path / "index.json", deployment=deployment)



@pytest.mark.parametrize("content", [
    "",
    "<https://operator.example/s> <https://operator.example/p> <https://operator.example/v> .",
    "<file:///local-policy> a <http://purl.org/dc/terms/BibliographicResource> .",
    "<FILE:///local-policy> a <http://purl.org/dc/terms/BibliographicResource> .",
])
def test_deployment_starter_needs_a_record_or_stable_bibliography(tmp_path, content):
    overlay = tmp_path / "starter.ttl"
    overlay.write_text(content, encoding="utf-8")
    with pytest.raises(ValueError, match="no recognized intake records or stable bibliography records"):
        BUILD.deployment_options(overlay, tmp_path, {}, {"system": Graph()}, {})
