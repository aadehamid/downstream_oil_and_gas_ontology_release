"""Maintain one verified RDF package table from an owner's Spark notebook."""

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


def verify_delta_shape(spark, table, rdfstore):
    [detail] = spark.sql(f"DESCRIBE DETAIL {table}").collect()
    if detail["format"] != "delta" or detail["partitionColumns"]:
        raise ValueError("Use a dedicated unpartitioned Delta table.")
    if spark.table(table).dtypes != [(column, "string") for column in rdfstore.COLUMNS]:
        raise ValueError("The target must have exactly the seven RDF string columns.")


def publish_selection(spark, table, dataset, rdfstore, *, previous=None):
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

        columns = ", ".join(rdfstore.COLUMNS)
        if previous is None:
            # Refuse a target created between the presence check and promotion.
            spark.sql(f"CREATE TABLE {table} USING DELTA AS SELECT {columns} FROM {staging}")
        else:
            actual = read_table(spark, table, rdfstore)
            same, _ = rdfstore.compare(previous, actual)
            if not same:
                raise ValueError("The target changed during staging. The replacement was not applied.")
            spark.sql(f"INSERT OVERWRITE TABLE {table} ({columns}) SELECT {columns} FROM {staging}")
        report["published"] = True
        passed, comparison = rdfstore.compare(dataset, read_table(spark, table, rdfstore), expected)
        report.update(comparison)
        return passed, report
    finally:
        try:
            spark.sql(f"DROP TABLE IF EXISTS {staging}")
        except Exception:
            report["staging_not_dropped"] = staging


def selection(bundle, index, table):
    if not isinstance(table, str) or not TABLE_NAME.fullmatch(table):
        raise ValueError("Use a fully qualified catalog.schema.table name.")
    return release_dataset(bundle, index)


def check_table(spark, bundle, index, table):
    """Compare a target with an indexed package without writing."""
    dataset, commit, rdfstore = selection(bundle, index, table)
    present = spark.catalog.tableExists(table)
    if present:
        verify_delta_shape(spark, table, rdfstore)
        actual = read_table(spark, table, rdfstore)
    else:
        actual = rdfstore.from_rows(())
    passed, report = rdfstore.compare(dataset, actual)
    return passed, dict(report, published=False, action="check", present=present, source_commit=commit, table=table)


def load_first(spark, bundle, index, table):
    """Return a pass flag and a report. An existing table is checked without writes.

    The workspace owner supplies a Spark session and a fully qualified target.
    Use an unmarked, verified package selection. The owner controls write access
    to the target and its schema during the operation.
    """
    dataset, commit, rdfstore = selection(bundle, index, table)
    if spark.catalog.tableExists(table):
        passed, report = rdfstore.compare(dataset, read_table(spark, table, rdfstore))
        report.update(published=False, action="check-existing")
    else:
        passed, report = publish_selection(spark, table, dataset, rdfstore)
        report["action"] = "first-load"
    return passed, dict(report, source_commit=commit, table=table)


def replace_verified(spark, bundle, index, table, *, previous_bundle, previous_index):
    """Replace a dedicated table that matches the verified previous package."""
    dataset, commit, rdfstore = selection(bundle, index, table)
    previous, previous_commit, _ = release_dataset(previous_bundle, previous_index)
    if not spark.catalog.tableExists(table):
        raise ValueError("Use the first-load procedure for a missing target table.")
    verify_delta_shape(spark, table, rdfstore)
    actual = read_table(spark, table, rdfstore)
    current, report = rdfstore.compare(dataset, actual)
    if current:
        report["published"] = False
    else:
        matches_previous, previous_report = rdfstore.compare(previous, actual)
        if not matches_previous:
            raise ValueError("Replacement requires the target to match the verified previous package.")
        current, report = publish_selection(spark, table, dataset, rdfstore, previous=previous)
        report["previous_hash"] = previous_report["expected_hash"]
    return current, dict(report, action="replace", source_commit=commit, previous_commit=previous_commit, table=table)


def reset_verified(spark, bundle, index, table):
    """Empty a dedicated table that matches the specified verified package."""
    dataset, commit, rdfstore = selection(bundle, index, table)
    empty = rdfstore.from_rows(())
    if spark.catalog.tableExists(table):
        verify_delta_shape(spark, table, rdfstore)
        actual = read_table(spark, table, rdfstore)
    else:
        actual = empty

    report = {"published": False}
    if len(actual):
        matches, before = rdfstore.compare(dataset, actual)
        if not matches:
            raise ValueError("Reset requires the target to match the specified verified package.")
        spark.sql(f"DELETE FROM {table}")
        actual = read_table(spark, table, rdfstore)
        report.update(published=True, previous_hash=before["expected_hash"])
    passed, comparison = rdfstore.compare(empty, actual)
    return passed, dict(report | comparison, action="reset", source_commit=commit, table=table)
