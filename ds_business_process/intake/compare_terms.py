"""Report supported measure term changes between two local KPI Turtle graphs."""

from argparse import ArgumentParser
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path

from rdflib import Literal, URIRef
from rdflib.compare import to_canonical_graph
from rdflib.namespace import DCTERMS, RDF, SKOS

from ds_business_process.intake import build_picklists
from ds_business_process.intake.build_picklists import DS
from ds_business_process.intake.term_change import delta


LABELS = {SKOS.prefLabel, SKOS.altLabel, SKOS.definition}
PREDICATES = LABELS | {DS.informsProcess, DCTERMS.source}


def compare(before, after):
    """Return replayable term deltas, refusing changes outside the supported graph facts."""
    previous = set(to_canonical_graph(before))
    current = set(to_canonical_graph(after))
    grouped = defaultdict(lambda: (set(), set()))
    unsupported = []
    for index, statements in enumerate((previous - current, current - previous)):
        for subject, predicate, value in statements:
            kind = subject, RDF.type, DS.MeasureDefinition
            if (not isinstance(subject, URIRef) or not str(subject).startswith(f"{DS}measure/")
                    or kind not in previous or kind not in current
                    or predicate not in PREDICATES or not supported_value(predicate, value)):
                sign = "-" if index == 0 else "+"
                unsupported.append(f"{sign} {subject.n3()} {predicate.n3()} {value.n3()}")
            else:
                grouped[subject, predicate][index].add(value)
    if unsupported:
        raise ValueError("Unsupported KPI graph changes:\n" + "\n".join(sorted(unsupported)[:10]))

    changes = defaultdict(list)
    for (subject, predicate), (removed, added) in sorted(grouped.items()):
        if predicate in {SKOS.prefLabel, SKOS.definition} and not (
                len(removed) == len(added) == 1
                and len(list(before.objects(subject, predicate))) == len(list(after.objects(subject, predicate))) == 1):
            raise ValueError(f"{subject} needs one old and one new value for {predicate}.")
        if predicate == DCTERMS.source and (subject, SKOS.definition) not in grouped:
            raise ValueError(f"{subject} changes a citation without revising its definition.")
        changes[subject].append(delta(predicate, removed, added))
    return [{"subject": str(subject), "changes": rows} for subject, rows in sorted(changes.items())]


def supported_value(predicate, value):
    if predicate in LABELS:
        return isinstance(value, Literal) and value.language == "en" and bool(str(value).strip())
    if predicate == DS.informsProcess:
        return isinstance(value, URIRef) and str(value).startswith(f"{DS}process/")
    return isinstance(value, URIRef) and str(value).startswith(("https://", "http://"))


def main(argv=None, *, prog=None):
    parser = ArgumentParser(prog=prog, description=__doc__)
    parser.add_argument("before", type=Path, help="Earlier built KPI Turtle graph.")
    parser.add_argument("after", type=Path, help="Later built KPI Turtle graph from the same package basis.")
    args = parser.parse_args(argv)
    try:
        verifier = build_picklists.package_index()
        contents = [verifier.read_operator_file(path) for path in (args.before, args.after)]
        graphs = [build_picklists.parse_graph(raw, path.resolve(), path.name)
                  for raw, path in zip(contents, (args.before, args.after), strict=True)]
        report = {"format": 1, "beforeGraphSha256": sha256(contents[0]).hexdigest(),
                  "afterGraphSha256": sha256(contents[1]).hexdigest(), "measures": compare(*graphs)}
        print(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2))
    except (OSError, ValueError) as error:
        parser.exit(2, f"{error}\n")
    return 0
