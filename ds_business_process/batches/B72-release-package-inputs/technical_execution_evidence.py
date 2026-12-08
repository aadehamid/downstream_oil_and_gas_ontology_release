"""Record explicitly reviewed Technical Graph runs, versions and observations."""

from datetime import datetime, timezone
from urllib.parse import quote

from rdflib import Literal
from rdflib.namespace import DCTERMS, PROV, RDF, RDFS, SKOS, XSD

from technical_deployment_mapping import BUILDER_ID, DS, observed_asset, reference_iri, string_rows


COMPLETED = DS["run-status/completed"]
FIELDS = {
    "source_databases": ({"id", "system"}, {"assets"}),
    "versions": ({"id"}, {"asset", "database"}),
    "runs": ({"id", "builder", "status"}, {"ended_at", "outputs"}),
    "derivations": ({"id", "input", "output", "run"}, set()),
    "checks": ({"id"}, {"asset", "database"}),
    "observations": ({"id", "check", "version", "run", "result"}, {"severity", "observed_at"}),
    "reports": ({"id", "version", "measure"}, set()),
}


def index_records(runtime, family, deployment):
    records = {}
    required, optional = FIELDS[family]
    rows = runtime.get(family, [])
    if not isinstance(rows, list) or any(
        not isinstance(row, dict) or not required <= set(row) <= required | optional for row in rows
    ):
        raise ValueError(f"Runtime {family} records must have the required profile fields.")
    for row in rows:
        for key, value in row.items():
            if key == "builder":
                string_rows([value], set(BUILDER_ID), "runtime builder")
            elif key == "outputs":
                if not isinstance(value, list) or any(not isinstance(item, str) or not item.strip() for item in value):
                    raise ValueError("Recorded run outputs must be a list of version IDs.")
            elif key == "assets":
                if not isinstance(value, list) or any(not isinstance(item, str) or not item.strip() for item in value):
                    raise ValueError("Recorded source database assets must be a list of inventory names.")
            elif not isinstance(value, str) or not value.strip():
                raise ValueError(f"Runtime {family} records require a nonempty string in {key}.")
        identifier = row["id"]
        if not isinstance(identifier, str) or not identifier.strip() or identifier in records:
            raise ValueError(f"Each runtime {family} record needs a unique ID.")
        records[identifier] = (deployment[f"runtime/{family}/{quote(identifier, safe='')}"], row)
    return records


def required_record(records, identifier, family):
    if identifier not in records:
        raise ValueError(f"The reviewed record refers to an unrecorded {family}: {identifier}.")
    return records[identifier][0]


def concept(value, scheme, reference):
    iri = reference_iri(value, reference)
    if (iri, RDF.type, SKOS.Concept) not in reference or (iri, SKOS.inScheme, scheme) not in reference:
        raise ValueError(f"The recorded value must belong to {scheme}.")
    return iri


def add_time(graph, subject, predicate, value):
    timestamp = datetime.fromisoformat(value)
    if timestamp.utcoffset() is None:
        raise ValueError("A recorded runtime timestamp requires an explicit UTC offset.")
    graph.add((subject, predicate, Literal(timestamp.astimezone(timezone.utc), datatype=XSD.dateTime)))


def source_system(value, selection, deployment, graph):
    system = reference_iri(value, selection.graph)
    if (system, RDF.type, DS.System) in selection.graph:
        return system
    design = selection.design_graph
    if (design is None or not str(system).startswith(str(deployment["systems/"]))
            or (system, RDF.type, DS.System) not in design):
        raise ValueError("A source database requires an active System in the reference or reviewed deployment design.")
    reference_iri(value, design)
    labels = set(design.objects(system, SKOS.prefLabel))
    kinds = set(design.objects(system, DS.systemKind))
    if (len(labels) != 1 or any(not isinstance(label, Literal) or label.language != "en"
                                or not str(label).strip() for label in labels)
            or len(kinds) != 1 or not kinds <= {DS["system-kind/application"], DS["system-kind/office-tool"]}):
        raise ValueError("A reviewed deployment System needs one English name and a reference system kind.")
    graph.add((system, RDF.type, DS.System))
    graph.add((system, SKOS.prefLabel, next(iter(labels))))
    graph.add((system, DS.systemKind, next(iter(kinds))))
    return system


def add_source_databases(runtime, assets, selection, deployment, graph):
    databases = index_records(runtime, "source_databases", deployment)
    for node, row in databases.values():
        system = source_system(row["system"], selection, deployment, graph)
        graph.add((node, RDF.type, DS.SourceDatabase))
        graph.add((node, DS.standsFor, system))
        graph.add((node, DCTERMS.identifier, Literal(row["id"])))
        for name in row.get("assets", []):
            graph.add((observed_asset(assets, name), DCTERMS.isPartOf, node))
    return databases


