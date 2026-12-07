"""Read an explicitly scoped Databricks inventory and its observed lineage."""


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


def table_key(row):
    return ".".join(row[field].lower() for field in ("table_catalog", "table_schema", "table_name"))


def discover(spark, schemas):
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
    return {
        "schemas": sorted(scope),
        "tables": dict(sorted(tables.items())),
        "columns": {name: sorted(rows, key=lambda row: (row["ordinal_position"], row["column_name"]))
                    for name, rows in sorted(columns.items())},
        "table_edges": table_edges,
        "column_edges": column_edges,
    }
