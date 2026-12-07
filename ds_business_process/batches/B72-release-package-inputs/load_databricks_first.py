"""Load a verified package into a new, dedicated Delta table from an owner's notebook."""

import re
from uuid import uuid4

from load_fuseki import release_dataset

TABLE_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*){2}")
BATCH_ROWS = 2000


def read_table(spark, table, rdfstore):
    rows = spark.sql(f"SELECT {', '.join(rdfstore.COLUMNS)} FROM {table}").collect()
    dataset = rdfstore.from_rows(tuple(row) for row in rows)
    if len(dataset) != len(rows):
        raise ValueError("The Delta table has more than one row for an RDF quad.")
    return dataset


def publish_first(spark, table, dataset, rdfstore):
    rows = rdfstore.to_rows(dataset)
    expected = rdfstore.canonical_lines(dataset)
    staging = f"{table}__staging_{uuid4().hex}"
    # Use the skill's seven-column schema, with create-only semantics.
    staged_schema = rdfstore.create_sql(staging).replace("CREATE OR REPLACE TABLE ", "CREATE TABLE ", 1)
    spark.sql(staged_schema)

    report = {"published": False}
    try:
        for start in range(0, len(rows), BATCH_ROWS):
            spark.sql(rdfstore.insert_sql(staging, rows[start:start + BATCH_ROWS]))
        passed, comparison = rdfstore.compare(dataset, read_table(spark, staging, rdfstore), expected)
        report.update(comparison, staging={"hashes_equal": passed})
        if not passed:
            return False, report

        # Refuse a target created between the presence check and promotion.
        spark.sql(f"CREATE TABLE {table} USING DELTA AS SELECT * FROM {staging}")
        report["published"] = True
        passed, comparison = rdfstore.compare(dataset, read_table(spark, table, rdfstore), expected)
        report.update(comparison)
        return passed, report
    finally:
        try:
            spark.sql(f"DROP TABLE IF EXISTS {staging}")
        except Exception:
            report["staging_not_dropped"] = staging


def load_first(spark, bundle, index, table):
    """Return a pass flag and a report. An existing table is checked without writes.

    The workspace owner supplies a Spark session and a fully qualified target.
    Use an unmarked, verified package selection. The owner controls write access
    to the target and its schema during the operation.
    """
    if not isinstance(table, str) or not TABLE_NAME.fullmatch(table):
        raise ValueError("Use a fully qualified catalog.schema.table name.")
    dataset, commit, rdfstore = release_dataset(bundle, index)
    if spark.catalog.tableExists(table):
        passed, report = rdfstore.compare(dataset, read_table(spark, table, rdfstore))
        report.update(published=False, action="check-existing")
    else:
        passed, report = publish_first(spark, table, dataset, rdfstore)
        report["action"] = "first-load"
    return passed, dict(report, source_commit=commit, table=table)