def runtime_asset(row, assets, databases):
    if ("asset" in row) == ("database" in row):
        raise ValueError("A runtime version or check requires exactly one inventory asset or source database.")
    if "database" in row:
        return required_record(databases, row["database"], "source database")
    return observed_asset(assets, row["asset"])


def add_runtime(runtime, assets, plans, selection, deployment, graph):
    if not isinstance(runtime, dict) or set(runtime) - set(FIELDS):
        raise ValueError("The reviewed runtime evidence has an unknown field.")

    reference = selection.graph
    databases = add_source_databases(runtime, assets, selection, deployment, graph)
    versions = index_records(runtime, "versions", deployment)
    version_assets = {}
    for node, row in versions.values():
        asset = runtime_asset(row, assets, databases)
        version_assets[node] = asset
        graph.add((node, RDF.type, PROV.Entity))
        graph.add((node, DS.versionOf, asset))
        graph.add((node, DCTERMS.identifier, Literal(row["id"])))

    runs = index_records(runtime, "runs", deployment)
    generated = {}
    for node, row in runs.values():
        plan = plans.plan(row["builder"], historical=True)
        status = concept(row["status"], DS.RunStatuses, reference)
        ended = row.get("ended_at")
        if status == COMPLETED and ended is None:
            raise ValueError("A completed builder run requires its recorded end time.")
        if ended is not None:
            add_time(graph, node, PROV.endedAtTime, ended)
        graph.add((node, RDF.type, PROV.Activity))
        graph.add((node, DS.runStatus, status))
        graph.add((node, DCTERMS.identifier, Literal(row["id"])))
        association = deployment[f"runtime/association/{quote(row['id'], safe='')}"]
        graph.add((node, PROV.qualifiedAssociation, association))
        graph.add((association, RDF.type, PROV.Association))
        graph.add((association, PROV.hadPlan, plan))
        outputs = row.get("outputs", [])
        for identifier in outputs:
            version = required_record(versions, identifier, "output version")
            if version in generated:
                raise ValueError("An exact output version may identify only one generating run.")
            generated[version] = node
            graph.add((version, PROV.wasGeneratedBy, node))

    derivation_rows = index_records(runtime, "derivations", deployment)
    pairs = set()
    for qualification, row in derivation_rows.values():
        output = required_record(versions, row["output"], "output version")
        source = required_record(versions, row["input"], "input version")
        run = required_record(runs, row["run"], "derivation run")
        if generated.get(output) != run:
            raise ValueError("A recorded derivation must name the output version's generating run.")
        pairs.add((output, source))
        graph.add((output, PROV.wasDerivedFrom, source))
        graph.add((output, PROV.qualifiedDerivation, qualification))
        graph.add((qualification, RDF.type, PROV.Derivation))
        graph.add((qualification, PROV.entity, source))
        graph.add((qualification, PROV.hadActivity, run))
    if any(output in graph.transitive_objects(source, PROV.wasDerivedFrom) for output, source in pairs):
        raise ValueError("Reviewed version derivations contain a cycle.")

    add_checks(runtime, assets, databases, version_assets, versions, runs, reference, deployment, graph)
    for record, row in index_records(runtime, "reports", deployment).values():
        measure = reference_iri(row["measure"], reference)
        if (measure, RDF.type, DS.MeasureDefinition) not in reference:
            raise ValueError("A reported measure requires an active measure definition.")
        version = required_record(versions, row["version"], "reported version")
        graph.add((record, RDF.type, DS.ReportedMeasure))
        graph.add((record, DS.reportsMeasure, measure))
        graph.add((record, DS.reportedVersion, version))


def add_checks(runtime, assets, databases, version_assets, versions, runs, reference, deployment, graph):
    checks = index_records(runtime, "checks", deployment)
    check_assets = {}
    for node, row in checks.values():
        asset = runtime_asset(row, assets, databases)
        check_assets[node] = asset
        graph.add((node, RDF.type, DS.QualityCheck))
        graph.add((node, RDFS.label, Literal(row["id"])))
        graph.add((node, DS.checks, asset))
    for record, row in index_records(runtime, "observations", deployment).values():
        check = required_record(checks, row["check"], "quality check")
        version = required_record(versions, row["version"], "checked version")
        run = required_record(runs, row["run"], "evaluating run")
        if check_assets[check] != version_assets[version]:
            raise ValueError("A check observation must refer to a version of the checked asset.")
        outcome = concept(row["result"], DS.CheckResults, reference)
        graph.add((record, RDF.type, DS.CheckObservation))
        graph.add((record, DS.evaluates, check))
        graph.add((record, DS.forVersion, version))
        graph.add((record, DS.inRun, run))
        graph.add((record, DS.checkResult, outcome))
        if row.get("severity") is not None:
            severity = concept(row["severity"], DS.CheckSeverities, reference)
            graph.add((record, DS.severity, severity))
        if row.get("observed_at") is not None:
            add_time(graph, record, DS.observedAt, row["observed_at"])
