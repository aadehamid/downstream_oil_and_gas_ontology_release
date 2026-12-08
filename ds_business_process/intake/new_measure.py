"""Prepare a new reference measure for review using a signed intake and author evidence."""

from datetime import date
from hashlib import sha256
import json
import re

from rdflib import URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, SKOS

from ds_business_process.intake import approval, build_picklists, classification, request_validation, rules
from ds_business_process.intake.build_picklists import DS
from ds_business_process.validation.dsbp_checks import require_public_bibliography


def one(answers, key, *, optional=False):
    values = rules.values(answers, key)
    if optional and not values:
        return ""
    if len(values) != 1:
        raise ValueError(f"The new measure needs one answer to {key}.")
    return values[0]


def text(record, field):
    value = record[field]
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"The authoring record needs text for {field}.")
    return value.strip()


def choice(graph, identifier, scheme):
    term = URIRef(identifier)
    if (term, SKOS.inScheme, scheme) not in graph or (term, OWL.deprecated, None) in graph:
        raise ValueError(f"{identifier} is not a current choice in {scheme}.")
    return identifier


def read_authoring(raw, graph):
    author = json.loads(raw, object_pairs_hook=approval.unique_fields)
    fields = {"format", "construction", "additivity", "additivityReason", "components", "sources", "populationSource"}
    if (not isinstance(author, dict) or set(author) - {"distinctions"} != fields
            or type(author["format"]) is not int or author["format"] != 1):
        raise ValueError("Use a format 1 new measure authoring record with construction, additivity, additivityReason, "
                         "components, sources and populationSource.")
    construction = text(author, "construction")
    additivity = text(author, "additivity")
    choice(graph, str(DS[f"construction-kind/{construction}"]), DS.ConstructionKind)
    choice(graph, str(DS[f"additivity/{additivity}"]), DS.Additivity)
    if construction == "ratio" and additivity != "non-additive":
        raise ValueError("A ratio must be non-additive.")
    if not isinstance(author["components"], list):
        raise ValueError("Use a list of component records.")
    components = []
    for row in author["components"]:
        if not isinstance(row, dict) or set(row) not in ({"role", "label"}, {"role", "measure"}):
            raise ValueError("Each component needs a role and either a label or an existing measure IRI.")
        role = text(row, "role")
        choice(graph, str(DS[f"component-role/{role}"]), DS.ComponentRole)
        field = "label" if "label" in row else "measure"
        value = text(row, field)
        if field == "measure" and ((URIRef(value), RDF.type, DS.MeasureDefinition) not in graph or
                                  (URIRef(value), OWL.deprecated, None) in graph):
            raise ValueError(f"Component measure is absent or deprecated: {value}.")
        component = {"role": role, field: value}
        if component in components:
            raise ValueError("The authoring record repeats a component.")
        components.append(component)
    roles = sorted(row["role"] for row in components)
    if ((construction == "base" and roles)
            or (construction == "aggregate" and roles != ["aggregated-input"])
            or (construction == "ratio" and roles != ["denominator", "numerator"])
            or (construction == "derived" and (len(roles) < 2 or "aggregated-input" in roles
                                                or roles == ["denominator", "numerator"]))):
        raise ValueError(f"The component roles do not match the {construction} construction.")
    if not isinstance(author["sources"], list) or not author["sources"]:
        raise ValueError("Record at least one public source passage.")
    evidence = []
    fields = {"source", "locator", "passage", "accessDate"}
    for row in author["sources"]:
        if not isinstance(row, dict) or set(row) != fields:
            raise ValueError("Each source passage needs a source IRI, locator, passage and accessDate.")
        passage = {field: text(row, field) for field in sorted(fields)}
        access = passage["accessDate"]
        try:
            valid_date = date.fromisoformat(access).isoformat() == access
        except ValueError:
            valid_date = False
        if not valid_date:
            raise ValueError("Use YYYY-MM-DD for the source access date.")
        evidence.append(passage)
    citations = {row["source"] for row in evidence}
    if len(citations) != len(evidence):
        raise ValueError("Record one evidence entry for each source.")
    population_source = text(author, "populationSource")
    if population_source not in citations:
        raise ValueError("The population source must name a recorded source passage.")
    distinctions = author.get("distinctions", [])
    if not isinstance(distinctions, list):
        raise ValueError("Record distinctions as a list of measure notes.")
    required = {"measure", "newNote", "existingNote"}
    for row in distinctions:
        if not isinstance(row, dict) or set(row) != required:
            raise ValueError("Each distinction needs a measure IRI and notes for both measures.")
    distinctions = [{field: text(row, field) for field in sorted(required)} for row in distinctions]
    if len({row["measure"] for row in distinctions}) != len(distinctions):
        raise ValueError("Record only one distinction for each nearby measure.")
    return {"construction": construction, "additivity": additivity, "components": components,
            "additivityReason": text(author, "additivityReason"), "definitionEvidence": evidence,
            "populationSource": population_source, "distinctions": distinctions}


