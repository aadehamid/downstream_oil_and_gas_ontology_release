"""Read an explicitly scoped Databricks inventory and its observed lineage."""

import json


def schema_pairs(schemas):
    pairs = set()
    for schema in schemas:
        parts = schema.strip().lower().split(".")
        if len(parts) != 2 or not all(parts):
            raise ValueError("Use catalog.schema for each Databricks discovery scope.")
        pairs.add(tuple(parts))
    if not pairs:
        raise ValueError("Supply at least one catalog.schema discovery scope.")
    return sorted(pairs)


def scope_predicate(prefix, pairs):
    return "(" + " OR ".join(
        f"(lower({prefix}_catalog) = :catalog_{index} AND lower({prefix}_schema) = :schema_{index})"
        for index in range(len(pairs))
    ) + ")"


def row_values(row):
    return dict(row.asDict() if hasattr(row, "asDict") else row)


TABLE_FIELDS = ("table_catalog", "table_schema", "table_name")


def table_key(row):
    return ".".join(row[field].lower() for field in TABLE_FIELDS)


def metric_definition(spark, table):
    name = ".".join("`" + table[field].replace("`", "``") + "`" for field in TABLE_FIELDS)
    try:
        rows = spark.sql(
            "DESCRIBE TABLE EXTENDED IDENTIFIER(:view_name) AS JSON",
            args={"view_name": name},
        ).collect()
    except Exception as error:
        # A view can disappear or lose permissions after the inventory query.
        return {"status": "unreadable", "error_type": type(error).__name__}

    try:
        row, = rows
        payload, = row_values(row).values()
        document = json.loads(payload)
        schema = document.get("schema_name")
        if not schema and isinstance(document.get("namespace"), list) and document["namespace"]:
            schema = document["namespace"][-1]
        observed = (document.get("catalog_name"), schema, document.get("table_name"))
        if not all(isinstance(part, str) for part in observed) or (
            tuple(part.lower() for part in observed)
            != tuple(table[field].lower() for field in TABLE_FIELDS)
        ):
            return {"status": "identity_mismatch"}
        if document.get("type") != "METRIC_VIEW":
            return {"status": "type_mismatch"}
        view_text = document.get("view_text")
        if not isinstance(view_text, str) or not view_text.strip():
            return {"status": "missing_definition"}
        columns = document.get("columns", [])
        properties = document.get("table_properties", {})
        if not isinstance(columns, list) or not isinstance(properties, dict):
            return {"status": "invalid_description"}
        measure_columns = [column["name"] for column in columns if column.get("is_measure") is True]
        source_name = properties.get("metric_view.from.name")
        if any(not isinstance(column, str) or not column for column in measure_columns) or (
            source_name is not None and not isinstance(source_name, str)
        ):
            return {"status": "invalid_description"}
        return {
            "status": "observed",
            "view_text": view_text,
            "measure_columns": measure_columns,
            "source_name": source_name,
        }
    except (AttributeError, KeyError, TypeError, ValueError):
        return {"status": "invalid_description"}


def describe_builders(spark, table_edges):
    """Read the latest retained Job and Pipeline records for named lineage entities."""
    entities = {(entity["kind"], entity["workspace"], entity["id"])
                for edge in table_edges for entity in edge["entities"]}
    builders = []
    for kind, relation, id_field in (
        ("JOB", "system.lakeflow.jobs", "job_id"),
        ("PIPELINE", "system.lakeflow.pipelines", "pipeline_id"),
    ):
        identities = sorted((workspace, identifier) for entity_kind, workspace, identifier in entities
                            if entity_kind == kind)
        requested = [{"workspace": workspace, "id": identifier}
                     for workspace, identifier in identities if workspace]
        definitions = {}
        error_type = None
        if requested:
            try:
                rows = spark.sql(
                    f"SELECT DISTINCT workspace_id, {id_field} AS entity_id, name, "
                    "unix_micros(change_time) AS changed_us, unix_micros(delete_time) AS deleted_us "
                    f"FROM {relation} AS history "
                    "JOIN (SELECT explode(from_json(:identities, "
                    "'array<struct<workspace:string,id:string>>')) AS identity) AS scope "
                    f"ON history.workspace_id = scope.identity.workspace AND history.{id_field} = scope.identity.id "
                    f"QUALIFY dense_rank() OVER (PARTITION BY workspace_id, {id_field} "
                    "ORDER BY change_time DESC NULLS LAST) = 1",
                    args={"identities": json.dumps(requested)},
                ).collect()
            except Exception as error:
                error_type = type(error).__name__
            else:
                for result in rows:
                    row = row_values(result)
                    identity = (row.pop("workspace_id"), row.pop("entity_id"))
                    definitions.setdefault(identity, []).append(row)
        for workspace, identifier in identities:
            record = {"workspace": workspace, "kind": kind, "id": identifier}
            matches = definitions.get((workspace, identifier), [])
            if not workspace:
                builders.append(record | {"status": "missing_workspace"})
            elif error_type:
                builders.append(record | {"status": "unreadable", "error_type": error_type})
            elif not matches:
                builders.append(record | {"status": "not_observed"})
            elif len(matches) != 1:
                builders.append(record | {"status": "conflicting_latest_records"})
            else:
                row = matches[0]
                status = "deleted" if row["deleted_us"] is not None else "observed"
                builders.append(record | {"status": status, **row})
    return builders


