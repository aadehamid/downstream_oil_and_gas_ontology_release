"""Compare declared deployment metadata with read-only Databricks observations."""

from argparse import ArgumentParser
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path

from interpret_metric_views import interpret_discovery


def qualified(name, parts):
    if not isinstance(name, str) or len(name.split(".")) != parts or any(
        not part or part != part.strip() for part in name.split(".")
    ):
        raise ValueError(f"Expected a {parts}-part qualified name.")
    return name.lower()


def indexed_names(records, name_of, *, parts=None):
    index = {}
    for record in records:
        name = name_of(record)
        if parts:
            key = qualified(name, parts)
        else:
            if not isinstance(name, str) or not name or name != name.strip():
                raise ValueError("Expected a non-empty name.")
            key = name.lower()
        if key in index:
            raise ValueError(f"Repeated case-insensitive name: {name}")
        index[key] = record
    return index


def spelling(table):
    return ".".join(table[key] for key in ("table_catalog", "table_schema", "table_name"))


def table_checks(name, model, expected_columns, observed, columns):
    expected_name = model["name"]
    actual_name = spelling(observed)
    yield {"kind": "table", "table": expected_name, "observed": actual_name,
           "status": "verified" if expected_name == actual_name else "case_difference"}
    if expected_kind := model.get("type"):
        actual_kind = observed["table_type"]
        yield {"kind": "table_type", "table": expected_name, "expected": expected_kind,
               "observed": actual_kind,
               "status": "verified" if expected_kind.casefold() == actual_kind.casefold() else "type_difference"}
    if expected_columns and name not in columns:
        yield {"kind": "columns", "table": expected_name, "status": "evidence_unavailable"}
        return
    actual = indexed_names(columns.get(name, []), lambda entry: entry["column_name"])
    for key, declared in sorted(expected_columns.items()):
        row = {"kind": "column", "table": expected_name, "column": declared["name"]}
        if key not in actual:
            yield row | {"status": "not_observed"}
            continue
        observed_column = actual[key]["column_name"]
        yield row | {"observed": observed_column,
                     "status": "verified" if declared["name"] == observed_column else "case_difference"}
        if expected_type := declared.get("data_type"):
            observed_type = actual[key]["data_type"]
            yield row | {"kind": "column_type", "expected": expected_type, "observed": observed_type,
                         "status": "verified" if expected_type.casefold() == observed_type.casefold()
                         else "type_difference"}


def object_name_key(name):
    return "".join(character for character in name.rsplit(".", 1)[-1].casefold() if character.isalnum())


def table_rename_candidates(tables, inventory, managed, expected_edges, observed_edges):
    """Offer candidates that still need a review of the table's business meaning."""
    declared_sources = {}
    observed_sources = {}
    for source, target in expected_edges:
        declared_sources.setdefault(target, set()).add(source)
    for source, target in observed_edges:
        observed_sources.setdefault(target, set()).add(source)

    unmodeled = {}
    for name, actual in inventory.items():
        schema = name.rsplit(".", 1)[0]
        if name not in tables and schema in managed:
            unmodeled.setdefault(schema, {})[name] = actual

    for name in sorted(tables.keys() - inventory.keys()):
        declaration = tables[name]
        schema = name.rsplit(".", 1)[0]
        kind = declaration.get("type")
        required = declared_sources.get(name, set())
        key = object_name_key(name)
        candidates = []
        for candidate, actual in sorted(unmodeled.get(schema, {}).items()):
            actual_kind = actual.get("table_type")
            if kind and actual_kind and actual_kind.casefold() != kind.casefold():
                continue
            evidence = []
            if required and required <= observed_sources.get(candidate, set()):
                evidence.append("matching_declared_table_lineage")
            if key and object_name_key(candidate) == key:
                evidence.append("names_differ_only_in_punctuation")
            if evidence:
                candidates.append({"name": spelling(actual), "evidence": evidence})
        if candidates:
            yield {"kind": "table_rename_candidate", "table": declaration["name"],
                   "candidates": candidates, "status": "review_required"}


