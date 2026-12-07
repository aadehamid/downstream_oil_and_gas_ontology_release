"""Export qualified asset and relationship evidence from a saved discovery inventory."""

from argparse import ArgumentParser
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile
from urllib.parse import quote, urlsplit

import pyoxigraph as ox
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import CSVW, DCAT, DCTERMS, PROV, RDF, RDFS, XSD

from build_index import operator_directory, read_operator_file
from compare_deployment import qualified
from interpret_metric_views import interpret_discovery
from technical_deployment_mapping import DS, apply_mapping, relate, verified_reference

LINEAGE_DOC = URIRef("https://docs.databricks.com/aws/en/admin/system-tables/lineage")
METRIC_DOC = URIRef("https://docs.databricks.com/aws/en/uc-semantics/metric-views/basic-modeling")
GENIE_DOC = URIRef("https://docs.databricks.com/api/genie/v1/genie-get-space")
TABLE_TYPES = {"MANAGED", "EXTERNAL", "FOREIGN", "STREAMING_TABLE",
               "MANAGED_SHALLOW_CLONE", "EXTERNAL_SHALLOW_CLONE"}
VIEW_TYPES = {"VIEW", "MATERIALIZED_VIEW", "METRIC_VIEW"}


def deployment_base(value):
    address = urlsplit(value)
    if (address.scheme != "https" or not address.hostname or address.username is not None
            or address.password is not None or address.query or address.fragment or not value.endswith("/")
            or (address.hostname == "w3id.org" and address.path.startswith("/ds-bp/"))
            or any(char in '<>"{}|^`\\[]' or char.isspace() or ord(char) < 32 for char in value)):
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
        table_type = reported_type.strip().upper()
        asset_type = DS.DataObject
        if table_type in TABLE_TYPES:
            asset_type = DS.Table
        elif table_type in VIEW_TYPES:
            asset_type = DS.View
        asset = deployment[f"asset/{quote(key, safe='')}"]
        assets[key] = asset
        graph.add((asset, RDF.type, asset_type))
        graph.add((asset, RDFS.label, Literal(display)))
        graph.add((asset, deployment["profile/reportedTableType"], Literal(reported_type)))
    return assets


def captured_lineage(report, deployment, graph, assets, capture):
    seen = set()
    for row in report["table_edges"]:
        pair = qualified(row["source"], 3), qualified(row["target"], 3)
        if not all(name in assets for name in pair) or pair in seen:
            raise ValueError("Lineage pairs must be unique and within the discovered table inventory.")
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
            if fields[0]:
                graph.add((entity, deployment["profile/reportedWorkspace"], Literal(fields[0])))
            if fields[1]:
                graph.add((entity, deployment["profile/reportedEntityKind"], Literal(fields[1])))