def validate_sources(source, packages, graph, passages, answers):
    required = set(rules.real_values(answers, "3.5"))
    citations = {row["source"] for row in passages}
    locator = one(answers, "3.5.detail")
    extras = citations - required
    if "@new-document" in rules.values(answers, "3.5"):
        recorded = set()
        for url in re.findall(r'https?://[^\s<>"]+', locator):
            url = url.rstrip(".,;")
            if url.endswith(")") and url.count(")") > url.count("("):
                url = url[:-1]
            recorded.add(url)
        if not extras or not extras <= recorded:
            raise ValueError("Any source absent from the pick list must be named by URL in the signed 3.5 detail.")
        if not recorded <= citations:
            raise ValueError("Supply a passage for every source URL in the signed 3.5 detail.")
    elif extras:
        raise ValueError("The authoring evidence adds a source the signed intake did not identify.")
    if not required <= citations:
        raise ValueError("Supply the passage for each public source selected in 3.5.")

    dependencies = {"kpi": graph}
    for name in ("core", "party"):
        if name in packages:
            dependencies[name] = build_picklists.read_graph(source, packages[name])
    for row in passages:
        citation = URIRef(row["source"])
        owners = [(name, candidate) for name, candidate in dependencies.items()
                  if (citation, RDF.type, DCTERMS.BibliographicResource) in candidate]
        if len(owners) != 1:
            raise ValueError("Each source needs one public bibliography owner in the selected KPI dependencies.")
        owner, bibliography = owners[0]
        require_public_bibliography(bibliography, citation)
        if (citation, OWL.deprecated, None) in bibliography:
            raise ValueError("Choose a current public bibliography record for the new measure.")
        row["sourceOwner"] = owner


