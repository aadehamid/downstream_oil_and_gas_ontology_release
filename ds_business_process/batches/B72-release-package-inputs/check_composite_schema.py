"""Capture or compare the schema visible through two Neo4j composite aliases."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import re

from neo4j import GraphDatabase, READ_ACCESS, unit_of_work
from neo4j.exceptions import DriverError, Neo4jError

from build_index import operator_directory, read_operator_file
from check_neo4j_projection import read_login


NAME = re.compile(r"[A-Za-z][A-Za-z0-9_-]*")
USE = "USE graph.byName($graph)\n"
IDENTITY = USE + "CALL db.info() YIELD id, name RETURN id, name"
SCHEMA = {
    "labels": (USE + "MATCH (n) UNWIND labels(n) AS label RETURN DISTINCT label", ("label",)),
    "properties": (USE + "MATCH (n) UNWIND labels(n) AS label UNWIND keys(n) AS key "
                   "RETURN DISTINCT label, key", ("label", "key")),
    "relationships": (USE + "MATCH (a)-[r]->(b) UNWIND labels(a) AS start UNWIND labels(b) AS end "
                      "RETURN DISTINCT start, type(r) AS type, end", ("start", "type", "end")),
}


def constituents(composite, reference, governance):
    if not all(NAME.fullmatch(name) for name in (composite, reference, governance)):
        raise ValueError("Use plain names for the composite database and both constituent aliases.")
    if reference.casefold() == governance.casefold():
        raise ValueError("Select two distinct constituent aliases.")
    return {"reference": f"{composite}.{reference}", "governance": f"{composite}.{governance}"}


def inventory(tx, aliases):
    observed = {}
    for role, alias in aliases.items():
        identity = tx.run(IDENTITY, graph=alias).single(strict=True)
        if any(not isinstance(identity[key], str) or not identity[key] for key in ("id", "name")):
            raise ValueError("The constituent did not return a database identity.")
        schema = {}
        for kind, (query, keys) in SCHEMA.items():
            entries = {tuple(row[key] for key in keys) for row in tx.run(query, graph=alias)}
            schema[kind] = [list(entry) for entry in sorted(entries)]
        observed[role] = {"alias": alias, "databaseId": identity["id"],
                          "databaseName": identity["name"], "schema": schema}
    if len({graph["databaseId"] for graph in observed.values()}) != len(observed):
        raise ValueError("The two aliases resolve to the same database.")
    return observed


def capture(login, reference, governance, driver_factory=GraphDatabase.driver):
    composite = login["NEO4J_DATABASE"]
    aliases = constituents(composite, reference, governance)
    with driver_factory(login["NEO4J_URI"], auth=(login["NEO4J_USERNAME"], login["NEO4J_PASSWORD"]),
                        connection_timeout=5, max_transaction_retry_time=0) as driver:
        with driver.session(database=composite, default_access_mode=READ_ACCESS) as session:
            observed = session.execute_read(unit_of_work(timeout=120)(inventory), aliases)
    return {"format": 1, "composite": composite, "constituents": observed}


def approved_schema(path, expected_digest, composite, aliases):
    raw = read_operator_file(path)
    if sha256(raw).hexdigest() != expected_digest:
        raise ValueError("The approved schema differs from its reviewed SHA-256.")
    expected = json.loads(raw)
    if (not isinstance(expected, dict) or expected.get("format") != 1
            or expected.get("composite") != composite
            or not isinstance(expected.get("constituents"), dict)):
        raise ValueError("Use an approved schema captured from the configured composite database.")
    recorded_aliases = {role: item.get("alias") for role, item in expected["constituents"].items()
                        if isinstance(item, dict)}
    if recorded_aliases != aliases:
        raise ValueError("The approved schema names different constituent aliases.")
    return expected


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("capture", "check"))
    parser.add_argument("--release-tree", type=Path, required=True)
    parser.add_argument("--login", type=Path, required=True)
    parser.add_argument("--reference-alias", required=True)
    parser.add_argument("--governance-alias", required=True)
    parser.add_argument("--approved-schema", type=Path)
    parser.add_argument("--approved-sha256")
    args = parser.parse_args(argv)
    checking = args.action == "check"
    if checking != bool(args.approved_schema) or checking != bool(args.approved_sha256):
        parser.error("Supply the approved schema and its SHA-256 for check only.")
    try:
        login = read_login(args.login, operator_directory(args.release_tree))
        composite = login["NEO4J_DATABASE"]
        aliases = constituents(composite, args.reference_alias, args.governance_alias)
        expected = approved_schema(args.approved_schema, args.approved_sha256, composite, aliases) if checking else None
        actual = capture(login, args.reference_alias, args.governance_alias)
    except (OSError, ValueError, TypeError, KeyError) as error:
        parser.exit(2, f"{error}\n")
    except (DriverError, Neo4jError):
        parser.exit(2, "The read-only Neo4j connection or schema query failed. Check the configured target and access.\n")
    if not checking:
        print(json.dumps(actual, indent=2, sort_keys=True))
        return 0
    matches = expected == actual
    print(json.dumps({"matches": matches, "approvedSha256": args.approved_sha256}))
    return 0 if matches else 1


if __name__ == "__main__":
    raise SystemExit(main())
