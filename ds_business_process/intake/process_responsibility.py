"""Build the operator-owned portion of a checked process-map request."""

import csv
from hashlib import sha256
import json

from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, ORG, OWL, RDF, SKOS

from ds_business_process.intake import reference_item, request_validation, rules
from ds_business_process.intake.build_picklists import ANCHOR, DS


def required_name(value):
    if not value or not (slug := request_validation.slug(value)):
        raise ValueError("A new deployment role needs a name with a stable short ID.")
    return slug


def process(graph, value):
    prefix = str(DS["process/"])
    candidates = {URIRef(value)} if value.startswith(prefix) else set(graph.subjects(SKOS.notation, Literal(value)))
    if not candidates:
        candidates = {subject for subject, label in graph.subject_objects(SKOS.prefLabel)
                      if str(label).casefold() == value.casefold()}
    live = {term for term in candidates if isinstance(term, URIRef) and str(term).startswith(prefix)
            and (term, RDF.type, SKOS.Concept) in graph and (term, DS.taxonomyLevel, None) in graph
            and (term, DS.conceptKind, ANCHOR) not in graph and (term, OWL.deprecated, None) not in graph}
    if len(live) != 1:
        raise ValueError(f"Choose one live operational process by Core ID or exact name: {value}.")
    term, = live
    return term


def resolve_role(graph, value):
    candidates = {role for role in graph.subjects(RDF.type, ORG.Role)
                  if str(role) == value or any(str(label).casefold() == value.casefold()
                      for predicate in (SKOS.prefLabel, SKOS.altLabel) for label in graph.objects(role, predicate))}
    if len(candidates) != 1:
        raise ValueError(f"Choose one registered role by exact name or IRI: {value}.")
    role, = candidates
    if not isinstance(role, URIRef) or (role, OWL.deprecated, None) in graph:
        raise ValueError(f"Choose a live role with a stable identifier: {value}.")
    return role


def role_definitions(answers):
    result = {}
    for value in rules.values(answers, "P5.detail"):
        for line in value.splitlines():
            if not line.strip():
                continue
            label, separator, definition = (part.strip() for part in line.partition(":"))
            if not separator or not label or not definition or label.casefold() in result:
                raise ValueError("In P5, give each new role once, with its name and definition separated by a colon.")
            result[label.casefold()] = (label, definition)
    return result


def assignment_fields(row):
    try:
        fields = [value.strip() for value in next(csv.reader([row], strict=True))]
    except csv.Error as error:
        raise ValueError("Each P6 line needs a process ID, a role and a RACI level.") from error
    if len(fields) != 3 or not all(fields):
        raise ValueError("Each P6 line needs a process ID, a role and a RACI level.")
    return fields


def assignment_identifier(namespace, target, role, level):
    identity = json.dumps([str(target), str(role), str(level)], separators=(",", ":")).encode("utf-8")
    return URIRef(namespace + "responsibility-assignment/" + sha256(identity).hexdigest())


def add_role(additions, combined, namespace, label, definition, sources):
    if label.casefold() in reference_item.held_names(combined, (ORG.Role,), (SKOS.prefLabel, SKOS.altLabel)):
        raise ValueError(f"A role already uses the proposed name: {label}.")
    role = URIRef(namespace + "role/" + required_name(label))
    if (role, None, None) in combined or (None, None, role) in combined:
        raise ValueError(f"The proposed role identifier already exists: {role}.")
    additions.add((role, RDF.type, ORG.Role))
    additions.add((role, SKOS.prefLabel, Literal(label, lang="en")))
    additions.add((role, SKOS.definition, Literal(definition, lang="en")))
    for source in sources:
        additions.add((role, DCTERMS.source, source))


def proposal(reference, deployment, namespace, intake):
    if intake["form"] != "process-map-request":
        raise ValueError("Staging responsibilities needs a process-map request.")
    answers = intake["answers"]
    combined = reference + deployment
    definitions = role_definitions(answers)
    roles, contexts = set(), set()
    names = rules.positions(answers, "P1")
    parents = rules.positions(answers, "P2")
    allowed = {"P1", "P2", "P5", "P5.detail", "P6", "P7"}
    if fields := sorted(key for key in answers.keys() - allowed if rules.values(answers, key)):
        raise ValueError("Approve Core changes separately or remove unsupported answers before staging: " +
                         ", ".join(fields))
    if any(parent and (index >= len(names) or not names[index]) for index, parent in enumerate(parents)):
        raise ValueError("Each P2 choice needs a matching P1 name.")
    for index, name in enumerate(names):
        if not name:
            continue
        parent = parents[index] if index < len(parents) else ""
        if parent == "@role":
            if name.casefold() in roles:
                raise ValueError(f"The requested role repeats in P1: {name}.")
            roles.add(name.casefold())
        elif not parent:
            contexts.add(process(reference, name))
        else:
            raise ValueError("Approve the Core process or area changes separately before staging responsibilities.")
    if set(definitions) != roles or bool(roles) != ("@new-roles" in rules.values(answers, "P5")):
        raise ValueError("Each @role in P1 needs a matching new role definition in P5.")

    sources = {reference_item.require_type(combined, value, DCTERMS.BibliographicResource)
               for value in rules.values(answers, "P7")}
    if not sources or any(str(source).lower().startswith("file:") or (source, OWL.deprecated, Literal(True)) in combined
                          for source in sources):
        raise ValueError("P7 needs stable, current document IRIs from the deployment or the selected reference packages.")
    additions = Graph()
    for key in sorted(roles):
        label, definition = definitions[key]
        add_role(additions, combined + additions, namespace, label, definition, sources)

    named = set()
    assigned = set()
    for row in rules.values(answers, "P6"):
        target_key, role_key, level_key = assignment_fields(row)
        target = process(reference, target_key)
        if contexts and target not in contexts:
            raise ValueError(f"P6 names a process that is absent from the P1 context: {target_key}.")
        role = resolve_role(combined + additions, role_key)
        level = DS[f"raci-level/{level_key.casefold()}"]
        if (level, SKOS.inScheme, DS.RaciLevel) not in reference:
            raise ValueError(f"Use a RACI level from the selected Organization module: {level_key}.")
        properties = {DS.forProcess: target, DS.assignedRole: role, DS.raciLevel: level}
        current = combined + additions
        identifier = assignment_identifier(namespace, target, role, level)
        if (identifier, None, None) in current or (None, None, identifier) in current or any(
                all((assignment, key, term) in current for key, term in properties.items())
                for assignment in current.subjects(RDF.type, DS.ResponsibilityAssignment)):
            raise ValueError(f"The responsibility assignment already exists for {target_key}, {role_key}, {level_key}.")
        additions.add((identifier, RDF.type, DS.ResponsibilityAssignment))
        for key, value in properties.items():
            additions.add((identifier, key, value))
        for source in sources:
            additions.add((identifier, DCTERMS.source, source))
        named.add(target)
        assigned.add(role)

    if contexts - named or {URIRef(value) for value in rules.real_values(answers, "P5")} - assigned:
        raise ValueError("Give a P6 assignment for each existing process and role selected for this request.")
    if not additions:
        raise ValueError("The request needs at least one deployment role or responsibility assignment.")
    return additions
