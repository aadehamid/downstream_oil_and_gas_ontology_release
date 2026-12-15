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
KPI_AFTER_B264 = "ce9e0825eedd5268fe1aa6ff8a5431c25f9e474d"
# B269 rewrote the other modules' texts (DSBP-DEC-0427); this is the last revision before it.
BEFORE_B269 = "46e2996a228209f15a03e84a342641252ce7399d"
CASES = json.loads((HERE / "definitions.json").read_text(encoding="utf-8"))


def revision_bytes(relative, revision=PRIOR):
    return subprocess.check_output(
        ["git", "show", f"{revision}:ds_business_process/{relative.as_posix()}"], cwd=REPO
    )


@pytest.mark.parametrize("case", CASES, ids=[case["module"] for case in CASES])
def test_only_the_reviewed_definition_and_manifest_change(case, tmp_path):
    module = case["module"]
    relative = Path("ontology") / module / f"{module}.ttl"
    manifest = relative.with_name("manifest.json")
    term = URIRef(case["class"])
    def reviewed_bytes(path):
        if module == "kpi":
            return revision_bytes(path, KPI_AFTER_B264)
        return revision_bytes(path, BEFORE_B269)

    before = Graph().parse(data=revision_bytes(relative).decode("utf-8"), format="turtle")
    assert set(before.objects(term, SKOS.definition)) == {Literal(case["before"], lang="en")}
    before.set((term, SKOS.definition, Literal(case["approved_wording"], lang="en")))
    assert isomorphic(before, Graph().parse(data=reviewed_bytes(relative).decode("utf-8"), format="turtle"))
    wanted = json.loads(revision_bytes(manifest))
    wanted["files"][relative.name] = sha256(reviewed_bytes(relative)).hexdigest()
    wanted["decisions"].append("DSBP-DEC-0404")
    assert json.loads(reviewed_bytes(manifest)) == wanted

    if module == "market-data":
        for path in (relative, manifest):
            target = tmp_path / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(revision_bytes(path))
        subprocess.run(
            ["git", "-c", "core.autocrlf=false", "apply", "--whitespace=error-all",
             str(HERE / f"{module}-reviewed-edits.patch")],
            cwd=tmp_path,
            check=True,
        )
        files = {path: (tmp_path / path).read_bytes() for path in (relative, manifest)}
    else:
        files = replay(module, *predecessor_outputs(module), through=HERE.name)
    assert all(reviewed_bytes(path) == data for path, data in files.items())
