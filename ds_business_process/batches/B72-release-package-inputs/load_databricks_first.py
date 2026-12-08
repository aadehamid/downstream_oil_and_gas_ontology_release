"""Maintain one verified RDF package table from an owner's Spark notebook."""

from pathlib import Path
import re
from uuid import uuid4

from load_fuseki import append_model_dataset, release_dataset, with_named_overlay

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
            verify_delta_shape(spark, table, rdfstore)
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


def selection(bundle, index, table, *, model_dataset=None, model_sha256=None,
              technical_dataset=None, technical_sha256=None):
    if not isinstance(table, str) or not TABLE_NAME.fullmatch(table):
        raise ValueError("Use a fully qualified catalog.schema.table name.")
    if (technical_dataset is None) != (technical_sha256 is None):
        raise ValueError("Supply the Technical Graph and its reviewed SHA-256 together.")
    reference, commit, rdfstore = release_dataset(bundle, index)
    dataset = append_model_dataset(reference, rdfstore, model_dataset, model_sha256)
    if technical_dataset is not None:
        import technical_rdf_stores

        expected = Path(__file__).resolve().with_name("technical_rdf_stores.py")
        verifier = getattr(technical_rdf_stores, "__file__", None)
        if verifier is None or Path(verifier).resolve() != expected:
            raise RuntimeError("Restart Python before using the Technical Graph verifier from this source checkout.")
        technical = technical_rdf_stores.read_technical_dataset(
            technical_dataset, technical_sha256, reference, commit, rdfstore,
        )
        dataset = with_named_overlay(dataset, technical, rdfstore, label="technical")
    return dataset, commit, rdfstore


def check_table(spark, bundle, index, table, *, model_dataset=None, model_sha256=None,
                technical_dataset=None, technical_sha256=None):
    """Compare a target with an indexed package without writing."""
    dataset, commit, rdfstore = selection(bundle, index, table, model_dataset=model_dataset, model_sha256=model_sha256,
                                          technical_dataset=technical_dataset, technical_sha256=technical_sha256)
    present = spark.catalog.tableExists(table)
    if present:
        verify_delta_shape(spark, table, rdfstore)
        actual = read_table(spark, table, rdfstore)
    else:
        actual = rdfstore.from_rows(())
    passed, report = rdfstore.compare(dataset, actual)
    if model_dataset is not None:
        report["model_dataset_sha256"] = model_sha256
    if technical_dataset is not None:
        report["technical_dataset_sha256"] = technical_sha256
    return passed, dict(report, published=False, action="check", present=present, source_commit=commit, table=table)


def load_first(spark, bundle, index, table, *, model_dataset=None, model_sha256=None,
               technical_dataset=None, technical_sha256=None):
    """Return a pass flag and a report. An existing table is checked without writes.

    The workspace owner supplies a Spark session and a fully qualified target.
    Use an unmarked, verified package selection. The owner controls write access
    to the target and its schema during the operation.
    """
    dataset, commit, rdfstore = selection(bundle, index, table, model_dataset=model_dataset, model_sha256=model_sha256,
                                          technical_dataset=technical_dataset, technical_sha256=technical_sha256)
    if spark.catalog.tableExists(table):
        verify_delta_shape(spark, table, rdfstore)
        passed, report = rdfstore.compare(dataset, read_table(spark, table, rdfstore))
        report.update(published=False, action="check-existing")
    else:
        passed, report = publish_selection(spark, table, dataset, rdfstore)
        report["action"] = "first-load"
    if model_dataset is not None:
        report["model_dataset_sha256"] = model_sha256
    if technical_dataset is not None:
        report["technical_dataset_sha256"] = technical_sha256
    return passed, dict(report, source_commit=commit, table=table)


def replace_verified(spark, bundle, index, table, *, previous_bundle, previous_index,
                     model_dataset=None, model_sha256=None, previous_model_dataset=None, previous_model_sha256=None,
                     technical_dataset=None, technical_sha256=None, previous_technical_dataset=None,
                     previous_technical_sha256=None):
    """Replace a dedicated table that matches the verified previous package."""
    dataset, commit, rdfstore = selection(bundle, index, table, model_dataset=model_dataset, model_sha256=model_sha256,
                                          technical_dataset=technical_dataset, technical_sha256=technical_sha256)
    previous, previous_commit, _ = selection(
        previous_bundle, previous_index, table,
        model_dataset=previous_model_dataset, model_sha256=previous_model_sha256,
        technical_dataset=previous_technical_dataset, technical_sha256=previous_technical_sha256)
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
    if model_dataset is not None:
        report["model_dataset_sha256"] = model_sha256
    if technical_dataset is not None:
        report["technical_dataset_sha256"] = technical_sha256
    if previous_model_dataset is not None:
        report["previous_model_dataset_sha256"] = previous_model_sha256
    if previous_technical_dataset is not None:
        report["previous_technical_dataset_sha256"] = previous_technical_sha256
    return current, dict(report, action="replace", source_commit=commit, previous_commit=previous_commit, table=table)


def reset_verified(spark, bundle, index, table, *, model_dataset=None, model_sha256=None,
                   technical_dataset=None, technical_sha256=None):
    """Reset a verified selection or remove only its selected deployment overlay."""
    if technical_dataset is not None or technical_sha256 is not None:
        passed, report = replace_verified(
            spark, bundle, index, table, previous_bundle=bundle, previous_index=index,
            model_dataset=model_dataset, model_sha256=model_sha256,
            previous_model_dataset=model_dataset, previous_model_sha256=model_sha256,
            previous_technical_dataset=technical_dataset, previous_technical_sha256=technical_sha256)
        return passed, dict(report, action="reset-technical")
    if model_dataset is not None or model_sha256 is not None:
        passed, report = replace_verified(
            spark, bundle, index, table, previous_bundle=bundle, previous_index=index,
            previous_model_dataset=model_dataset, previous_model_sha256=model_sha256)
        return passed, dict(report, action="reset-models")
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
