"""Rehearse changes to fictional deployment records against the working ontology."""

from csv import DictReader
from pathlib import Path
from runpy import run_path

from rdflib import Graph, Literal, Namespace, RDF, URIRef
from rdflib.collection import Collection
from rdflib.namespace import DCTERMS, ORG, OWL, RDFS, SH, SKOS

from ds_business_process.intake import compare_process_responsibility, process_responsibility
from ds_business_process.intake.check_module_draft import validate_draft_shapes


PROJECT = Path(__file__).resolve().parents[2]
DS = Namespace("https://w3id.org/ds-bp/ontology/")
EX = Namespace("https://example.org/ds-bp/training/")
DPROD = Namespace("https://www.omg.org/spec/DPROD/")
PROCESS = DS["process/DSBP-P-000128"]


def module(name):
    folder = PROJECT / "ontology" / name
    return Graph().parse(folder / f"{name}.ttl"), Graph().parse(folder / f"{name}-shapes.ttl")


def question(data, name):
    query = PROJECT / "regression/queries" / name
    return list(data.query(query.read_text(encoding="utf-8")))


def test_retire_a_role_and_reassign_its_current_responsibility():
    data, shapes = module("organization")
    core, _ = module("core")
    assert (PROCESS, RDF.type, SKOS.Concept) in core
    data += core
    for role, label in ((EX.oldRole, "Sample planning analyst"), (EX.successor, "Sample planning lead")):
        data.add((role, RDF.type, ORG.Role))
        data.add((role, SKOS.prefLabel, Literal(label, lang="en")))
        data.add((role, SKOS.definition, Literal("A fictional role in the update exercise.", lang="en")))
        data.add((role, DCTERMS.source, EX.reviewRecord))
    for predicate, value in (
        (RDF.type, DS.ResponsibilityAssignment),
        (DS.forProcess, PROCESS),
        (DS.assignedRole, EX.oldRole),
        (DS.raciLevel, DS["raci-level/accountable"]),
        (DCTERMS.source, EX.reviewRecord),
    ):
        data.add((EX.assignment, predicate, value))

    assert validate_draft_shapes(data, shapes)[0]
    old_role = set(data.predicate_objects(EX.oldRole))
    assert {row.role for row in question(data, "q03a-raci.rq") if row.process == PROCESS} == {EX.oldRole}
    data.add((EX.oldRole, OWL.deprecated, Literal(True)))
    data.add((EX.oldRole, DCTERMS.isReplacedBy, EX.successor))

    conforms, report, _ = validate_draft_shapes(data, shapes)
    assert not conforms
    assert EX.assignment in report.objects(None, SH.focusNode)
    data.set((EX.assignment, DS.assignedRole, EX.successor))

    assert validate_draft_shapes(data, shapes)[0]
    assert old_role <= set(data.predicate_objects(EX.oldRole))
    assert tuple(data.objects(EX.oldRole, DCTERMS.isReplacedBy)) == (EX.successor,)
    assert tuple(data.objects(EX.assignment, DS.forProcess)) == (PROCESS,)
    assert {row.role for row in question(data, "q03a-raci.rq") if row.process == PROCESS} == {EX.successor}


def test_rehearse_a_new_system_kind_and_review_the_shape_change():
    data, shapes = module("system")
    core, _ = module("core")
    data += core
    data.add((EX.system, RDF.type, DS.System))
    data.add((EX.system, SKOS.prefLabel, Literal("Sample operations gateway", lang="en")))
    data.add((EX.system, DS.systemKind, DS["system-kind/application"]))
    assert validate_draft_shapes(data, shapes)[0]
    before = set(data.predicate_objects(EX.system))

    data.add((EX.gatewayKind, RDF.type, SKOS.Concept))
    data.add((EX.gatewayKind, SKOS.inScheme, DS.SystemKind))
    data.add((DS.SystemKind, SKOS.hasTopConcept, EX.gatewayKind))
    data.add((EX.gatewayKind, SKOS.prefLabel, Literal("Sample gateway kind", lang="en")))
    data.add((EX.gatewayKind, SKOS.definition, Literal("An illustrative kind for the update exercise.", lang="en")))
    data.add((EX.gatewayKind, DCTERMS.source, EX.reviewRecord))
    data.set((EX.system, DS.systemKind, EX.gatewayKind))

    conforms, report, _ = validate_draft_shapes(data, shapes)
    assert not conforms
    assert SH.InConstraintComponent in report.objects(None, SH.sourceConstraintComponent)
    kind_shape = URIRef(f"{DS}modules/system/shapes/System-systemKind")
    allowed = Collection(shapes, shapes.value(kind_shape, SH["in"]))
    allowed.append(EX.gatewayKind)

    assert validate_draft_shapes(data, shapes)[0]
    assert set(data.predicate_objects(EX.system)) == (
        before - {(DS.systemKind, DS["system-kind/application"])} | {(DS.systemKind, EX.gatewayKind)}
    )


