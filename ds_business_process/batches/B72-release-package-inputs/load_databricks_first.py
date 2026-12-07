"""Load a verified package into a new, dedicated Delta table from an owner's notebook."""

from load_fuseki import release_dataset


def load_first(spark, bundle, index, table):
    """Return a pass flag and a report. An existing table is checked without writes.

    The workspace owner supplies a Spark session and a fully qualified target.
    Use an unmarked, verified package selection. The owner controls write access
    to the target and its schema during the operation.
    """
    if not isinstance(table, str) or table.count(".") != 2:
        raise ValueError("Use a fully qualified catalog.schema.table name.")
    dataset, commit, rdfstore = release_dataset(bundle, index)

    class FirstLoadStore(rdfstore.SparkStore):
        def promote(self):
            # An unconditional create refuses a target another operation created
            # after tableExists. The round trip still cleans its own staging table.
            self.spark.sql(f"CREATE TABLE {self.table} USING DELTA AS SELECT * FROM {self.staging}")

        def _export(self, table):
            rows = self.spark.sql(f"SELECT {', '.join(rdfstore.COLUMNS)} FROM {table}").collect()
            result = rdfstore.from_rows(tuple(row) for row in rows)
            if len(result) != len(rows):
                raise ValueError("The Delta table has more than one row for an RDF quad.")
            return result

    store = FirstLoadStore(spark, table)
    if spark.catalog.tableExists(table):
        passed, report = rdfstore.compare(dataset, store.export())
        report.update(published=False, action="check-existing")
    else:
        passed, report = rdfstore.roundtrip(store, dataset)
        report["action"] = "first-load"
    return passed, dict(report, source_commit=commit, table=table)
