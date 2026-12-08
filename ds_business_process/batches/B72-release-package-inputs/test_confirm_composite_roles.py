"""Exercise proposal and confirmation against both constituent schemas."""

from copy import deepcopy
from hashlib import sha256
import json

import pytest

from composite_question_roles import LABEL, PATH, PROPERTY, ROLES
from confirm_composite_roles import main, propose, read_schemas, verify


@pytest.fixture
def captured():
    report = {"format": 1, "composite": "training", "constituents": {
        name: {"alias": f"training.{name}", "databaseId": f"{name}-id", "databaseName": name,
               "schema": {"labels": [], "properties": [], "relationships": []}}
        for name in ("reference", "governance")
    }}
    by_name = {role.name: role.candidates[0] for role in ROLES}
    for role in ROLES:
        schema = report["constituents"][role.graph]["schema"]
        name = by_name[role.name]
        if role.kind == LABEL:
            schema["labels"].append([name])
        elif role.kind == PROPERTY:
            schema["properties"].append([by_name[role.on], name])
        elif role.kind == PATH:
            schema["labels"].append(["SourceInventory"])
            schema["relationships"].extend([
                [by_name[role.start], name, "SourceInventory"],
                ["SourceInventory", role.candidates[1], by_name[role.ends[0]]],
            ])
        else:
            schema["relationships"].append([by_name[role.start], name, by_name[role.ends[0]]])
    for item in report["constituents"].values():
        for name, rows in item["schema"].items():
            item["schema"][name] = [list(row) for row in sorted({tuple(row) for row in rows})]
    return report


def test_proposal_refuses_to_guess_an_ambiguous_label(captured):
    captured["constituents"]["governance"]["schema"]["labels"].append(["SourceSystem"])
    schema = read_schemas(captured)
    planned = propose(schema, "approved")
    assert planned["bindings"]["system.node"] is None
    assert planned["bindings"]["system.code"] is None
    with pytest.raises(ValueError, match=r"required role system\.node"):
        verify(planned, schema, "approved")


def test_selected_path_must_be_contiguous_and_in_the_governance_graph(captured):
    schema = read_schemas(captured)
    map_doc = propose(schema, "approved")
    route = [["DataSystem", "HOSTS", "SourceInventory"], ["SourceInventory", "CONTAINS", "Table"]]
    assert map_doc["bindings"]["system_to_table"] == route
    verify(map_doc, schema, "approved")
    map_doc["bindings"]["system_to_table"] = route[::-1]
    with pytest.raises(ValueError, match="system_to_table"):
        verify(map_doc, schema, "approved")
    map_doc["bindings"]["system_to_table"] = route
    altered = deepcopy(schema)
    altered["governance"]["relationships"].remove(tuple(route[1]))
    altered["reference"]["relationships"].add(tuple(route[1]))
    with pytest.raises(ValueError, match="system_to_table"):
        verify(map_doc, altered, "approved")


def test_ambiguous_paths_remain_open_for_review(captured):
    schema = captured["constituents"]["governance"]["schema"]
    schema["labels"].append(["SecondaryInventory"])
    schema["relationships"].extend([
        ["DataSystem", "HOSTS", "SecondaryInventory"], ["SecondaryInventory", "CONTAINS", "Table"],
    ])
    schema = read_schemas(captured)
    planned = propose(schema, "approved")
    assert planned["bindings"]["system_to_table"] is None
    planned["bindings"]["system_to_table"] = [
        ["DataSystem", "HOSTS", "SecondaryInventory"], ["SecondaryInventory", "CONTAINS", "Table"],
    ]
    verify(planned, schema, "approved")


def test_cli_checks_both_digests_for_the_reviewed_files(captured, tmp_path, capsys):
    source = tmp_path / "schema.json"
    target = tmp_path / "mapping.json"
    source.write_text(json.dumps(captured), encoding="utf-8")
    source_sha = sha256(source.read_bytes()).hexdigest()
    args = ["--schema", str(source), "--schema-sha256", source_sha]
    assert main(["propose", *args]) == 0
    target.write_text(capsys.readouterr().out, encoding="utf-8")
    map_sha = sha256(target.read_bytes()).hexdigest()
    command = ["verify", *args, "--mapping", str(target), "--mapping-sha256", map_sha]
    assert main(command) == 0
    assert json.loads(capsys.readouterr().out)["verified"]
    target.write_bytes(target.read_bytes() + b"\n")
    with pytest.raises(SystemExit) as refusal:
        main(command)
    assert refusal.value.code == 2
    assert "role map differs from its reviewed SHA-256" in capsys.readouterr().err
    source.write_bytes(source.read_bytes() + b"\n")
    with pytest.raises(SystemExit):
        main(command)
    assert "composite schema differs from its reviewed SHA-256" in capsys.readouterr().err


def test_refuses_capture_of_same_database_through_two_aliases(captured):
    captured["constituents"]["reference"]["databaseId"] = captured["constituents"]["governance"]["databaseId"]
    with pytest.raises(ValueError, match="two distinct constituent databases"):
        read_schemas(captured)


def test_confirms_multiple_routes_but_refuses_duplicates(captured):
    graph = captured["constituents"]["governance"]["schema"]
    graph["labels"].append(["AlternateInventory"])
    graph["relationships"].extend([
        ["DataSystem", "HOSTS", "AlternateInventory"], ["AlternateInventory", "CONTAINS", "Table"],
    ])
    schemas = read_schemas(captured)
    mapping = propose(schemas, "checked")
    paths = [
        [["DataSystem", "HOSTS", "SourceInventory"], ["SourceInventory", "CONTAINS", "Table"]],
        [["DataSystem", "HOSTS", "AlternateInventory"], ["AlternateInventory", "CONTAINS", "Table"]],
    ]
    mapping["bindings"]["system_to_table"] = paths
    verify(mapping, schemas, "checked")
    paths.append(paths[0])
    with pytest.raises(ValueError, match="system_to_table"):
        verify(mapping, schemas, "checked")
