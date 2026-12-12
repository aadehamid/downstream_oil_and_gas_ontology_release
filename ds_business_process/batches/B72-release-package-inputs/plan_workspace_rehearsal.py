"""Print a SQL plan for a disposable Databricks discovery rehearsal."""

from argparse import ArgumentParser
import json
import re

TOKEN = re.compile(r"[a-z0-9]{12,24}")
CATALOG = re.compile(r"[a-z][a-z0-9_]{0,63}")


def rehearsal_plan(source_catalog, output_catalog, run_token):
    if not all(CATALOG.fullmatch(catalog) for catalog in (source_catalog, output_catalog)):
        raise ValueError("Use simple lower-case catalog names from the two approved practice catalogs.")
    if source_catalog == output_catalog:
        raise ValueError("Use two separate practice catalogs for the cross-catalog lineage rehearsal.")
    if not TOKEN.fullmatch(run_token):
        raise ValueError("Use a fresh token of 12 to 24 lower-case letters or digits.")

    schema = f"ontology_rehearsal_{run_token}"
    source_schema = f"{source_catalog}.{schema}"
    output_schema = f"{output_catalog}.{schema}"
    source_scope = f"`{source_catalog}`.`{schema}`"
    output_scope = f"`{output_catalog}`.`{schema}`"
    source = f"{source_scope}.`shipment_readings`"
    target = f"{output_scope}.`shipment_summary`"
    view = f"{output_scope}.`shipment_metrics`"
    source_name = f"{source_schema}.shipment_readings"
    target_name = f"{output_schema}.shipment_summary"
    view_name = f"{output_schema}.shipment_metrics"
    source_query = "SELECT shipment_id, amount, amount - previous_amount AS"
    metric_view = f"""CREATE VIEW {view} WITH METRICS LANGUAGE YAML AS $$
version: 0.1
source: {json.dumps(target)}
dimensions:
  - name: shipment_id
    expr: shipment_id
measures:
  - name: total_amount
    expr: SUM(amount)
$$"""

    return {
        "scope": {"source": source_schema, "output": output_schema},
        "expected": {
            "tables": [
                {"name": source_name},
                {"name": target_name, "columns": [{"name": "amount_delta"}]},
                {"name": view_name},
            ],
            "table_edges": [{"source": source_name, "target": target_name},
                            {"source": target_name, "target": view_name}],
            "managed_schemas": [source_schema, output_schema],
        },
        "setup": [
            f"CREATE SCHEMA {source_scope}",
            f"CREATE SCHEMA {output_scope}",
            f"CREATE TABLE {source} (shipment_id INT, amount DECIMAL(10,2), previous_amount DECIMAL(10,2)) USING DELTA",
            f"INSERT INTO {source} VALUES (1, 10.50, 8.00), (2, 20.25, 18.00)",
            f"CREATE TABLE {target} USING DELTA AS {source_query} amount_delta FROM {source}",
            metric_view,
        ],
        "rename": [
            f"CREATE OR REPLACE TABLE {target} USING DELTA AS {source_query} amount_change FROM {source}",
        ],
        "cleanup": [
            f"DROP VIEW {view}",
            f"DROP TABLE {target}",
            f"DROP TABLE {source}",
            f"DROP SCHEMA {output_scope} RESTRICT",
            f"DROP SCHEMA {source_scope} RESTRICT",
        ],
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--source-catalog", required=True)
    parser.add_argument("--output-catalog", required=True)
    parser.add_argument("--run-token", required=True)
    args = parser.parse_args()
    try:
        plan = rehearsal_plan(args.source_catalog, args.output_catalog, args.run_token)
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps(plan, indent=2))


if __name__ == "__main__":
    main()