def test_move_a_catalog_entry_to_a_local_portfolio_without_changing_its_id():
    data, shapes = module("data-product")
    core, _ = module("core")
    assert (PROCESS, RDF.type, SKOS.Concept) in core
    data += core
    for product in (EX.entry, EX.independentProduct):
        data.add((product, RDF.type, DPROD.DataProduct))
        data.add((product, DPROD.domain, EX.operationsDomain))
    data.add((EX.entry, DCTERMS.title, Literal("Sample operations catalogue entry")))
    data.add((EX.entry, DCTERMS.source, EX.reviewRecord))
    data.add((PROCESS, DS.produces, EX.entry))

    query = "q59a-declared-input-status-domain.rq"
    assert validate_draft_shapes(data, shapes)[0]
    assert {row.product for row in question(data, query)} == {EX.entry, EX.independentProduct}

    data.remove((EX.entry, RDF.type, DPROD.DataProduct))
    data.add((EX.Portfolio, RDF.type, OWL.Class))
    data.add((EX.portfolioDomain, RDF.type, OWL.ObjectProperty))
    data.add((EX.portfolioDomain, RDFS.domain, EX.Portfolio))
    data.add((EX.entry, RDF.type, EX.Portfolio))
    data.remove((EX.entry, DPROD.domain, EX.operationsDomain))
    data.add((EX.entry, EX.portfolioDomain, EX.operationsDomain))
    conforms, report, _ = validate_draft_shapes(data, shapes)
    assert not conforms
    assert SH.ClassConstraintComponent in report.objects(None, SH.sourceConstraintComponent)
    data.remove((PROCESS, DS.produces, EX.entry))
    shapes.parse(PROJECT / "intake/examples/updates/portfolio-shape.ttl")

    assert validate_draft_shapes(data, shapes)[0]
    missing_domain = data - Graph().add((EX.entry, EX.portfolioDomain, EX.operationsDomain))
    conforms, report, _ = validate_draft_shapes(missing_domain, shapes)
    assert not conforms and EX.entry in report.objects(None, SH.focusNode)
    assert SH.MinCountConstraintComponent in report.objects(None, SH.sourceConstraintComponent)
    assert {row.product for row in question(data, query)} == {EX.independentProduct}
    assert tuple(data.subjects(RDF.type, EX.Portfolio)) == (EX.entry,)
    assert tuple(data.objects(EX.entry, DCTERMS.title)) == (Literal("Sample operations catalogue entry"),)
    assert tuple(data.objects(EX.entry, DCTERMS.source)) == (EX.reviewRecord,)


def test_stage_two_roles_for_the_same_process_and_recover_the_request():
    reference, shapes = module("organization")
    core, _ = module("core")
    assert (PROCESS, RDF.type, SKOS.Concept) in core
    reference += core
    deployment = Graph()
    deployment.add((EX.reviewRecord, RDF.type, DCTERMS.BibliographicResource))
    request = {"form": "process-map-request", "answers": {
        "P1": ["Sample planner", "Sample reviewer", str(PROCESS)],
        "P2": ["@role", "@role"],
        "P5": ["@new-roles"],
        "P5.detail": "Sample planner: Plans the sample work.\nSample reviewer: Reviews the sample plan.",
        "P6": [f"{PROCESS}, Sample planner, responsible", f"{PROCESS}, Sample reviewer, consulted"],
        "P7": [str(EX.reviewRecord)],
    }}
    additions = process_responsibility.proposal(reference, deployment, str(EX), request)
    after = deployment + additions
    assert validate_draft_shapes(reference + after, shapes)[0]

    expected = {
        (EX["role/sample-planner"], DS["raci-level/responsible"]),
        (EX["role/sample-reviewer"], DS["raci-level/consulted"]),
    }
    assert {(row.role, row.level) for row in question(reference + after, "q03a-raci.rq") if row.process == PROCESS} == expected
    recovered = compare_process_responsibility.recover(reference, deployment, after, str(EX))
    assert set(recovered["roles"]) == {str(role) for role, _ in expected}
    assert set(recovered["answers"]["P6"]) == {
        f"{PROCESS},{role},{str(level).rsplit('/', 1)[-1]}" for role, level in expected
    }


