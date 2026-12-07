"""Export qualified asset and relationship evidence from a saved discovery inventory."""

from argparse import ArgumentParser
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
from urllib.parse import quote, urlsplit

import pyoxigraph as ox
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCAT, DCTERMS, PROV, RDF, RDFS, XSD

from build_index import read_operator_file
from compare_deployment import qualified
from interpret_metric_views import interpret_discovery

DS = Namespace("https://w3id.org/ds-bp/ontology/")
LINEAGE_DOC = URIRef("https://docs.databricks.com/aws/en/admin/system-tables/lineage")
METRIC_DOC = URIRef("https://docs.databricks.com/aws/en/uc-semantics/metric-views/basic-modeling")
TABLE_TYPES = {"MANAGED", "EXTERNAL", "FOREIGN", "STREAMING_TABLE",
               "MANAGED_SHALLOW_CLONE", "EXTERNAL_SHALLOW_CLONE"}
VIEW_TYPES = {"VIEW", "MATERIALIZED_VIEW", "METRIC_VIEW"}


def deployment_base(value):
    address = urlsplit(value)
    if (address.scheme != "https" or not address.hostname or address.username is not None
            or address.password is not None or address.query or address.fragment or not value.endswith("/")
            or (address.hostname == "w3id.org" and address.path.startswith("/ds-bp/"))
            or any(char.isspace() for char in value)):
        raise ValueError("Use an HTTPS deployment namespace ending in a slash, outside the reference namespace.")
    return Namespace(value)


def named_tables(report, deployment, graph):
    assets = {}
    for name, row in report["tables"].items():
        display = ".".join(row[key] for key in ("table_catalog", "table_schema", "table_name"))
        key = qualified(name, 3)
        if qualified(display, 3) != key or key in assets:
            raise ValueError("Table inventory names must be unique and match their catalog metadata.")
        reported_type = row["table_type"]
        if not isinstance(reported_type, str) or not reported_type.strip():
            raise ValueError("Each discovered table requires its reported type.")
        table_type = reported_type.upper()
        asset_type = DS.DataObject
        if table_type in TABLE_TYPES:
            asset_type = DS.Table
        elif table_type in VIEW_TYPES:
            asset_type = DS.View
        asset = deployment[f"asset/{quote(key, safe='')}"]
        assets[key] = asset
        graph.add((asset, RDF.type, asset_type))
        graph.add((asset, RDFS.label, Literal(display)))
        graph.add((asset, deployment["profile/reportedTableType"], Literal(table_type)))
    return assets


def relate(graph, deployment, source, target, role, capture, authority):
    identity = sha256(f"{capture}\n{role}\n{source}\n{target}".encode()).hexdigest()
    relationship = deployment[f"relationship/{identity}"]
    role_iri = deployment[f"profile/{role}"]
    graph.add((role_iri, RDF.type, DCAT.Role))
    graph.add((target, DCAT.qualifiedRelation, relationship))
    graph.add((relationship, RDF.type, DCAT.Relationship))
    graph.add((relationship, DCAT.hadRole, role_iri))
    graph.add((relationship, DCTERMS.relation, source))
    graph.add((relationship, DCTERMS.source, capture))
    graph.add((relationship, DCTERMS.references, authority))
    return relationship


def captured_lineage(report, deployment, graph, assets, capture):
    seen = set()
    for row in report["table_edges"]:
        pair = qualified(row["source"], 3), qualified(row["target"], 3)
        if pair[0] == pair[1] or not all(name in assets for name in pair) or pair in seen:
            raise ValueError("Lineage pairs must be unique, distinct and within the discovered table inventory.")
        seen.add(pair)
        source, target = (assets[name] for name in pair)
        relation = relate(graph, deployment, source, target, "reported-lineage-source", capture, LINEAGE_DOC)
        instant = row.get("last_event_us")
        if instant is not None:
            if type(instant) is not int:
                raise ValueError("Lineage times must be UTC epoch microseconds.")
            time = datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(microseconds=instant)
            graph.add((relation, deployment["profile/lastReportedLineageEvent"], Literal(time, datatype=XSD.dateTime)))
        for record in row.get("entities", []):
            fields = [record[key] for key in ("workspace", "kind", "id")]
            if not all(isinstance(value, str) for value in fields) or not fields[2]:
                raise ValueError("A lineage entity requires its recorded identifier and string metadata.")
            key = sha256(json.dumps(fields).encode()).hexdigest()
            entity = deployment[f"reported-entity/{key}"]
            graph.add((relation, deployment["profile/reportedLineageEntity"], entity))
            graph.add((entity, DCTERMS.identifier, Literal(fields[2])))
            graph.add((entity, deployment["profile/reportedWorkspace"], Literal(fields[0])))
            graph.add((entity, deployment["profile/reportedEntityKind"], Literal(fields[1])))


def metric_dependencies(report, deployment, graph, assets, capture):
    if "metric_views" not in report:
        return
    for name in report["metric_views"]:
        if name not in report["tables"] or report["tables"][name]["table_type"].upper() != "METRIC_VIEW":
            raise ValueError("A metric definition must belong to a discovered metric view.")
    for name, reading in interpret_discovery(report).items():
        target = assets[qualified(name, 3)]
        status = reading["status"]
        graph.add((target, deployment["profile/metricDefinitionStatus"], Literal(status)))
        if status != "interpreted":
            continue
        for dependency in reading["tables"]:
            source = assets.get(qualified(dependency, 3))
            if source is None or source == target:
                graph.add((target, deployment["profile/unresolvedDeclaredSource"], Literal(dependency)))
            else:
                relate(graph, deployment, source, target, "declared-metric-source", capture, METRIC_DOC)


def export(raw, namespace):
    deployment = deployment_base(namespace)
    report = json.loads(raw)
    if not isinstance(report, dict) or not isinstance(report.get("tables"), dict):
        raise ValueError("Use a saved discovery report with a table inventory.")
    graph = Graph()
    digest = sha256(raw).hexdigest()
    capture = deployment[f"discovery/{digest}"]
    graph.add((capture, RDF.type, PROV.Entity))
    graph.add((capture, DCTERMS.identifier, Literal(digest)))
    assets = named_tables(report, deployment, graph)
    captured_lineage(report, deployment, graph, assets, capture)
    metric_dependencies(report, deployment, graph, assets, capture)

    graph_name = ox.NamedNode(deployment["observations"])
    triples = ox.parse(graph.serialize(format="nt"), format=ox.RdfFormat.N_TRIPLES)
    quads = (ox.Quad(row.subject, row.predicate, row.object, graph_name) for row in triples)
    return b"".join(sorted(ox.serialize(quads, format=ox.RdfFormat.N_QUADS).splitlines(keepends=True)))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--discovery", type=Path, required=True)
    parser.add_argument("--namespace", required=True)
    args = parser.parse_args()
    try:
        content = export(read_operator_file(args.discovery), args.namespace)
    except (OSError, TypeError, ValueError, KeyError, OverflowError) as error:
        parser.exit(2, f"{error}\n")
    print(content.decode("utf-8"), end="")


if __name__ == "__main__":
    main()
