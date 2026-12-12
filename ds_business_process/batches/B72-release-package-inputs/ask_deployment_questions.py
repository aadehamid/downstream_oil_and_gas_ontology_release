"""Answer registered questions from reviewed deployment files and the selected release."""

from argparse import ArgumentParser
import csv
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import sys

import pyoxigraph as ox
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, SKOS

from build_index import read_operator_file
from export_technical_discovery import deployment_base
from load_fuseki import STORE_ERRORS, release_dataset
from replay_questions import REGRESSION, query_rows
from technical_deployment_mapping import DPROD, DS
from technical_rdf_stores import read_technical_dataset

ODRL = Namespace("http://www.w3.org/ns/odrl/2/")
POLICY_TYPES = {ODRL.Policy, ODRL.Set, ODRL.Offer, ODRL.Agreement}
QUESTIONS = (
    "q46c-reported-source-chain-quality",
    "q46d-recorded-governance-dependencies",
    "q47c-source-system-deployment-impact",
    "q48c-recorded-replacement-coverage",
)
GOVERNANCE_QUESTION = "q46d-recorded-governance-dependencies"
COVERAGE_QUESTION = "q48c-recorded-replacement-coverage"
EXAMPLE_PROFILE = "https://example.org/deployment-profile/"


def checked_bytes(path, digest, label):
    raw = read_operator_file(path)
    if sha256(raw).hexdigest() != digest:
        raise ValueError(f"The {label} differs from its reviewed SHA-256.")
    return raw


def selected_design(technical, deployment, name, path):
    mappings = [term for term in technical.objects(name, DCTERMS.source)
                if str(term).startswith(str(deployment["discovery/mapping/"]))]
    digests = set(technical.objects(mappings[0], deployment["profile/designSha256"]))
    if not digests and path is None:
        return Graph(), None
    if len(digests) != 1 or path is None:
        raise ValueError("Supply the design file recorded in the reviewed mapping, when present.")
    digest = str(next(iter(digests)))
    raw = checked_bytes(path, digest, "deployment design")
    design = Graph().parse(data=raw, format="turtle")
    products = Graph()
    for resource in set(technical.objects(None, DCTERMS.isPartOf)):
        if ((resource, RDF.type, DPROD.DataProduct) in design
                and (resource, OWL.deprecated, Literal(True)) not in design):
            products.add((resource, RDF.type, DPROD.DataProduct))
    return products, digest


def governance_evidence(technical, deployment, raw):
    dataset = ox.Dataset(ox.parse(raw, format=ox.RdfFormat.N_QUADS))
    names = {quad.graph_name for quad in dataset}
    prefix = str(deployment["governance/"])
    if (len(names) != 1 or any(not isinstance(name, ox.NamedNode)
                               or not name.value.startswith(prefix) or name.value == prefix for name in names)):
        raise ValueError("Supply one named governance graph within the selected deployment's governance namespace.")
    triples = (ox.Triple(quad.subject, quad.predicate, quad.object) for quad in dataset)
    recorded = Graph().parse(data=ox.serialize(triples, format=ox.RdfFormat.N_TRIPLES), format="nt")
    scope = set(technical.objects(None, DS.standsFor))
    for version, asset in technical.subject_objects(DS.versionOf):
        scope.update((version, asset))
    scheme = deployment["profile/governanceReasons"]
    reasons = set(recorded.subjects(SKOS.inScheme, scheme))
    reviewed = Graph()
    for resource in scope:
        for statement in recorded.objects(resource, DCTERMS.accessRights):
            if (isinstance(statement, URIRef) and statement in reasons
                    and (statement, RDF.type, DCTERMS.RightsStatement) in recorded
                    and (statement, RDF.type, SKOS.Concept) in recorded):
                reviewed.add((resource, DCTERMS.accessRights, statement))
                reviewed.add((statement, RDF.type, DCTERMS.RightsStatement))
                reviewed.add((statement, RDF.type, SKOS.Concept))
                reviewed.add((statement, SKOS.inScheme, scheme))
        for policy in recorded.objects(resource, ODRL.hasPolicy):
            if not isinstance(policy, URIRef) or POLICY_TYPES.isdisjoint(recorded.objects(policy, RDF.type)):
                continue
            for topic in recorded.objects(policy, DCTERMS.subject):
                if isinstance(topic, URIRef) and topic in reasons and (topic, RDF.type, SKOS.Concept) in recorded:
                    reviewed.add((resource, ODRL.hasPolicy, policy))
                    reviewed.add((policy, RDF.type, ODRL.Policy))
                    reviewed.add((policy, DCTERMS.subject, topic))
                    reviewed.add((topic, RDF.type, SKOS.Concept))
                    reviewed.add((topic, SKOS.inScheme, scheme))
    return reviewed