def test_add_a_controlled_domain_list_and_check_membership():
    data, kpi_shapes = module("kpi")
    core, _ = module("core")
    stage = PROJECT / "batches/B70-core-release-shapes/stage_core.py"
    party, _ = module("party")
    data += run_path(str(stage))["prepare_core"](core) + party
    domain_list = PROJECT / "intake/examples/updates/domains.csv"
    with domain_list.open(encoding="utf-8", newline="") as stream:
        rows = list(DictReader(stream))
    data.add((EX.DataDomains, RDF.type, SKOS.ConceptScheme))
    data.add((EX.DataDomain, RDF.type, OWL.Class))
    data.add((EX.dataDomain, RDF.type, OWL.ObjectProperty))
    data.add((EX.dataDomain, RDFS.domain, DS.MeasureDefinition))
    data.add((EX.dataDomain, RDFS.range, EX.DataDomain))
    data.add((EX.dataDomain, RDFS.label, Literal("sample data domain", lang="en")))
    data.add((EX.dataDomain, SKOS.definition, Literal("Links a measure to a domain from the training list.", lang="en")))
    data.add((EX.dataDomain, DCTERMS.source, EX.domainReview))
    for row in rows:
        domain = EX[row["id"]]
        data.add((domain, RDF.type, SKOS.Concept))
        data.add((domain, RDF.type, EX.DataDomain))
        data.add((domain, SKOS.inScheme, EX.DataDomains))
        data.add((domain, SKOS.notation, Literal(row["id"])))
        data.add((domain, SKOS.prefLabel, Literal(row["label"], lang="en")))
        data.add((domain, SKOS.definition, Literal(row["definition"], lang="en")))
        data.add((domain, DCTERMS.source, EX.domainReview))

    training = PROJECT / "intake/examples/updates"
    shapes = kpi_shapes + Graph().parse(training / "domain-shapes.ttl")
    measure = DS["measure/DSBP-M-000003"]
    assert (measure, RDF.type, DS.MeasureDefinition) in data
    assert validate_draft_shapes(data, shapes, advanced=True)[0]
    data.add((measure, EX.dataDomain, EX["yard-stock"]))
    assert validate_draft_shapes(data, shapes, advanced=True)[0]
    query = (training / "domains.rq").read_text(encoding="utf-8")
    assert {(str(row.domain), str(row.label), str(row.definition)) for row in data.query(query)} == {
        (str(EX[row["id"]]), row["label"], row["definition"]) for row in rows
    }
    assert len(rows) == 2

    data.add((EX.otherScheme, RDF.type, SKOS.ConceptScheme))
    data.add((EX.otherDomain, RDF.type, EX.DataDomain))
    data.add((EX.otherDomain, RDF.type, SKOS.Concept))
    data.add((EX.otherDomain, SKOS.inScheme, EX.otherScheme))
    data.set((measure, EX.dataDomain, EX.otherDomain))
    conforms, report, _ = validate_draft_shapes(data, shapes, advanced=True)
    assert not conforms
    link_results = set(report.subjects(SH.focusNode, measure)) & set(
        report.subjects(SH.sourceConstraintComponent, SH.NodeConstraintComponent)
    )
    assert any(
        (result, SH.resultPath, EX.dataDomain) in report
        and any(
            (detail, SH.sourceConstraintComponent, SH.HasValueConstraintComponent) in report
            for detail in report.transitive_objects(result, SH.detail)
        )
        for result in link_results
    )