def column_rename_candidates(rows, observed, declared_columns):
    sources = {}
    for edge in observed.get("column_edges", []):
        source, target = edge["source"], edge["target"]
        if source == target or source not in observed["tables"] or target not in observed["tables"]:
            raise ValueError("Observed column lineage must connect two different inventoried tables.")
        key = (target, edge["target_column"].lower())
        sources.setdefault(key, set()).add((source, edge["source_column"].lower()))
    for row in rows:
        if row["kind"] != "column" or row["status"] != "not_observed":
            continue
        target = row["table"].lower()
        historical_sources = sources.get((target, row["column"].lower()), set())
        if not historical_sources:
            continue
        candidates = [column["column_name"] for column in observed["columns"].get(target, [])
                      if column["column_name"].lower() not in declared_columns[target]
                      and sources.get((target, column["column_name"].lower())) == historical_sources]
        if candidates:
            yield {"kind": "column_rename_candidate", "table": row["table"], "expected": row["column"],
                   "candidates": sorted(candidates), "status": "review_required",
                   "evidence": "matching_historical_column_lineage"}


def lineage_freshness(expected, observed, targets, as_of_us):
    maximum = expected.get("maximum_lineage_age_seconds")
    if maximum is None:
        return
    if type(maximum) is not int or maximum <= 0 or type(as_of_us) is not int:
        raise ValueError("A positive lineage age limit requires the UTC comparison time.")
    latest = {}
    for edge in observed["table_edges"]:
        instant = edge.get("last_event_us")
        if instant is None:
            continue
        if type(instant) is not int:
            raise ValueError("The observed lineage timestamp must be UTC epoch microseconds.")
        target = edge["target"]
        latest[target] = max(latest.get(target, instant), instant)
    for target, table in sorted(targets.items()):
        last = latest.get(target)
        row = {"kind": "lineage_freshness", "table": table, "maximum_age_seconds": maximum}
        if last is None:
            yield row | {"status": "evidence_unavailable"}
        else:
            age = as_of_us - last
            if age < 0:
                status = "inconsistent_timestamp"
            elif age > maximum * 1_000_000:
                status = "older_than_limit"
            else:
                status = "verified"
            yield row | {"status": status, "last_event_us": last, "age_us": age}


def utc_microseconds(value):
    if value is None:
        return None
    instant = datetime.fromisoformat(value)
    if instant.utcoffset() is None:
        raise ValueError("Use an ISO 8601 comparison time with a time zone.")
    difference = instant - datetime(1970, 1, 1, tzinfo=timezone.utc)
    return (difference.days * 86400 + difference.seconds) * 1_000_000 + difference.microseconds


