"""Propose or verify reviewed roles against a captured composite schema."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path

from build_index import read_operator_file
from composite_question_roles import LABEL, PATH, PROPERTY, ROLES

SCHEMA = {"labels": 1, "properties": 2, "relationships": 3}
MAX_PATH = 5


def read_confirmed(path, digest, label):
    raw = read_operator_file(path)
    if sha256(raw).hexdigest() != digest:
        raise ValueError(f"The {label} differs from its reviewed SHA-256.")

    def unique_object(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError(f"The {label} repeats a JSON field.")
        return result

    return json.loads(raw, object_pairs_hook=unique_object)


def read_schemas(report):
    if (not isinstance(report, dict) or type(report.get("format")) is not int or report["format"] != 1
            or not isinstance(report.get("composite"), str) or not report["composite"]
            or not isinstance(report.get("constituents"), dict)
            or set(report["constituents"]) != {"governance", "reference"}):
        raise ValueError("Use a format 1 composite capture with both named constituents.")
    observed = {}
    ids = set()
    aliases = set()
    for constituent, item in report["constituents"].items():
        if (not isinstance(item, dict)
                or any(not isinstance(item.get(key), str) or not item[key] for key in ("alias", "databaseId", "databaseName"))
                or not isinstance(item.get("schema"), dict) or set(item["schema"]) != set(SCHEMA)):
            raise ValueError(f"The captured {constituent} schema has missing fields.")
        prefix = f"{report['composite']}."
        if not item["alias"].startswith(prefix) or not item["alias"][len(prefix):]:
            raise ValueError(f"The captured {constituent} alias differs from its composite.")
        ids.add(item["databaseId"])
        aliases.add(item["alias"].casefold())
        schema = {}
        for name, width in SCHEMA.items():
            rows = item["schema"][name]
            if not isinstance(rows, list) or any(
                not isinstance(row, list) or len(row) != width
                or any(not isinstance(token, str) or not token.strip() for token in row)
                for row in rows
            ):
                raise ValueError(f"The captured {constituent} schema has invalid {name}.")
            schema[name] = {tuple(row) for row in rows}
            if len(schema[name]) != len(rows):
                raise ValueError(f"The captured {constituent} schema repeats {name}.")
        observed[constituent] = schema
    if len(ids) != 2 or len(aliases) != 2:
        raise ValueError("Use captures from two distinct constituent databases and aliases.")
    return observed


def label_ends(role, bindings):
    return {bindings[name] for name in role.ends if isinstance(bindings[name], str)}


def path_choices(edges, start, ends, preferred):
    """Return up to two shortest distinct directed paths of preferred edge types."""
    if not isinstance(start, str) or not ends or start in ends:
        return []
    linked = {}
    for edge in sorted(edges):
        if edge[1] in preferred:
            linked.setdefault(edge[0], []).append(edge)
    frontier = {start: [()]}
    reached = {start}
    for _ in range(MAX_PATH):
        next_frontier = {}
        for vertex, paths in frontier.items():
            for edge in linked.get(vertex, ()):
                if edge[2] not in reached:
                    candidates = next_frontier.setdefault(edge[2], [])
                    candidates.extend((path + (edge,) for path in paths[:2 - len(candidates)]))
        found = [path for end in sorted(ends) for path in next_frontier.get(end, ())]
        if found or not next_frontier:
            return found[:2]
        reached.update(next_frontier)
        frontier = next_frontier
    return []


def propose(schemas, schema_digest):
    bindings = {role.name: None for role in ROLES}
    for role in sorted(ROLES, key=lambda role: role.kind != LABEL):
        observed = schemas[role.graph]
        names = set(role.candidates)
        if role.kind == LABEL:
            choices = [name for (name,) in observed["labels"] if name in names]
        elif role.kind == PROPERTY:
            choices = [key for label, key in observed["properties"] if label == bindings[role.on] and key in names]
        else:
            start = bindings[role.start]
            ends = label_ends(role, bindings)
            edges = observed["relationships"]
            if role.kind == PATH:
                choices = [[list(edge) for edge in path] for path in path_choices(edges, start, ends, names)]
            else:
                choices = sorted({rel for left, rel, right in edges if left == start and right in ends and rel in names})
        if len(choices) == 1:
            bindings[role.name] = choices[0]
    return {"format": 1, "schemaSha256": schema_digest, "bindings": bindings}



def ordered_paths(value):
    """Read a single path or a list of independently reviewed paths."""
    if not isinstance(value, list) or not value or not isinstance(value[0], list) or not value[0]:
        return []
    return value if isinstance(value[0][0], list) else [value]


def valid_path(value, edges, start, ends):
    if not isinstance(value, list) or not 1 <= len(value) <= MAX_PATH:
        return False
    node = start
    for edge in value:
        if (not isinstance(edge, list) or len(edge) != 3 or any(not isinstance(token, str) for token in edge)
                or edge[0] != node or tuple(edge) not in edges):
            return False
        node = edge[2]
    return node in ends


def verify(mapping, schemas, schema_digest):
    if (not isinstance(mapping, dict) or set(mapping) != {"format", "schemaSha256", "bindings"}
            or type(mapping["format"]) is not int or mapping["format"] != 1 or mapping["schemaSha256"] != schema_digest
            or not isinstance(mapping["bindings"], dict) or set(mapping["bindings"]) != {role.name for role in ROLES}):
        raise ValueError("Use a format 1 role map for the exact reviewed schema and all declared roles.")
    bindings = mapping["bindings"]
    for role in ROLES:
        value = bindings[role.name]
        if value is None:
            if role.required:
                raise ValueError(f"Select a binding for required role {role.name}.")
            continue
        graph = schemas[role.graph]
        if role.kind == LABEL:
            valid = isinstance(value, str) and (value,) in graph["labels"]
        elif role.kind == PROPERTY:
            valid = isinstance(value, str) and (bindings[role.on], value) in graph["properties"]
        else:
            start, ends = bindings[role.start], label_ends(role, bindings)
            edges = graph["relationships"]
            if role.kind == PATH:
                paths = ordered_paths(value)
                valid = bool(paths) and all(valid_path(path, edges, start, ends) for path in paths)
                if valid:
                    valid = len(paths) == len({tuple(map(tuple, path)) for path in paths})
            else:
                valid = isinstance(value, str) and any(
                    (start, value, end) in edges for end in ends
                )
        if not valid:
            raise ValueError(f"The captured schema does not support the selected binding for {role.name}.")


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("propose", "verify"))
    parser.add_argument("--schema", type=Path, required=True)
    parser.add_argument("--schema-sha256", required=True)
    parser.add_argument("--mapping", type=Path)
    parser.add_argument("--mapping-sha256")
    args = parser.parse_args(argv)
    checking = args.action == "verify"
    if checking != bool(args.mapping) or checking != bool(args.mapping_sha256):
        parser.error("Supply the reviewed map and its SHA-256 for verify only.")
    try:
        schemas = read_schemas(read_confirmed(args.schema, args.schema_sha256, "composite schema"))
        if checking:
            mapping = read_confirmed(args.mapping, args.mapping_sha256, "role map")
            verify(mapping, schemas, args.schema_sha256)
            result = {"schemaSha256": args.schema_sha256, "mappingSha256": args.mapping_sha256, "verified": True}
        else:
            result = propose(schemas, args.schema_sha256)
    except (OSError, TypeError, ValueError) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
