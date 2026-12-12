"""Check core release constraints on a staging graph and deliberate breaks."""

import importlib.util
from pathlib import Path
import subprocess
import sys

import pytest
from pyshacl import validate
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SH, SKOS, XSD

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
REPO = PROJECT.parent
CORE = PROJECT / "ontology/core"
SHAPES = CORE / "core-shapes.ttl"
DSBP = Namespace("https://w3id.org/ds-bp/ontology/")
SHP = Namespace("https://w3id.org/ds-bp/ontology/modules/core/shapes/")
SCHEME = DSBP["modules/core"]
RISK_CLOSE = DSBP["process/DSBP-P-000289"]
OTHER_PROCESS = DSBP["process/DSBP-P-000217"]
PUBLIC_FACT = DSBP["fact/DSBP-F-000001"]
WEEKLY = DSBP["cadence/weekly"]

CORE_STAGE_SPEC = importlib.util.spec_from_file_location("b70_stage_core", HERE / "stage_core.py")
core_stage = importlib.util.module_from_spec(CORE_STAGE_SPEC)
CORE_STAGE_SPEC.loader.exec_module(core_stage)


@pytest.fixture(scope="module")
def profile():
    working = Graph().parse(CORE / "core.ttl")
    return core_stage.prepare_core(working), Graph().parse(SHAPES)


def test_core_staging_changes_only_header_and_taxonomy_metadata():
    working = Graph().parse(CORE / "core.ttl")
    staged = core_stage.prepare_core(working)
    header = core_stage.PREDECESSOR_HEADER
    removed = {(s, p, o) for s, p, o in working if s == header and p in core_stage.PACKAGE_METADATA}
    mapped = {tuple(SCHEME if term == header else term for term in triple)
              for triple in working if triple not in removed}
    edition = DSBP["source/apqc-pcf-7.2.2"]
    removed_metadata = {
        (DSBP.plannedChildNote, RDFS.range, RDF.langString),
        (DSBP.priorPreferredLabel, RDFS.range, RDF.langString),
        (SCHEME, DCTERMS.creator, Literal("The decision owner")),
        (edition, DCTERMS.issued, Literal("2025-05-30")),
    }
    added_metadata = {
        (SCHEME, DCTERMS.creator, core_stage.DECISION_OWNER),
        (core_stage.DECISION_OWNER, RDF.type, DCTERMS.Agent),
        (core_stage.DECISION_OWNER, RDFS.label, Literal("Core ontology decision owner", lang="en")),
        (edition, DCTERMS.issued, Literal("2025-05-30", datatype=XSD.date)),
    }
    assert mapped - set(staged) == removed_metadata
    assert set(staged) - mapped == added_metadata
    assert set(core_stage.prepare_core(staged)) == set(staged)
    previously_staged = staged + Graph()
    for triple in added_metadata:
        if triple[0] == core_stage.DECISION_OWNER or triple[1] == DCTERMS.creator:
            previously_staged.remove(triple)
    previously_staged.add((SCHEME, DCTERMS.creator, Literal("The decision owner", lang="en")))
    assert set(core_stage.prepare_core(previously_staged)) == set(staged)
    assert (header, RDF.type, OWL.Ontology) in working
    assert (SCHEME, RDF.type, OWL.Ontology) in staged
    working.add((SCHEME, RDF.type, OWL.Ontology))
    with pytest.raises(ValueError, match="one recognized ontology header"):
        core_stage.prepare_core(working)