def comparison(expected, observed, *, as_of_us=None):
    """Check the declared selection. Results are evidence for a subsequent review."""
    tables = indexed_names(expected["tables"], lambda entry: entry["name"], parts=3)
    if not tables:
        raise ValueError("Declare at least one expected deployment table.")
    tracked_schemas = {qualified(name, 2) for name in expected.get("managed_schemas", [])}
    scope = {qualified(name, 2) for name in observed["schemas"]}
    inventory = observed["tables"]
    for name, row in inventory.items():
        if qualified(spelling(row), 3) != name or name.rsplit(".", 1)[0] not in scope:
            raise ValueError("Observed table identity does not match the inventory scope.")
    for name, columns in observed["columns"].items():
        if name not in inventory or any(qualified(spelling(column), 3) != name for column in columns):
            raise ValueError("Observed column identity does not match the inventory.")
    missing_coverage = tracked_schemas - scope
    rows = [{"kind": "schema", "schema": name, "status": "out_of_scope"} for name in sorted(missing_coverage)]
    declared_columns = {
        name: indexed_names(model.get("columns", []), lambda entry: entry["name"])
        for name, model in tables.items()
    }
    for name, model in sorted(tables.items()):
        expected_columns = declared_columns[name]
        if name not in inventory:
            status = "not_observed" if name.rsplit(".", 1)[0] in scope else "out_of_scope"
            rows.append({"kind": "table", "table": model["name"], "status": status})
            continue
        rows.extend(table_checks(name, model, expected_columns, inventory[name], observed["columns"]))
    for name, info in sorted(inventory.items()):
        if name not in tables and name.rsplit(".", 1)[0] in tracked_schemas:
            rows.append({"kind": "table", "table": spelling(info), "status": "unmodeled"})

    expected_edges = set()
    for edge in expected.get("table_edges", []):
        source, target = edge["source"], edge["target"]
        pair = (qualified(source, 3), qualified(target, 3))
        if pair[0] not in tables or pair[1] not in tables or pair[0] == pair[1] or pair in expected_edges:
            raise ValueError("An expected edge needs two different declared tables and must occur once.")
        expected_edges.add(pair)
    observed_edges = {(edge["source"], edge["target"]) for edge in observed["table_edges"]}
    if any(source == target or source not in inventory or target not in inventory
           for source, target in observed_edges):
        raise ValueError("Observed lineage must connect two different inventoried tables.")
    incoming = {target for _, target in observed_edges}
    metric_views = interpret_discovery(observed) if "metric_views" in observed else {}
    for source, target in sorted(expected_edges):
        relation = {"kind": "table_edge", "source": tables[source]["name"], "target": tables[target]["name"]}
        parsed = metric_views.get(target, {})
        sources = parsed.get("tables", [])
        evidence = []
        if source in sources:
            evidence.append("metric_view_definition")
        if (source, target) in observed_edges:
            evidence.append("table_lineage")
        if evidence:
            rows.append(relation | {"status": "verified", "evidence": evidence})
            if parsed.get("status") == "interpreted" and source not in sources:
                rows.append(relation | {
                    "kind": "metric_view_source", "status": "review_required",
                    "evidence": evidence, "definition_sources": sources,
                })
        else:
            covered = source in inventory and target in inventory
            has_evidence = target in incoming or parsed.get("status") == "interpreted"
            status = "not_observed" if covered and has_evidence else "evidence_unavailable"
            rows.append(relation | {"status": status})
    for source, target in sorted(observed_edges - expected_edges):
        if target in tables:
            rows.append({"kind": "table_edge", "source": source, "target": target, "status": "unmodeled",
                         "evidence": ["table_lineage"]})
    if metric_views.keys() - inventory.keys():
        raise ValueError("Observed metric views must belong to the inventory.")
    for target, info in sorted(inventory.items()):
        if target in tables and info["table_type"].casefold() == "metric_view" and target not in metric_views:
            rows.append({"kind": "metric_view_definition", "table": target, "status": "evidence_unavailable",
                         "observation_status": "not_observed"})
    for target, view in sorted(metric_views.items()):
        if target not in tables:
            continue
        if view["status"] != "interpreted":
            rows.append({"kind": "metric_view_definition", "table": target, "status": "evidence_unavailable",
                         "observation_status": view["status"]})
            continue
        for source in view["tables"]:
            if (source, target) not in expected_edges:
                rows.append({"kind": "metric_view_source", "source": source, "target": target,
                             "status": "unmodeled", "evidence": ["metric_view_definition"]})
    rows.extend(table_rename_candidates(tables, inventory, tracked_schemas, expected_edges, observed_edges))
    rows.extend(list(column_rename_candidates(rows, observed, declared_columns)))
    targets = {target: tables[target]["name"] for _, target in expected_edges}
    rows.extend(lineage_freshness(expected, observed, targets, as_of_us))
    report = {"schemas": sorted(scope), "rows": rows}
    if as_of_us is not None:
        report["asOfUs"] = as_of_us
    return report


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--expected", type=Path, required=True)
    parser.add_argument("--observed", type=Path, required=True)
    parser.add_argument("--as-of", help="ISO 8601 comparison time with a time zone")
    args = parser.parse_args()
    try:
        expected_bytes, observed_bytes = args.expected.read_bytes(), args.observed.read_bytes()
        report = comparison(json.loads(expected_bytes), json.loads(observed_bytes), as_of_us=utc_microseconds(args.as_of))
    except (AttributeError, KeyError, OSError, TypeError, ValueError) as error:
        parser.exit(2, f"{error}\n")
    report["expectedSha256"] = sha256(expected_bytes).hexdigest()
    report["observedSha256"] = sha256(observed_bytes).hexdigest()
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
