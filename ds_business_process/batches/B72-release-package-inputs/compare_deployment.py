"""Compare declared deployment metadata with read-only Databricks observations."""

from argparse import ArgumentParser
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


def comparison(expected, observed):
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
    for name, model in sorted(tables.items()):
        expected_columns = indexed_names(model.get("columns", []), lambda entry: entry["name"])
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
    return {"schemas": sorted(scope), "rows": rows}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--expected", type=Path, required=True)
    parser.add_argument("--observed", type=Path, required=True)
    args = parser.parse_args()
    try:
        expected_bytes, observed_bytes = args.expected.read_bytes(), args.observed.read_bytes()
        report = comparison(json.loads(expected_bytes), json.loads(observed_bytes))
    except (AttributeError, KeyError, OSError, TypeError, ValueError) as error:
        parser.exit(2, f"{error}\n")
    report["expectedSha256"] = sha256(expected_bytes).hexdigest()
    report["observedSha256"] = sha256(observed_bytes).hexdigest()
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