def fixed_query(graph, deployment, name, *, system=None, measure=None):
    profile = str(deployment["profile/"])
    if name != COVERAGE_QUESTION:
        path = REGRESSION / "preparations/q47a-observed-technical-impact.rq"
        graph = graph.query(path.read_text().replace(EXAMPLE_PROFILE, profile)).graph
    query = (REGRESSION / "queries" / f"{name}.rq").read_text().replace(EXAMPLE_PROFILE, profile)
    columns, rows = query_rows(graph.query(query))
    filters = [(columns.index(field), URIRef(value))
               for field, value in (("system", system), ("measure", measure)) if value]
    if filters:
        rows = [row for row in rows if all(row[column] == value for column, value in filters)]
    return columns, rows


def run(args):
    selected, commit, rdfstore = release_dataset(args.release_tree, args.index, preview=args.preview)
    dataset = read_technical_dataset(args.technical_dataset, args.technical_sha256, selected, commit, rdfstore)
    name, = rdfstore.named_graphs(dataset)
    deployment = deployment_base(name.rpartition("/observations/")[0] + "/")
    technical = Graph().parse(data=rdfstore.nt_bytes(dataset, ox.NamedNode(name)), format="nt")
    design, design_digest = selected_design(technical, deployment, URIRef(name), args.design)
    triples = (ox.Triple(quad.subject, quad.predicate, quad.object) for quad in selected)
    data = Graph().parse(data=ox.serialize(triples, format=ox.RdfFormat.N_TRIPLES), format="nt")
    data += technical
    data += design
    if args.governance:
        raw = checked_bytes(args.governance, args.governance_sha256, "governance graph")
        data += governance_evidence(technical, deployment, raw)
    columns, rows = fixed_query(data, deployment, args.question, system=args.system, measure=args.measure)
    return {
        "question": args.question, "commit": commit, "technicalGraph": name,
        "technicalSha256": args.technical_sha256, "designSha256": design_digest,
        "governanceSha256": args.governance_sha256, "observedAt": datetime.now(timezone.utc).isoformat(),
        "system": args.system, "measure": args.measure,
        "columns": columns, "rows": [[str(value) if value is not None else None for value in row] for row in rows],
    }


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("question", choices=QUESTIONS)
    parser.add_argument("--release-tree", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--technical-dataset", type=Path, required=True)
    parser.add_argument("--technical-sha256", required=True)
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--design", type=Path)
    parser.add_argument("--governance", type=Path)
    parser.add_argument("--governance-sha256")
    parser.add_argument("--system", help="exact source System IRI")
    parser.add_argument("--measure", help="exact measure IRI")
    parser.add_argument("--format", choices=("json", "csv"), default="json")
    args = parser.parse_args(argv)
    has_governance = args.governance is not None and args.governance_sha256 is not None
    if bool(args.governance) != bool(args.governance_sha256) or has_governance != (args.question == GOVERNANCE_QUESTION):
        parser.error("Supply both governance inputs for the governance question only.")
    if args.measure and args.question == COVERAGE_QUESTION:
        parser.error("Use the system filter for replacement coverage.")
    try:
        answer = run(args)
    except STORE_ERRORS as error:
        parser.exit(2, f"{error}\n")
    if args.format == "json":
        print(json.dumps(answer, indent=2))
    else:
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerow(answer["columns"])
        writer.writerows(answer["rows"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