def test_staged_core_passes_taxonomy_without_predecessor_exceptions(profile, tmp_path):
    graph, _ = profile
    candidate = tmp_path / "core.ttl"
    graph.serialize(candidate, format="turtle")
    command = REPO / "skills/ontology/scripts/check_taxonomy.py"
    result = subprocess.run(
        [sys.executable, str(command), f"--code-property={DCTERMS.identifier}", str(candidate)],
        capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("annotation", (DSBP.plannedChildNote, DSBP.priorPreferredLabel))
def test_historical_annotations_still_require_language_tags(profile, annotation):
    graph, shapes = profile
    broken = graph + Graph()
    focus = next(broken.subjects(annotation))
    broken.add((focus, annotation, Literal("Untagged history")))
    shape = property_shape(shapes, SHP.HistoricalNotes, annotation)
    assert (focus, shape, annotation, SH.DatatypeConstraintComponent, SH.Violation) in violations(broken, shapes)


def property_shape(shapes, owner, path):
    shape, = (rule for rule in shapes.objects(owner, SH.property) if (rule, SH.path, path) in shapes)
    return shape


def violations(data, shapes, *, sparql=None, value=None):
    okay, report, text = validate(data, shacl_graph=shapes)
    assert not okay, text
    return {
        tuple(report.value(result, field) for field in (
            SH.focusNode, SH.sourceShape, SH.resultPath, SH.sourceConstraintComponent, SH.resultSeverity,
        ))
        for result in report.subjects(RDF.type, SH.ValidationResult)
        if (sparql is None or (result, SH.sourceConstraint, sparql) in report)
        and (value is None or (result, SH.value, value) in report)
    }


@pytest.mark.parametrize(("defect", "component"), [
    ("missing", SH.HasValueConstraintComponent),
    ("literal", SH.HasValueConstraintComponent),
    ("additional", SH.MaxCountConstraintComponent),
    ("untyped", SH.NodeConstraintComponent),
    ("foreign-label", SH.NodeConstraintComponent),
    ("blank-label", SH.NodeConstraintComponent),
])
def test_core_creator_requires_the_accountable_office(profile, defect, component):
    graph, shapes = profile
    broken = graph + Graph()
    owner = core_stage.DECISION_OWNER
    if defect == "missing":
        broken.remove((SCHEME, DCTERMS.creator, owner))
    elif defect == "literal":
        broken.set((SCHEME, DCTERMS.creator, Literal("The decision owner", lang="en")))
    elif defect == "additional":
        broken.add((SCHEME, DCTERMS.creator, DSBP["agents/other"]))
    elif defect == "untyped":
        broken.remove((owner, RDF.type, DCTERMS.Agent))
    else:
        label = Literal("Autre bureau", lang="fr") if defect == "foreign-label" else Literal("   ", lang="en")
        broken.set((owner, RDFS.label, label))
    shape = property_shape(shapes, SHP.CoreHeader, DCTERMS.creator)
    assert (SCHEME, shape, DCTERMS.creator, component, SH.Violation) in violations(broken, shapes)


def test_core_creator_other_labels_are_nonblank_language_tagged_literals(profile):
    graph, shapes = profile
    owner = core_stage.DECISION_OWNER
    parent_shape = property_shape(shapes, SHP.CoreHeader, DCTERMS.creator)
    for label in (Literal("Office"), Literal(" ", lang="fr"), DSBP["external-label"]):
        broken = graph + Graph()
        broken.add((owner, RDFS.label, label))
        assert (SCHEME, parent_shape, DCTERMS.creator, SH.NodeConstraintComponent, SH.Violation) in violations(broken, shapes)
    translated = graph + Graph()
    translated.add((owner, RDFS.label, Literal("Bureau responsable", lang="fr")))
    assert validate(translated, shacl_graph=shapes)[0]


def test_staging_core_processes_and_public_facts_conform(profile):
    graph, shapes = profile
    assert len(set(graph.subjects(SKOS.inScheme, SCHEME))) > 500
    assert set(graph.objects(RISK_CLOSE, DSBP.cadence)) == {DSBP["cadence/daily"], DSBP["cadence/monthly"]}
    assert not list(graph.objects(PUBLIC_FACT, DSBP.evidenceRow))
    assert len(list(graph.objects(PUBLIC_FACT, DSBP.evidenceSource))) == 4
    okay, _, text = validate(graph + Graph().parse(HERE / "illustration.ttl"), shacl_graph=shapes)
    assert okay, text


@pytest.mark.parametrize("defect", ("empty", "legacy", "missing", "untyped", "dual", "legacy-version"))
def test_core_identity_cannot_pass_by_omission_or_legacy_scheme(profile, defect):
    graph, shapes = profile
    archived_scheme = core_stage.PREDECESSOR_HEADER
    archived_version = URIRef(f"{archived_scheme}/2.4.0")
    broken = graph + Graph()
    if defect == "empty":
        broken = Graph()
    elif defect == "legacy":
        broken = Graph().parse(CORE / "core.ttl")
    elif defect in {"missing", "untyped"}:
        broken.remove((RISK_CLOSE, DSBP.taxonomyLevel, None))
        broken.remove((RISK_CLOSE, SKOS.inScheme, None))
        if defect == "untyped":
            broken.remove((RISK_CLOSE, RDF.type, None))
    elif defect == "dual":
        broken.add((RISK_CLOSE, SKOS.inScheme, archived_scheme))
    else:
        broken.set((SCHEME, OWL.versionIRI, archived_version))
    if defect == "untyped":
        results = violations(broken, shapes, sparql=SHP["CoreHeader-allProcessesDeclared"], value=RISK_CLOSE)
    else:
        results = violations(broken, shapes)
    if defect in {"empty", "legacy"}:
        assert (SCHEME, SHP.CoreHeader, None, SH.ClassConstraintComponent, SH.Violation) in results
    elif defect == "missing":
        assert (RISK_CLOSE, SHP.ProcessIdentifiers, None, SH.OrConstraintComponent, SH.Violation) in results
    elif defect == "untyped":
        assert (SCHEME, SHP.CoreHeader, None, SH.SPARQLConstraintComponent, SH.Violation) in results
    else:
        iri = archived_scheme if defect == "dual" else archived_version
        assert (iri, SHP.ReleaseIdentifiers, None, SH.NotConstraintComponent, SH.Violation) in results


@pytest.mark.parametrize("defect", ("missing", "wrong", "extra", "other-process"))
def test_only_risk_close_has_its_two_approved_cadences(profile, defect):
    graph, shapes = profile
    broken = graph + Graph()
    focus = OTHER_PROCESS if defect == "other-process" else RISK_CLOSE
    if defect == "missing":
        broken.remove((focus, DSBP.cadence, DSBP["cadence/monthly"]))
    elif defect == "wrong":
        broken.remove((focus, DSBP.cadence, DSBP["cadence/monthly"]))
        broken.add((focus, DSBP.cadence, WEEKLY))
    elif defect == "extra":
        broken.add((focus, DSBP.cadence, WEEKLY))
    else:
        broken.add((focus, DSBP.cadence, DSBP["cadence/daily"]))
        broken.add((focus, DSBP.cadence, DSBP["cadence/monthly"]))
    assert (focus, SHP.ProcessConcept, None, SH.OrConstraintComponent, SH.Violation) in violations(broken, shapes)


@pytest.mark.parametrize("missing", (DSBP.evidenceSource, DSBP.evidenceBasis))
def test_workbook_evidence_does_not_substitute_for_public_evidence(profile, missing):
    graph, shapes = profile
    broken = graph + Graph()
    broken.remove((PUBLIC_FACT, missing, None))
    broken.add((PUBLIC_FACT, DSBP.evidenceRow, Literal("REL-00001")))
    results = violations(broken, shapes)
    required = property_shape(shapes, SHP.CanonicalFact, missing)
    private = property_shape(shapes, SHP.CanonicalFact, DSBP.evidenceRow)
    assert (PUBLIC_FACT, required, missing, SH.MinCountConstraintComponent, SH.Violation) in results
    assert (PUBLIC_FACT, private, DSBP.evidenceRow, SH.MaxCountConstraintComponent, SH.Violation) in results


def test_fact_endpoints_are_processes_and_citations_resolve(profile):
    graph, shapes = profile
    broken = graph + Graph()
    broken.set((PUBLIC_FACT, DSBP.factObject, WEEKLY))
    missing_record = DSBP["source/missing-record"]
    broken.add((PUBLIC_FACT, DCTERMS.source, missing_record))
    broken.add((PUBLIC_FACT, DSBP.evidenceSource, missing_record))
    actual = violations(broken, shapes)
    assert (PUBLIC_FACT, SHP["CanonicalFact-factObject"], DSBP.factObject, SH.NodeConstraintComponent,
            SH.Violation) in actual
    assert (missing_record, SHP.CitedSource, None, SH.ClassConstraintComponent, SH.Violation) in actual
    source = property_shape(shapes, SHP.CanonicalFact, DSBP.evidenceSource)
    assert (PUBLIC_FACT, source, DSBP.evidenceSource, SH.NodeConstraintComponent, SH.Violation) in actual


def test_depth_notation_and_legacy_identifiers(profile):
    graph, shapes = profile
    roots = [subject for subject, level in graph.subject_objects(DSBP.taxonomyLevel) if int(level) == 0]
    nonroot = graph.value(RISK_CLOSE, SKOS.broader, any=False)
    assert nonroot is not None and graph.value(nonroot, SKOS.broader, any=False) is not None
    broken = graph + Graph()
    broken.remove((RISK_CLOSE, SKOS.broader, None))
    broken.add((roots[0], SKOS.broader, RISK_CLOSE))
    broken.set((nonroot, DSBP.taxonomyLevel, Literal(6)))
    broken.set((OTHER_PROCESS, SKOS.notation, graph.value(RISK_CLOSE, SKOS.notation)))
    broken.add((core_stage.PREDECESSOR_HEADER, RDFS.isDefinedBy, SCHEME))
    okay, report, text = validate(broken, shacl_graph=shapes)
    assert not okay, text
    findings = {(report.value(result, SH.value), str(report.value(result, SH.resultMessage)))
                for result in report.subjects(SH.sourceShape, SHP.CoreHeader)
                if (result, SH.focusNode, SCHEME) in report
                and (result, SH.sourceConstraintComponent, SH.SPARQLConstraintComponent) in report
                and (result, SH.resultSeverity, SH.Violation) in report
                and report.value(result, SH.resultPath) is None}
    for node in (RISK_CLOSE, roots[0], nonroot):
        assert (node, "Level zero has no parent. Each other level follows its parent's level.") in findings
    assert (OTHER_PROCESS, "The neutral notation is the final segment of the process IRI.") in findings
    assert any(message == "Core triples use no predecessor ontology IRI." for _, message in findings)


def test_untyped_fact_is_detected_even_without_the_direct_triple(profile):
    graph, shapes = profile
    broken = graph + Graph()
    triple = tuple(graph.value(PUBLIC_FACT, predicate, any=False) for predicate in (
        DSBP.factSubject, DSBP.factPredicate, DSBP.factObject,
    ))
    broken.remove(triple)
    broken.remove((PUBLIC_FACT, RDF.type, DSBP.CanonicalFact))
    assert (PUBLIC_FACT, SHP.CanonicalFact, None, SH.ClassConstraintComponent, SH.Violation) in violations(broken, shapes)


def test_canonical_fact_requires_one_direct_triple_and_the_reverse(profile):
    graph, shapes = profile
    triple = tuple(graph.value(PUBLIC_FACT, predicate, any=False) for predicate in (
        DSBP.factSubject, DSBP.factPredicate, DSBP.factObject,
    ))
    broken = graph + Graph()
    broken.remove(triple)
    assert (PUBLIC_FACT, SHP.CanonicalFact, None, SH.SPARQLConstraintComponent,
            SH.Violation) in violations(broken, shapes, sparql=SHP["CanonicalFact-hasDirectTriple"])

    broken = graph + Graph()
    broken.remove((PUBLIC_FACT, None, None))
    actual = violations(broken, shapes, sparql=SHP["CanonicalTriple-hasOneFact"], value=triple[2])
    assert (triple[0], SHP.CanonicalTriple, None, SH.SPARQLConstraintComponent, SH.Violation) in actual

    for typed in (True, False):
        broken = graph + Graph()
        for predicate, obj in graph.predicate_objects(PUBLIC_FACT):
            if typed or predicate != RDF.type:
                broken.add((DSBP["fact/duplicate-for-test"], predicate, obj))
        assert (triple[0], SHP.CanonicalTriple, None, SH.SPARQLConstraintComponent,
                SH.Violation) in violations(broken, shapes, sparql=SHP["CanonicalTriple-noSecondFact"], value=triple[2])


def test_core_cardinalities_and_code_lists_are_covered(tmp_path, profile):
    graph, _ = profile
    staged = tmp_path / "core.ttl"
    graph.serialize(staged, format="turtle")
    scripts = REPO / "skills/ontology/scripts"
    for name, suffix in (
        ("check_cardinality.py", []),
        ("check_code_lists.py", [str(HERE / "illustration.ttl"), "--not-code-list", str(SCHEME)]),
    ):
        result = subprocess.run([sys.executable, str(scripts / name), "--shapes", str(SHAPES),
                                 "--data", str(staged), *suffix], capture_output=True, text=True)
        assert result.returncode == 0, result.stdout + result.stderr


# The continuing Step 9 checks, plus the Core business domain check. The
# predecessor sequenceScope and ScopeUnits terms were retired in DSBP-DEC-0097.
@pytest.mark.parametrize(("property_name", "scheme_name"), [
    ("apqcMappingDecision", "ApqcMappingDecision"),
    ("businessDomain", "BusinessDomain"),
    ("cadence", "Cadence"),
    ("conceptKind", "ConceptKind"),
    ("evidenceBasis", "EvidenceBases"),
    ("governanceStatus", "GovernanceStatus"),
    ("holdStatus", "HoldStatus"),
    ("lifecycleStatus", "LifecycleStatus"),
    ("operatingMode", "OperatingMode"),
    ("planningLevel", "PlanningLevel"),
    ("raciLevel", "RaciLevel"),
])
def test_controlled_values_target_objects_and_use_the_right_scheme(profile, property_name, scheme_name):
    core, shapes = profile
    data = core
    if property_name == "raciLevel":
        directory = PROJECT / "ontology/organization"
        data = Graph().parse(directory / "organization.ttl")
        shapes = Graph().parse(directory / "organization-shapes.ttl")
    predicate, scheme = DSBP[property_name], DSBP[scheme_name]
    assert (scheme, RDF.type, SKOS.ConceptScheme) in data
    target, = shapes.subjects(SH.targetObjectsOf, predicate)
    membership = property_shape(shapes, target, SKOS.inScheme)
    assert set(shapes.objects(membership, SH.hasValue)) == {scheme}

    owner = Namespace("https://example.org/controlled-values/").record
    isolated = Graph()
    member = next(data.subjects(SKOS.inScheme, scheme))
    isolated += (triple for triple in data if triple[0] == member)
    isolated.add((owner, predicate, member))
    options = {"shacl_graph": shapes, "inference": "none"}
    ok, _, message = validate(isolated, focus_nodes=[str(member)], **options)
    assert ok, message

    other = DSBP["cadence/weekly"] if scheme != DSBP.Cadence else DSBP["planning-level/strategic"]
    other_scheme = DSBP.Cadence if scheme != DSBP.Cadence else DSBP.PlanningLevel
    assert (other, SKOS.inScheme, other_scheme) in core
    isolated.set((owner, predicate, other))
    isolated.add((other, SKOS.inScheme, other_scheme))
    ok, report, message = validate(isolated, focus_nodes=[str(other)], **options)
    assert not ok, message
    assert any((result, SH.focusNode, other) in report
               and (result, SH.sourceShape, membership) in report
               and (result, SH.resultPath, SKOS.inScheme) in report
               and (result, SH.sourceConstraintComponent, SH.HasValueConstraintComponent) in report
               and (result, SH.resultSeverity, SH.Violation) in report
               for result in report.subjects(RDF.type, SH.ValidationResult))


def test_training_addition_is_refused_by_the_ordinary_core_build():
    working = Graph()
    working.add((SCHEME, RDF.type, OWL.Ontology))
    note = (OTHER_PROCESS, SKOS.changeNote, Literal("Core intake decision TRAINING-7.", lang="en"))
    working.add(note)
    with pytest.raises(ValueError, match="only in a disposable Core rehearsal"):
        core_stage.prepare_core(working)
    assert note in core_stage.prepare_core(working, rehearsal=True)
