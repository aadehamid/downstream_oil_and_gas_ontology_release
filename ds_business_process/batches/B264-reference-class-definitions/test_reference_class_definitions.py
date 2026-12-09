"""Verify the four definition replacements and the structural replay."""

from hashlib import sha256
import json
from pathlib import Path
import subprocess

import pytest
from rdflib import Graph, Literal, URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import SKOS

from ds_business_process.validation.replay_structural_annotations import predecessor_outputs, replay

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
REPO = PROJECT.parent
PRIOR = "29cc98174c48d9b41e47961b6c08174f2fc92129"
CASES = json.loads((HERE / "definitions.json").read_text(encoding="utf-8"))


def prior_bytes(relative):
    return subprocess.check_output(
        ["git", "show", f"{PRIOR}:ds_business_process/{relative}"], cwd=REPO
    )


@pytest.mark.parametrize("case", CASES, ids=[case["module"] for case in CASES])
def test_only_the_reviewed_definition_and_manifest_change(case, tmp_path):
    module = case["module"]
    relative = Path("ontology") / module / f"{module}.ttl"
    manifest = relative.with_name("manifest.json")
    term = URIRef(case["class"])
    before = Graph().parse(data=prior_bytes(relative).decode("utf-8"), format="turtle")
    assert set(before.objects(term, SKOS.definition)) == {Literal(case["before"], lang="en")}
    before.set((term, SKOS.definition, Literal(case["approved_wording"], lang="en")))
    assert isomorphic(before, Graph().parse(PROJECT / relative))
    wanted = json.loads(prior_bytes(manifest))
    wanted["files"][relative.name] = sha256((PROJECT / relative).read_bytes()).hexdigest()
    wanted["decisions"].append("DSBP-DEC-0404")
    assert json.loads((PROJECT / manifest).read_bytes()) == wanted

    if module == "market-data":
        for path in (relative, manifest):
            target = tmp_path / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(prior_bytes(path))
        subprocess.run(
            ["git", "apply", "--whitespace=error-all", str(HERE / f"{module}-reviewed-edits.patch")],
            cwd=tmp_path,
            check=True,
        )
        files = {path: (tmp_path / path).read_bytes() for path in (relative, manifest)}
    else:
        files = replay(module, *predecessor_outputs(module))
    assert all((PROJECT / path).read_bytes() == data for path, data in files.items())
