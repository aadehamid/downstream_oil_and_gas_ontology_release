"""Recover additive process and business-area changes from two built Core graphs."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import re

from rdflib import Literal, URIRef
from rdflib.compare import isomorphic
from rdflib.exceptions import UniquenessError
from rdflib.namespace import DCTERMS, RDF, SKOS

from ds_business_process.intake import build_picklists, core_process_source
from ds_business_process.intake.build_picklists import DS
from ds_business_process.intake.compare_new_measures import statements


def describe(graph, subject):
    return {
        "name": str(graph.value(subject, SKOS.prefLabel, any=False) or ""),
        "definition": str(graph.value(subject, SKOS.definition, any=False) or ""),
        "scopeNote": str(graph.value(subject, SKOS.scopeNote, any=False) or ""),
    }


def recover(before, after):
    """Validate the exact graph delta and return the statements that reproduce it."""
    area_scheme = DS.BusinessDomain
    new_terms = set(after.subjects(RDF.type, SKOS.Concept)) - set(before.subjects(RDF.type, SKOS.Concept))
    areas = {term for term in new_terms if (term, SKOS.inScheme, area_scheme) in after}
    if not new_terms or len(areas) > 1:
        raise ValueError("The Core graph pair needs one or more additions and at most one new area.")
    area = next(iter(areas), None)
    area_record = {"subject": str(area), **describe(after, area)} if area else None
    processes = []
    identifiers = []
    notes = set()
    sources = set()
    for subject in sorted(new_terms):
        if not isinstance(subject, URIRef):
            raise ValueError("Each Core addition needs a new IRI.")
        notes.update(after.objects(subject, SKOS.changeNote))
        sources.update(after.objects(subject, DCTERMS.source))
        if subject == area:
            continue
        identifier = str(subject).removeprefix(f"{DS}process/")
        if not re.fullmatch(r"DSBP-P-[0-9]{6}", identifier):
            raise ValueError(f"The Core addition has an invalid process identifier: {subject}.")
        identifiers.append(identifier)
        processes.append({
            **describe(after, subject),
            "parent": str(after.value(subject, SKOS.broader, any=False)),
            "businessArea": str(after.value(subject, DS.businessDomain, any=False)),
            "level": build_picklists.process_level(after, subject),
            "areaBasis": "selected",
        })
    change_note = next(iter(notes), None)
    if len(notes) != 1 or not isinstance(change_note, Literal):
        raise ValueError("The Core graph pair needs one approved decision note.")
    match = re.fullmatch(r"Core intake decision ((?:DSBP-DEC|TRAINING)-[0-9]+)\.", str(change_note))
    if not match:
        raise ValueError("The Core graph pair needs an intake decision note.")
    if any(not record["name"].strip() or not record["definition"].strip()
           for record in [*processes, *([area_record] if area_record else [])]):
        raise ValueError("Each Core addition needs a name and a definition.")
    proposal = {"businessArea": area_record, "processes": processes, "sources": sorted(str(source) for source in sources)}
    decision = match.group(1)
    additions = core_process_source.addition(before, proposal, identifiers, decision)
    if not isomorphic(before + additions, after):
        raise ValueError("The Core graph pair includes changes outside the recovered additions.")
    return {"decision": decision, "statements": statements(additions, DS["modules/core"])["statements"]}


def main(argv=None, *, prog=None):
    parser = ArgumentParser(prog=prog, description=__doc__)
    parser.add_argument("before", type=Path, help="Earlier built Core Turtle graph.")
    parser.add_argument("after", type=Path, help="Later built Core Turtle graph from the same package basis.")
    args = parser.parse_args(argv)
    try:
        verifier = build_picklists.package_index()
        paths = (args.before, args.after)
        contents = [verifier.read_operator_file(path) for path in paths]
        graphs = [build_picklists.parse_graph(raw, path.resolve(), path.name)
                  for raw, path in zip(contents, paths, strict=True)]
        report = {
            "format": 1,
            "beforeGraphSha256": sha256(contents[0]).hexdigest(),
            "afterGraphSha256": sha256(contents[1]).hexdigest(),
            "addition": recover(*graphs),
        }
    except (OSError, ValueError, UniquenessError) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2))
    return 0