def build(source, cat, selection, intake, authoring_bytes):
    answers = intake.answers
    if intake.form != "kpi-intake" or intake.example_of or rules.values(answers, "4.1") != ["yes"]:
        raise ValueError("Use a new KPI intake form for an actual measure request.")
    signers = {item["id"]: cat.meaning(item, intake.form) for item in cat.signers(intake.form)
               if item["id"] in intake.sign_offs and intake.sign_offs[item["id"]].get("name", "").strip()}
    required = {"data-owner", "domain-confirmation", "architect"}
    if not required <= signers.keys() <= required | {"domain-owner"}:
        raise ValueError("A new measure needs Data Owner, Domain Owner and Architect sign-off.")
    approval.require_signed_form(intake.as_dict(), signers)
    packages = {row["module"]: row for row in selection["inputs"]}
    if not {"kpi", "core"} <= packages.keys():
        raise ValueError("The selected packages need KPI and core for new measures.")
    graph = build_picklists.read_graph(source, packages["kpi"])
    authoring = read_authoring(authoring_bytes, graph)

    validate_sources(source, packages, graph, authoring["definitionEvidence"], answers)
    distinctions = {row["measure"] for row in authoring["distinctions"]}
    if distinctions != set(rules.real_values(answers, "5.2")) or any(
            (URIRef(measure), RDF.type, DS.MeasureDefinition) not in graph for measure in distinctions):
        raise ValueError("Author both scope notes for every existing measure selected in 5.2.")

    nature = choice(graph, one(answers, classification.MEASURE_NATURE), DS.MeasureNature)
    direction = one(answers, classification.DIRECTION, optional=True)
    if direction:
        choice(graph, direction, DS.Direction)
    roles = []
    seen = set()
    reasons = rules.positions(answers, classification.ROLE_REASONS)
    for index, role in enumerate(rules.positions(answers, classification.MEASURE_ROLES)):
        if not role:
            continue
        choice(graph, role, DS.MeasureRole)
        if role in seen or index >= len(reasons) or not reasons[index]:
            raise ValueError("Each role needs one separate reason.")
        roles.append({"role": role, "reason": reasons[index]})
        seen.add(role)
    if not roles:
        raise ValueError("The measure needs at least one role.")
    name = one(answers, "2.1")
    key = request_validation.slug(name)
    if not key:
        raise ValueError("The measure name needs a letter or digit to form its source key.")
    measured = one(answers, classification.MEASURED_PROCESS)
    context = rules.real_values(answers, "1.3" if rules.values(answers, "1.3") else "1.2")
    informs = sorted(set(context + rules.real_values(answers, "6.2")))
    if measured in informs:
        raise ValueError("The measured process cannot also be an explicit process the measure informs.")
    aliases = rules.values(answers, "5.1")
    names = [name, *aliases]
    if len({label.casefold() for label in names}) != len(names):
        raise ValueError("The preferred name and aliases must be distinct.")
    existing = {str(label).casefold() for measure in graph.subjects(RDF.type, DS.MeasureDefinition)
                for predicate in (SKOS.prefLabel, SKOS.altLabel) for label in graph.objects(measure, predicate)}
    if existing.intersection(label.casefold() for label in names):
        raise ValueError("A measure already uses the proposed name or alias.")
    return {
        "kind": "new-measure", "route": "minor", "module": "kpi", "sourceKey": key,
        "moduleGraphSha256": packages["kpi"]["sha256"], "authoringSha256": sha256(authoring_bytes).hexdigest(),
        "signOffStatements": signers,
        "measure": {
            "name": name, "aliases": aliases, "definition": one(answers, "2.2"),
            "calculation": one(answers, "3.1"), "unit": one(answers, "3.2"),
            "grain": one(answers, "3.8"), "includes": one(answers, "2.3"),
            "excludes": one(answers, "2.4", optional=True),
            "nature": nature, "natureReason": one(answers, classification.NATURE_REASON),
            "roles": roles, "direction": direction,
            "measuredProcess": measured, "informedProcesses": informs,
            **authoring,
        },
    }


def link_requests(document, *, decision, proposal_digest, approval_digest):
    """Extract requested links from an already verified and approved measure plan."""
    filled = document["request"]["answers"]
    relationships = rules.positions(filled, "6.4")
    evidence = rules.positions(filled, "6.5")
    steps = []
    for position, step in enumerate(rules.positions(filled, "6.3")):
        if not step:
            continue
        if step == "@not-in-list":
            steps.append({"position": position + 1, "step": step, "detail": filled.get("6.3.detail", "")})
        else:
            steps.append({"position": position + 1, "step": step,
                          "relationship": relationships[position], "evidence": evidence[position]})
    deployment_fields = ("6.6", "7.1", "7.2", "7.3", "7.4", "7.5", "7.6", "7.7", "7.8", "7.9", "7.10")
    deployment = {
        field: filled[field]
        for key in deployment_fields
        for field in (key, f"{key}.detail")
        if rules.values(filled, field)
    }
    return {
        "format": 1,
        "decision": decision,
        "proposalSha256": proposal_digest,
        "approvalSha256": approval_digest,
        "sourceCommit": document["selection"]["commit"],
        "preview": document["selection"]["preview"],
        "measureSourceKey": document["proposal"]["sourceKey"],
        "valueStreamRequests": steps,
        "deploymentAnswers": deployment,
    }
