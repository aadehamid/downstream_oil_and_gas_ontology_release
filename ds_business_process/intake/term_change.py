"""Build the file-only RDF change proposed by a checked measure term request."""

from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

from ds_business_process.intake import build_picklists, rules
from ds_business_process.intake.build_picklists import DS
from ds_business_process.validation.dsbp_checks import require_public_bibliography


def build(source, cat, selection, intake):
    """Describe the precise statements to remove and add in the selected KPI package."""
    if intake.form != "term-change":
        raise ValueError("A measure term change plan requires a term-change form.")
    answers = intake.answers
    subjects = rules.values(answers, "T1")
    compatibility = rules.values(answers, "T8")
    if len(subjects) != 1 or compatibility not in (["yes"], ["no"], ["not-sure"]):
        raise ValueError("A term change requires one measure and a compatibility answer.")
    measure = URIRef(subjects[0])
    package = next((row for row in selection.get("inputs", []) if row["module"] == "kpi"), None)
    if package is None:
        raise ValueError("A term change requires a verified KPI package.")
    graph = build_picklists.read_graph(source, package)
    if (measure, RDF.type, DS.MeasureDefinition) not in graph:
        raise ValueError("The requested measure is absent from the selected KPI graph.")
    changes = []
    preferred = set(graph.objects(measure, SKOS.prefLabel))
    aliases = set(graph.objects(measure, SKOS.altLabel))

    for key, predicate in (("T2", SKOS.prefLabel), ("T3", SKOS.definition)):
        requested = rules.values(answers, key)
        if requested:
            previous = list(graph.objects(measure, predicate))
            if len(previous) != 1 or not isinstance(previous[0], Literal) or previous[0].language != "en":
                raise ValueError(f"{key} needs one English literal in the selected KPI graph.")
            proposed = english(requested[0])
            if proposed == previous[0]:
                raise ValueError(f"{key} repeats the current value of the selected measure.")
            if predicate == SKOS.prefLabel:
                preferred = {proposed}
            changes.append(delta(predicate, previous, [proposed]))

    evidence = None
    if any(change["predicate"] == str(SKOS.definition) for change in changes):
        evidence = definition_evidence(source, selection, graph, measure, answers)
        citation = URIRef(evidence["source"])
        removed = {URIRef(value) for value in evidence["superseded"]}
        added = [] if (measure, DCTERMS.source, citation) in graph else [citation]
        if removed or added:
            changes.append(delta(DCTERMS.source, removed, added))
    elif any(rules.values(answers, key) for key in ("T9", "T10", "T11")):
        raise ValueError("The definition evidence requires a revised definition.")

    for predicate, add, remove, make_term, read_values in (
        (SKOS.altLabel, "T4", "T5", english, rules.values),
        (DS.informsProcess, "T6", "T7", URIRef, rules.real_values),
    ):
        added = {make_term(value) for value in read_values(answers, add)}
        removed = {make_term(value) for value in read_values(answers, remove)}
        if added or removed:
            previous = set(graph.objects(measure, predicate))
            if added & previous or not removed <= previous:
                raise ValueError(f"{add} and {remove} do not match the selected KPI graph.")
            if predicate == SKOS.altLabel:
                aliases = previous.difference(removed).union(added)
                if {str(value) for value in added} & {str(value) for value in previous - removed}:
                    raise ValueError("An added alias repeats the wording of an existing alias.")
            changes.append(delta(predicate, removed, added))

    label_changes = any(item["predicate"] in {str(SKOS.prefLabel), str(SKOS.altLabel)} for item in changes)
    if label_changes and {str(label) for label in preferred} & {str(label) for label in aliases}:
        raise ValueError("The proposed preferred label also occurs as an alias.")
    if not changes:
        raise ValueError("The request produces no change to the selected KPI graph.")
    route = "patch"
    if rules.real_values(answers, "T7") and compatibility == ["yes"]:
        raise ValueError("Removing an informed-process link changes an existing answer. Revise T8.")
    if compatibility != ["yes"]:
        route = "major"
    elif any(item["predicate"] in {str(SKOS.altLabel), str(DS.informsProcess)} for item in changes):
        route = "minor"
    statements = {}
    for signer in cat.signers(intake.form):
        key = signer["id"]
        entry = intake.sign_offs.get(key, {})
        if isinstance(entry, dict) and all(isinstance(entry.get(field), str) and entry[field].strip()
                                           for field in ("name", "date")):
            statements[key] = cat.meaning(signer, intake.form)
        elif cat.is_needed(signer, intake.form, answers):
            raise ValueError(f"The term change needs the {cat.roles[signer['role']]['short']} sign-off.")
    return {
        "kind": "measure-term-change",
        "route": route,
        "module": "kpi",
        "moduleGraphSha256": package["sha256"],
        "subject": str(measure),
        "changes": changes,
        "signOffStatements": statements,
        **({"definitionEvidence": evidence} if evidence else {}),
    }


def definition_evidence(source, selection, graph, measure, answers):
    citations = rules.values(answers, "T9")
    locators = rules.values(answers, "T10")
    if len(citations) != 1 or len(locators) != 1 or not citations[0].startswith(("https://", "http://")):
        raise ValueError("A definition change needs one selected public source IRI and its supporting locator.")
    citation = URIRef(citations[0])
    owners = [graph] if (citation, RDF.type, DCTERMS.BibliographicResource) in graph else []
    for entry in selection["inputs"]:
        if entry["module"] in {"core", "party"}:
            dependency = build_picklists.read_graph(source, entry)
            if (citation, RDF.type, DCTERMS.BibliographicResource) in dependency:
                owners.append(dependency)
    if len(owners) != 1:
        raise ValueError(f"The definition needs one public bibliography owner in the selected KPI dependencies: {citation}.")
    require_public_bibliography(owners[0], citation)
    superseded = set(rules.values(answers, "T11"))
    if str(citation) in superseded or not {URIRef(value) for value in superseded} <= set(graph.objects(measure, DCTERMS.source)):
        raise ValueError("A superseded citation must be an existing measure source other than the proposed source.")
    return {"source": str(citation), "locator": locators[0], "superseded": sorted(superseded)}


def english(value):
    return Literal(value, lang="en")


def delta(predicate, removed, added):
    return {"predicate": str(predicate), "remove": sorted(term.n3() for term in removed),
            "add": sorted(term.n3() for term in added)}
