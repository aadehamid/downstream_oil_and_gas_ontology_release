"""Replay the pinned mapping and schema as inputs to the current question plans."""

from hashlib import sha256
import json
from pathlib import Path
import subprocess

from composite_question_roles import PATH, ROLES
from confirm_composite_roles import path_choices, propose, read_schemas, verify
from render_composite_question import render

REPO = Path(__file__).resolve().parents[3]
BASELINE = "ddf6b68b614c8ae5cdaeb935fe435562bf2678d0"
FIXTURES = "kpi_store/tests/fixtures/questions"
FIELDS = {"labels": ("label",), "properties": ("label", "key"), "relationships": ("start", "type", "end")}


def fixture(name):
    raw = subprocess.check_output(
        ["git", "--no-replace-objects", "cat-file", "blob", f"{BASELINE}:{FIXTURES}/{name}"], cwd=REPO,
    )
    return json.loads(raw)


def test_frozen_schema_and_map_render_all_four_questions():
    original = fixture("schema.json")
    previous = fixture("mapping.json")["roles"]
    captures = {}
    for role, legacy in (("governance", "governance"), ("reference", "bpa")):
        schema = {}
        for name, keys in FIELDS.items():
            schema[name] = [list(row) for row in sorted({tuple(item[key] for key in keys)
                                                        for item in original[legacy][name]})]
        captures[role] = {"alias": f"rehearsal.{role}", "databaseId": role, "databaseName": role, "schema": schema}
    report = {"format": 1, "composite": "rehearsal", "constituents": captures}
    digest = sha256(json.dumps(report, sort_keys=True).encode()).hexdigest()
    schemas = read_schemas(report)
    candidate = propose(schemas, digest)
    bindings = {role.name: previous[role.name]["value"] for role in ROLES}
    for role in ROLES:
        old = bindings[role.name]
        if role.kind != PATH or old is None:
            continue
        paths = path_choices(schemas[role.graph]["relationships"], bindings[role.start],
                             {bindings[end] for end in role.ends}, set(old["types"]))
        assert paths and all(len(path) <= old["max_hops"] for path in paths)
        # Schema and Legacy can label the same inventory node in the frozen graph.
        # Keep both schema witnesses to preserve the earlier type-based route.
        bindings[role.name] = [[list(edge) for edge in path] for path in paths]
    mapping = {**candidate, "bindings": bindings}
    verify(mapping, schemas, digest)
    aliases = {role: item["alias"] for role, item in captures.items()}
    for question, parameters in (("q1", {}), ("q4", {"system": "Example source"}),
                                 ("q6", {"kpi": "Example measure"}), ("q7", {})):
        planned = render(question, mapping, parameters, aliases)
        assert "{{" not in planned.query
        assert planned.params["system_to_table_paths"] == bindings["system_to_table"]
        assert all(planned.params[key] == value for key, value in parameters.items())
