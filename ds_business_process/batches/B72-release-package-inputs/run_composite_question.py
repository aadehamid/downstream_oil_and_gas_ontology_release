"""Plan or ask a fixed deployment question against an approved Neo4j composite."""

from argparse import ArgumentParser
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys

from neo4j import GraphDatabase, READ_ACCESS, unit_of_work
from neo4j.exceptions import DriverError, Neo4jError

from build_index import operator_directory, read_operator_file
from check_composite_schema import constituents, inventory, read_login
from confirm_composite_roles import read_confirmed, read_schemas, verify
from render_composite_question import GRAPH_PARAMS, QUESTIONS, RenderError, render

LANGUAGE_TAG = re.compile(r"@[A-Za-z]{2,8}(?:-[A-Za-z0-9]{1,8})*$")


def plain(value):
    if isinstance(value, dict):
        return {key: plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(item) for item in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return value.isoformat() if hasattr(value, "isoformat") else str(value)


def ask(login, approved, query, aliases, driver_factory=GraphDatabase.driver):
    """Check both constituent schemas in the same read transaction as the answer."""
    composite = login["NEO4J_DATABASE"]
    if approved["composite"] != composite:
        raise ValueError("The login and approved schema name different composite databases.")

    @unit_of_work(timeout=120)
    def work(tx):
        if inventory(tx, aliases) != approved["constituents"]:
            raise ValueError("The composite schema or database identities changed. Obtain a reviewed capture.")
        result = tx.run(query.query, query.params)
        columns = list(result.keys())
        rows = []
        for record in result:
            row = plain(record.data())
            for column in query.language_tagged:
                if isinstance(row.get(column), str):
                    row[column] = LANGUAGE_TAG.sub("", row[column])
            rows.append(row)
        return columns, rows

    with driver_factory(login["NEO4J_URI"], auth=(login["NEO4J_USERNAME"], login["NEO4J_PASSWORD"]),
                        connection_timeout=5, max_transaction_retry_time=0) as driver:
        with driver.session(database=composite, default_access_mode=READ_ACCESS) as session:
            return session.execute_read(work)


def main(argv=None, *, stdout=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("plan", "ask"))
    parser.add_argument("question", choices=QUESTIONS)
    parser.add_argument("--schema", type=Path, required=True)
    parser.add_argument("--schema-sha256", required=True)
    parser.add_argument("--mapping", type=Path, required=True)
    parser.add_argument("--mapping-sha256", required=True)
    parser.add_argument("--parameters", type=Path)
    parser.add_argument("--release-tree", type=Path)
    parser.add_argument("--login", type=Path)
    parser.add_argument("--format", choices=("json", "csv"), default="json")
    args = parser.parse_args(argv)
    asking = args.action == "ask"
    if asking != bool(args.release_tree) or asking != bool(args.login):
        parser.error("Supply the release tree and Neo4j login for ask only.")
    if not asking and args.format != "json":
        parser.error("Plan prints JSON. CSV is available for answers.")
    stdout = sys.stdout if stdout is None else stdout
    try:
        approved = read_confirmed(args.schema, args.schema_sha256, "composite schema")
        schemas = read_schemas(approved)
        mapping = read_confirmed(args.mapping, args.mapping_sha256, "role map")
        verify(mapping, schemas, args.schema_sha256)
        aliases = {role: item["alias"] for role, item in approved["constituents"].items()}
        composite = approved["composite"]
        if aliases != constituents(composite, aliases["reference"].split(".", 1)[1],
                                   aliases["governance"].split(".", 1)[1]):
            raise ValueError("Use the two approved constituent names of the composite.")
        params = json.loads(read_operator_file(args.parameters)) if args.parameters else {}
        if not isinstance(params, dict):
            raise ValueError("Supply question parameters as a JSON object.")
        query = render(args.question, mapping, params, aliases)
        answer = {"question": query.question, "title": query.title, "schemaSha256": args.schema_sha256,
                  "mappingSha256": args.mapping_sha256, "roles": list(query.roles)}
        if asking:
            login = read_login(args.login, operator_directory(args.release_tree))
            columns, rows = ask(login, approved, query, aliases)
            answer.update(parameters={key: value for key, value in query.params.items() if key not in GRAPH_PARAMS.values()},
                          askedAt=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                          columns=columns, rows=rows)
        else:
            answer.update(query=query.query, parameters=query.params)
    except (OSError, ValueError, TypeError, KeyError, RenderError) as error:
        parser.exit(2, f"{error}\n")
    except (DriverError, Neo4jError):
        parser.exit(2, "The read-only Neo4j connection or question failed. Check the approved target and access.\n")
    if args.format == "csv":
        writer = csv.writer(stdout, lineterminator="\n")
        writer.writerow(answer["columns"])
        for row in answer["rows"]:
            writer.writerow([json.dumps(row[key], ensure_ascii=False) if isinstance(row[key], (dict, list))
                             else row[key] for key in answer["columns"]])
    else:
        print(json.dumps(answer, indent=2, ensure_ascii=False), file=stdout)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