def column_key(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("A reported column requires its name.")
    return value.lower()


def discovered_columns(report, deployment, graph, assets):
    columns = {}
    for table, rows in report.get("columns", {}).items():
        key = qualified(table, 3)
        if key not in assets:
            raise ValueError("Column metadata must belong to a discovered table.")
        for row in rows:
            table_key = qualified(".".join(row[field] for field in ("table_catalog", "table_schema", "table_name")), 3)
            name = row["column_name"]
            position = row["ordinal_position"]
            datatype = row["data_type"]
            identity = (key, column_key(name))
            if table_key != key or identity in columns or type(position) is not int or position < 1:
                raise ValueError("Column metadata must have a unique name and a valid table and position.")
            if not isinstance(datatype, str) or not datatype.strip():
                raise ValueError("A discovered column requires its reported type.")
            column = URIRef(f"{assets[key]}/column/{quote(identity[1], safe='')}")
            columns[identity] = column
            graph.add((column, RDF.type, CSVW.Column))
            graph.add((column, RDFS.label, Literal(name)))
            graph.add((column, DCTERMS.isPartOf, assets[key]))
            graph.add((column, deployment["profile/reportedColumnPosition"], Literal(position, datatype=XSD.positiveInteger)))
            graph.add((column, deployment["profile/reportedColumnType"], Literal(datatype)))
    return columns


def captured_column_lineage(report, deployment, graph, assets, columns, capture):
    for row in report.get("column_edges", []):
        source_table, target_table = (qualified(row[key], 3) for key in ("source", "target"))
        if source_table not in assets or target_table not in assets:
            raise ValueError("Column lineage table endpoints must be in the inventory.")
        source_name, target_name = row["source_column"], row["target_column"]
        source = columns.get((source_table, column_key(source_name)))
        target = columns.get((target_table, column_key(target_name)))
        relationship = relate(graph, deployment, source if source is not None else assets[source_table],
                              target if target is not None else assets[target_table],
                              "reported-column-lineage-source", capture, LINEAGE_DOC,
                              details=(source_name, target_name))
        graph.add((relationship, deployment["profile/reportedSourceColumn"], Literal(source_name)))
        graph.add((relationship, deployment["profile/reportedTargetColumn"], Literal(target_name)))
        graph.add((relationship, deployment["profile/sourceColumnResolved"], Literal(source is not None)))
        graph.add((relationship, deployment["profile/targetColumnResolved"], Literal(target is not None)))


def genie_configuration(report, deployment, graph, assets, capture):
    spaces = set()
    scope = report["scope"]
    if scope not in {"selected", "all_visible"}:
        raise ValueError("Use a Genie report with a recorded workspace scope.")
    graph.add((capture, deployment["profile/genieDiscoveryScope"], Literal(scope)))
    for row in report["spaces"]:
        identifier = row["space_id"]
        if not isinstance(identifier, str) or not identifier.strip() or identifier in spaces:
            raise ValueError("Genie space identifiers must be present and unique.")
        spaces.add(identifier)
        status = row["status"]
        if status not in {"observed", "unreadable", "identity_mismatch", "missing_definition",
                          "unsupported_version", "invalid_definition"}:
            raise ValueError("Use a Genie report with a recognized observation status.")
        space = deployment[f"genie-space/{quote(identifier, safe='')}"]
        graph.add((space, RDF.type, DS.TechnicalObject))
        graph.add((space, DCTERMS.identifier, Literal(identifier)))
        graph.add((space, DCTERMS.source, capture))
        graph.add((space, deployment["profile/genieConfigurationStatus"], Literal(status)))
        if status != "observed":
            continue
        for source in row["data_sources"]:
            name, kind = source["identifier"], source["kind"]
            if kind not in {"table", "metric_view"} or not isinstance(name, str) or not name.strip():
                raise ValueError("A configured Genie source requires a supported kind and an identifier.")
            try:
                asset = assets.get(qualified(name, 3))
            except ValueError:
                asset = None
            if asset is None:
                predicate = deployment[f"profile/unresolvedGenieSource/{kind}"]
                graph.add((space, predicate, Literal(name)))
            else:
                relationship = relate(graph, deployment, asset, space, f"configured-genie-source/{kind}",
                                      capture, GENIE_DOC)
                graph.add((relationship, deployment["profile/configuredSourceIdentifier"], Literal(name)))


def metric_dependencies(report, deployment, graph, assets, capture):
    if "metric_views" not in report:
        return {}
    observations = report["metric_views"]
    if not isinstance(observations, dict):
        raise ValueError("Metric-view observations must be keyed by the discovered view names.")
    statuses = {"observed", "unreadable", "identity_mismatch", "type_mismatch", "missing_definition",
                "invalid_description"}
    for name, observation in observations.items():
        if name not in report["tables"] or report["tables"][name]["table_type"].strip().upper() != "METRIC_VIEW":
            raise ValueError("A metric definition must belong to a discovered metric view.")
        status = observation.get("status") if isinstance(observation, dict) else None
        if not isinstance(status, str) or status not in statuses:
            raise ValueError("Use raw metric-view observations from the discovery collector.")
    readings = interpret_discovery(report)
    for name, reading in readings.items():
        target = assets[qualified(name, 3)]
        status = reading["status"]
        graph.add((target, deployment["profile/metricDefinitionStatus"], Literal(status)))
        if observations[name]["status"] != "observed" or status != "interpreted":
            continue
        for dependency in reading["tables"]:
            source = assets.get(qualified(dependency, 3))
            if source is None:
                graph.add((target, deployment["profile/unresolvedDeclaredSource"], Literal(dependency)))
            else:
                relate(graph, deployment, source, target, "declared-metric-source", capture, METRIC_DOC)
    return readings


def record_capture(graph, deployment, raw, kind):
    digest = sha256(raw).hexdigest()
    capture = deployment[f"discovery/{kind}/{digest}"]
    graph.add((capture, RDF.type, PROV.Entity))
    graph.add((capture, DCTERMS.identifier, Literal(digest)))
    return capture


def report_object(raw):
    def unique_pairs(pairs):
        fields = dict(pairs)
        if len(fields) != len(pairs):
            raise ValueError("A discovery report contains duplicate JSON fields.")
        return fields

    report = json.loads(raw, object_pairs_hook=unique_pairs)
    if not isinstance(report, dict):
        raise ValueError("Use a saved discovery report in a JSON object.")
    return report


def export(raw, namespace, *, genie_raw=None, mapping_raw=None, reference=None):
    deployment = deployment_base(namespace)
    report = report_object(raw)
    if not isinstance(report.get("tables"), dict) or not isinstance(report.get("table_edges"), list):
        raise ValueError("Use a saved discovery report with a table inventory and lineage pairs.")
    if not isinstance(report.get("columns", {}), dict) or not isinstance(report.get("column_edges", []), list):
        raise ValueError("Column inventory and lineage must use the discovery report format.")
    graph = Graph()
    capture = record_capture(graph, deployment, raw, "databricks")
    assets = named_tables(report, deployment, graph)
    columns = discovered_columns(report, deployment, graph, assets)
    captured_lineage(report, deployment, graph, assets, capture)
    captured_column_lineage(report, deployment, graph, assets, columns, capture)
    readings = metric_dependencies(report, deployment, graph, assets, capture)
    captures = [capture]
    if genie_raw is not None:
        genie_capture = record_capture(graph, deployment, genie_raw, "genie")
        captures.append(genie_capture)
        genie_configuration(report_object(genie_raw), deployment, graph, assets, genie_capture)

    if mapping_raw is not None:
        if reference is None:
            raise ValueError("A reviewed deployment mapping requires a verified reference selection.")
        mapping_capture = record_capture(graph, deployment, mapping_raw, "mapping")
        captures.append(mapping_capture)
        apply_mapping(report_object(mapping_raw), sha256(raw).hexdigest(), reference,
                      report, readings, assets, deployment, graph, mapping_capture)

    export_id = sha256(json.dumps(captures).encode()).hexdigest()
    graph_iri = deployment[f"observations/{export_id}"]
    for item in captures:
        graph.add((graph_iri, DCTERMS.source, item))
    graph_name = ox.NamedNode(graph_iri)
    triples = ox.parse(graph.serialize(format="nt"), format=ox.RdfFormat.N_TRIPLES)
    quads = (ox.Quad(row.subject, row.predicate, row.object, graph_name) for row in triples)
    return b"".join(sorted(ox.serialize(quads, format=ox.RdfFormat.N_QUADS).splitlines(keepends=True)))


def save_output(path, content):
    destination = operator_directory(path.parent) / path.name
    with NamedTemporaryFile(mode="wb", dir=destination.parent, delete=False) as temporary:
        source = Path(temporary.name)
        try:
            temporary.write(content)
            temporary.close()
            os.link(source, destination)
        finally:
            source.unlink()


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--discovery", type=Path, required=True)
    parser.add_argument("--namespace", required=True)
    parser.add_argument("--genie-discovery", type=Path)
    parser.add_argument("--mapping", type=Path)
    parser.add_argument("--mapping-sha256")
    parser.add_argument("--release-tree", type=Path)
    parser.add_argument("--index", type=Path)
    parser.add_argument("--design-graph", type=Path)
    parser.add_argument("--design-sha256")
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--output", type=Path, help="write a new file instead of printing to stdout")
    args = parser.parse_args()
    try:
        genie = read_operator_file(args.genie_discovery) if args.genie_discovery is not None else None
        choices = (args.mapping, args.mapping_sha256, args.release_tree, args.index)
        if (any(choices) and not all(choices)) or (args.preview and not all(choices)):
            raise ValueError("Supply the mapping, its reviewed SHA-256, release tree and index together.")
        if (args.design_graph is None) != (args.design_sha256 is None) or (args.design_graph and not all(choices)):
            raise ValueError("Supply both design inputs only with a reviewed mapping and reference selection.")
        mapping = reference = None
        if args.mapping is not None:
            mapping = read_operator_file(args.mapping)
            if sha256(mapping).hexdigest() != args.mapping_sha256:
                raise ValueError("The deployment mapping differs from its reviewed SHA-256.")
            design = None
            if args.design_graph is not None:
                design = read_operator_file(args.design_graph)
                if sha256(design).hexdigest() != args.design_sha256:
                    raise ValueError("The deployment design differs from its reviewed SHA-256.")
            reference = verified_reference(args.release_tree, args.index, preview=args.preview, design=design)
        content = export(read_operator_file(args.discovery), args.namespace, genie_raw=genie,
                         mapping_raw=mapping, reference=reference)
        if args.output is not None:
            save_output(args.output, content)
        else:
            sys.stdout.buffer.write(content)
    except (OSError, TypeError, ValueError, KeyError, OverflowError, SyntaxError, AttributeError) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()
