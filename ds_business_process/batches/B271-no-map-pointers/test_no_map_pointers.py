"""Check that no published graph points its reader to the migration map, which stays with the maintainer and does
not ship (DSBP-DEC-0431, item 5)."""

from pathlib import Path
import runpy
import subprocess
from types import SimpleNamespace

import pytest
from rdflib import Graph, Literal, URIRef
from rdflib.compare import graph_diff, to_isomorphic
from rdflib.namespace import DCTERMS

from ds_business_process.validation.dsbp_checks import company_neutral
from ds_business_process.validation.replay_structural_annotations import INPUTS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
REPO = PROJECT.parent
HISTORY = runpy.run_path(str(HERE.parent / "B270-history-out-of-graph/test_history_out_of_graph.py"))
RELEASE_FILES = HISTORY["B270_FILES"]
BEFORE = HISTORY["B270_REVISION"]
BUILD = runpy.run_path(str(HERE / "build_candidate.py"))
MODULES = ("kpi", "lane", "organization", "party", "system", "value-stream")
MODULE_IRI = "https://w3id.org/ds-bp/ontology/modules/"
POINTERS = ("migration map", "migration/")


def revision_graph(relative, revision=BEFORE):
    data = subprocess.check_output(["git", "show", f"{revision}:ds_business_process/{relative}"], cwd=REPO)
    return Graph().parse(data=data, format="turtle")


def test_build_reproduces_current_core(tmp_path):
    outputs = {flag: tmp_path / path.name for flag, path in RELEASE_FILES.items()}
    parameters = {flag.removeprefix("--").replace("-", "_"): path for flag, path in outputs.items()}
    BUILD["WRITER"]["write_outputs"](BUILD["build"](), SimpleNamespace(**parameters), canonical_end=True)
    for flag, path in outputs.items():
        assert path.read_bytes() == RELEASE_FILES[flag].read_bytes(), path.name


@pytest.mark.parametrize("module", ("core", *MODULES))
def test_only_the_module_description_changes(module):
    relative = f"ontology/{module}/{module}.ttl"
    _, gone, added = graph_diff(to_isomorphic(revision_graph(relative)),
                                to_isomorphic(Graph().parse(PROJECT / relative)))
    header = (URIRef(MODULE_IRI + module), DCTERMS.description)
    assert {(s, p) for s, p, _ in gone} == {(s, p) for s, p, _ in added} == {header}
    (_, _, old), = gone
    (_, _, new), = added
    assert "the migration map" in old and str(old).startswith(str(new).removesuffix("."))
    assert isinstance(new, Literal) and new.language == "en"
    if module != "core":
        assert HERE.name in INPUTS[module]


@pytest.mark.parametrize("path", sorted((PROJECT / "ontology").glob("*/*.ttl")), ids=lambda path: path.name)
def test_no_published_graph_points_to_the_migration_map(path):
    graph = Graph().parse(path)
    pointers = [(s, p, o) for s, p, o in graph if isinstance(o, Literal) and any(word in str(o) for word in POINTERS)]
    assert pointers == []


@pytest.mark.parametrize("module", ("core", *MODULES))
def test_published_graphs_stay_company_neutral(module):
    assert company_neutral(Graph().parse(PROJECT / f"ontology/{module}/{module}.ttl")) == []