def discover(spark, schemas, *, include_metric_definitions=False, include_builders=False):
    """Collect metadata and lineage observations without changing the workspace."""
    pairs = schema_pairs(schemas)
    bindings = {}
    for position, (catalog, schema) in enumerate(pairs):
        bindings[f"catalog_{position}"] = catalog
        bindings[f"schema_{position}"] = schema
    scope = {".".join(pair) for pair in pairs}
    object_scope = scope_predicate("table", pairs)
    both_ends = " AND ".join(scope_predicate(prefix, pairs) for prefix in ("source_table", "target_table"))

    def read(statement):
        return map(row_values, spark.sql(statement, args=bindings).collect())

    tables = {}
    for row in read("SELECT table_catalog, table_schema, table_name, table_type, "
                    "unix_micros(last_altered) AS last_altered_us "
                    f"FROM system.information_schema.tables WHERE {object_scope}"):
        key = table_key(row)
        if key.rsplit(".", 1)[0] in scope:
            if tables.setdefault(key, row) != row:
                raise ValueError(f"Conflicting table metadata for {key}.")
    columns = {}
    for row in read("SELECT table_catalog, table_schema, table_name, column_name, ordinal_position, data_type "
                    f"FROM system.information_schema.columns WHERE {object_scope}"):
        key = table_key(row)
        if key in tables:
            columns.setdefault(key, []).append(row)

    def known_pair(row):
        source = (row["source_table_full_name"] or "").lower()
        target = (row["target_table_full_name"] or "").lower()
        if source != target and source in tables and target in tables:
            return source, target
        return None

    lineage = {}
    for row in read("SELECT source_table_full_name, target_table_full_name, workspace_id, entity_type, entity_id, "
                    "max(unix_micros(event_time)) AS last_event_us FROM system.access.table_lineage "
                    f"WHERE {both_ends} "
                    "GROUP BY source_table_full_name, target_table_full_name, workspace_id, entity_type, entity_id"):
        if pair := known_pair(row):
            instants, entities = lineage.setdefault(pair, ([], set()))
            if row["last_event_us"] is not None:
                instants.append(row["last_event_us"])
            if row["entity_id"]:
                workspace = row["workspace_id"]
                entities.add((str(workspace) if workspace is not None else "", row["entity_type"] or "",
                              str(row["entity_id"])))
    table_edges = [
        {"source": source, "target": target, "last_event_us": max(instants, default=None),
         "entities": [{"workspace": workspace, "kind": kind, "id": entity}
                      for workspace, kind, entity in sorted(entities)]}
        for (source, target), (instants, entities) in sorted(lineage.items())
    ]

    column_pairs = set()
    for row in read("SELECT source_table_full_name, source_column_name, target_table_full_name, target_column_name "
                    f"FROM system.access.column_lineage WHERE {both_ends} "
                    "GROUP BY source_table_full_name, source_column_name, target_table_full_name, target_column_name"):
        if (pair := known_pair(row)) and row["source_column_name"] and row["target_column_name"]:
            column_pairs.add((*pair, row["source_column_name"], row["target_column_name"]))
    column_edges = [
        {"source": source, "source_column": source_column, "target": target, "target_column": target_column}
        for source, target, source_column, target_column in sorted(column_pairs)
    ]
    report = {
        "schemas": sorted(scope),
        "tables": dict(sorted(tables.items())),
        "columns": {name: sorted(rows, key=lambda row: (row["ordinal_position"], row["column_name"]))
                    for name, rows in sorted(columns.items())},
        "table_edges": table_edges,
        "column_edges": column_edges,
    }
    if include_metric_definitions:
        report["metric_views"] = {
            key: metric_definition(spark, table)
            for key, table in sorted(tables.items()) if table["table_type"].upper() == "METRIC_VIEW"
        }
    if include_builders:
        report["builders"] = describe_builders(spark, table_edges)
    return report
