"""Prepare signed Core process and business-area candidates for review."""

from collections import Counter

from rdflib import URIRef
from rdflib.namespace import OWL, RDF, SKOS

from ds_business_process.intake import approval, build_picklists, request_validation, rules
from ds_business_process.intake.build_picklists import DS
from ds_business_process.validation.dsbp_checks import require_public_bibliography


def new_iri(graph, namespace, label):
    slug = request_validation.slug(label)
    if not slug:
        raise ValueError("The new business area needs a name with a stable short identifier.")
    term = URIRef(str(namespace) + slug)
    if term in graph.all_nodes():
        raise ValueError(f"The Core already has the identifier {term}.")
    return term


def optional_area(graph, answers, proposed_area):
    choice = rules.values(answers, "P8")
    if not choice:
        return None
    if choice == ["@new-area"]:
        if proposed_area is None:
            raise ValueError("Select the new business area only when that area is in this request.")
        return URIRef(proposed_area["subject"])
    if len(choice) != 1:
        raise ValueError("Choose one business area for the new processes.")
    term = URIRef(choice[0])
    if not current_area(graph, term):
        raise ValueError("Choose a current business area from the selected Core.")
    return term


def current_area(graph, term):
    return (term, SKOS.inScheme, DS.BusinessDomain) in graph and (term, OWL.deprecated, None) not in graph


def inherited_area(graph, parent, *, required=True):
    """Use the nearest assigned area, then a single current area in the subtree."""
    for ancestor in graph.transitive_objects(parent, SKOS.broader):
        areas = set(graph.objects(ancestor, DS.businessDomain))
        if areas:
            if len(areas) == 1:
                area, = areas
                if current_area(graph, area):
                    return area
            break
    else:
        children = graph.transitive_subjects(SKOS.broader, parent)
        covered = {domain for child in children for domain in graph.objects(child, DS.businessDomain)
                   if (child, OWL.deprecated, None) not in graph}
        if len(covered) == 1:
            area, = covered
            if current_area(graph, area):
                return area
    if required:
        raise ValueError(f"Choose a business area in P8 for additions under {parent}.")
    return None


def proposed_entries(graph, answers):
    names = rules.positions(answers, "P1")
    parents = rules.positions(answers, "P2")
    descriptions = rules.positions(answers, "P3")
    if any(value and (index >= len(names) or not names[index])
           for values in (parents, descriptions) for index, value in enumerate(values)):
        raise ValueError("Each P2 or P3 answer needs a corresponding entry in P1.")
    entries = []
    roles = []
    new_areas = []
    for index, name in enumerate(names):
        if not name:
            continue
        parent = parents[index] if index < len(parents) else ""
        if parent == "@role":
            roles.append(name)
            continue
        definition = descriptions[index] if index < len(descriptions) else ""
        if not parent or not definition or not definition.splitlines()[0].strip():
            raise ValueError(f"Give the parent or new-area choice and the definition for {name}.")
        if parent == "@business-area":
            new_areas.append((name, definition))
        else:
            entries.append((name, parent, definition))
    if not (new_areas or entries):
        raise ValueError("The Core proposal needs a new business area, process or step.")
    if len(new_areas) > 1:
        raise ValueError("Use one request per new area so P8 can identify it unambiguously.")

    area = None
    if new_areas:
        ((name, definition),) = new_areas
        concepts = graph.subjects(SKOS.inScheme, DS.BusinessDomain)
        if any(str(label).casefold() == name.casefold() for term in concepts for label in graph.objects(term, SKOS.prefLabel)):
            raise ValueError(f"The Core already has a business area named {name}.")
        definition, _, scope = definition.partition("\n")
        area = {"subject": str(new_iri(graph, DS["business-domain/"], name)), "name": name,
                "definition": definition.strip(), "scopeNote": scope.strip()}

    selected_area = optional_area(graph, answers, area)
    if selected_area is not None and not entries:
        raise ValueError("P8 applies when the request also adds a process or step.")
    requests = Counter((parent, name.casefold()) for name, parent, _ in entries)
    processes = []
    for name, value, description in entries:
        parent = URIRef(value)
        if (not value.startswith(str(DS["process/"])) or (parent, RDF.type, SKOS.Concept) not in graph
                or (parent, OWL.deprecated, None) in graph):
            raise ValueError(f"Choose a current Core parent: {value}.")
        level = build_picklists.process_level(graph, parent) + 1
        if level > 6:
            raise ValueError(f"Choose a current Core parent with room for one more level: {value}.")
        held = {str(label).casefold() for child in graph.subjects(SKOS.broader, parent)
                for label in graph.objects(child, SKOS.prefLabel)}
        if name.casefold() in held or requests[value, name.casefold()] != 1:
            raise ValueError(f"The parent already has a requested or existing child named {name}.")
        parent_area = inherited_area(graph, parent, required=selected_area is None)
        domain = parent_area if selected_area is None else selected_area
        definition, _, remainder = description.partition("\n")
        processes.append({
            "name": name, "parent": value, "level": level, "businessArea": str(domain),
            "areaBasis": "inherited" if selected_area is None else "selected",
            "parentAreaConflict": None if parent_area is None else domain != parent_area,
            "definition": definition.strip(), "scopeNote": remainder.strip(),
        })
    return area, processes, roles


def role_entries(answers):
    names = rules.positions(answers, "P1")
    parents = rules.positions(answers, "P2")
    purposes = rules.positions(answers, "P3")
    return [{"name": name, "purpose": purposes[index] if index < len(purposes) else ""}
            for index, (name, parent) in enumerate(zip(names, parents))
            if name and parent == "@role"]


def build(source, cat, selection, intake):
    if intake.form != "process-map-request":
        raise ValueError("A Core process plan requires a process-map request.")
    answers = intake.answers
    roles = ("global-process-owner", "architect")
    approval.require_signed_form(intake.as_dict(), roles)
    core = next((row for row in selection["inputs"] if row["module"] == "core"), None)
    if core is None:
        raise ValueError("A Core process plan needs the selected Core package.")
    graph = build_picklists.read_graph(source, core)
    area, processes, local_roles = proposed_entries(graph, answers)
    sources = rules.values(answers, "P7")
    if not sources or len(sources) != len(set(sources)):
        raise ValueError("Use distinct public source IRIs in P7.")
    for value in sources:
        citation = URIRef(value)
        require_public_bibliography(graph, citation)
        if (citation, OWL.deprecated, None) in graph:
            raise ValueError(f"Choose a current public source in P7: {citation}.")
    follow_up = {
        "roleEntries": role_entries(answers),
        "steps": rules.values(answers, "P4"), "newRoles": local_roles,
        "roleSelections": rules.positions(answers, "P5"),
        "roleDescriptions": rules.positions(answers, "P5.detail"),
        "assignmentRows": rules.values(answers, "P6"),
    }
    return {
        "kind": "core-process-addition", "route": "minor", "module": "core",
        "moduleGraphSha256": core["sha256"], "businessArea": area,
        "processes": processes, "sources": sorted(sources), "followUp": follow_up,
        "signOffStatements": {signer["id"]: cat.meaning(signer, intake.form)
                              for signer in cat.signers(intake.form) if signer["id"] in roles},
    }
