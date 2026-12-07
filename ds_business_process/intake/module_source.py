"""Collect evidence and serialize a deterministic source snapshot for a new module."""

from collections import defaultdict
import csv
from hashlib import sha256
import io
import json
from zipfile import ZipFile, ZipInfo

from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF

from ds_business_process.intake import approval, build_picklists
from ds_business_process.validation.dsbp_checks import require_public_bibliography


def require_current_bibliography(graph, citation):
    """Verify the public record and refuse retired or invalid status flags."""
    require_public_bibliography(graph, citation)
    if any(value != Literal(False) for value in graph.objects(citation, OWL.deprecated)):
        raise ValueError(f"Choose a current bibliography record for {citation}.")


def bind_evidence(source, selection, raw, *, field, targets):
    """Resolve one selected bibliography record for each requested source locator."""
    author = json.loads(raw, object_pairs_hook=approval.unique_fields)
    if (not isinstance(author, dict) or set(author) != {"format", field}
            or type(author["format"]) is not int or author["format"] != 1
            or not isinstance(author[field], dict)):
        raise ValueError(f"Use a format 1 evidence record with a {field} object.")
    definitions = author[field]
    if definitions.keys() != targets:
        raise ValueError(f"Supply one evidence record for every requested key in {field}.")
    for record in definitions.values():
        if (not isinstance(record, dict) or set(record) != {"source", "locator"}
                or any(not isinstance(value, str) or not value.strip() or value != value.strip()
                       for value in record.values())):
            raise ValueError("Each evidence record needs a public source IRI and a source locator.")

    citations = {URIRef(record["source"]) for record in definitions.values()}
    owners = defaultdict(list)
    for package in selection["inputs"]:
        graph = build_picklists.read_graph(source, package)
        for citation in citations:
            if (citation, RDF.type, DCTERMS.BibliographicResource) in graph:
                owners[citation].append((package["module"], graph))
    bibliography = {}
    for citation in sorted(citations):
        if len(owners[citation]) != 1:
            raise ValueError(f"Choose one selected bibliography owner for {citation}.")
        (owner, graph), = owners[citation]
        require_current_bibliography(graph, citation)
        bibliography[str(citation)] = owner
    return {
        "sha256": sha256(raw).hexdigest(),
        field: {key: {**record, "sourceOwner": bibliography[record["source"]]}
                        for key, record in definitions.items()},
        "requires": {owner: selection["versions"][owner] for owner in sorted(set(bibliography.values()))},
    }



def archive_source(document, graph, shapes, question, columns, rows, *, query_name, requires, plan, approval, decision):
    """Keep the exact review and approval with the checked source files."""
    records = {
        "format": 1, "scope": "rehearsal" if document["selection"]["preview"] else "reference",
        "decision": decision, "selection": document["selection"], "requires": requires,
    }
    answers = io.StringIO()
    writer = csv.writer(answers, lineterminator="\n")
    writer.writerow(columns)
    writer.writerows(rows)
    key = document["proposal"]["module"]
    # Sorted N-Triples is valid Turtle. These source models contain no blank nodes.
    triples = sorted(graph.serialize(format="nt").strip("\n").split("\n"))
    files = {
        f"{key}.ttl": "\n".join(triples) + "\n",
        f"{key}-shapes.ttl": shapes,
        query_name: question,
        "expected.csv": answers.getvalue(),
        "source-selection.json": json.dumps(records, sort_keys=True, indent=2, ensure_ascii=False) + "\n",
        "proposal.json": plan,
        "approval.json": approval,
    }
    result = io.BytesIO()
    with ZipFile(result, "w") as archive:
        for name, content in sorted(files.items()):
            archive.writestr(ZipInfo(name), content)
    return result.getvalue()
