"""Check that the module guide gives the actual dependency set and quotes asserted triples."""

import json
import re
from pathlib import Path

import pytest
from rdflib import Graph, SKOS


PROJECT = Path(__file__).resolve().parents[2]
ONTOLOGY = PROJECT / "ontology"
GUIDE = ONTOLOGY / "MODULES.md"
DEPENDENCY_ROW = re.compile(r"^\| `([a-z-]+)` \| [^|]+ \| (.+?) \|$", re.MULTILINE)
MODULE_BLOCK = re.compile(
    r"^<!-- module: ([a-z-]+) -->\n```turtle parse\n(.*?)^```$", re.MULTILINE | re.DOTALL
)


def check_guide(guide, files, dependencies):
    rows = DEPENDENCY_ROW.findall(guide)
    examples = MODULE_BLOCK.findall(guide)
    assert len(rows) == len(dict(rows)) == len(dependencies)
    assert len(examples) == len(dict(examples)) == len(files)
    assert guide.count("```turtle parse\n") == len(examples)
    parsed = {module: set(re.findall(r"`([a-z-]+)`", required)) for module, required in rows}
    assert parsed == dependencies
    assert set(dict(examples)) == files.keys()
    prose = MODULE_BLOCK.sub("", guide)
    for target in re.findall(r"\]\(([^):]+\.md)\)", prose):
        assert (GUIDE.parent / target).is_file(), f"Broken guide link: {target}"
    for module, turtle in examples:
        triples = Graph().parse(data=turtle, format="turtle")
        assert len(triples), f"{module}: no triples in the guide example"
        graph = Graph().parse(files[module], format="turtle")
        missing = set(triples) - set(graph)
        assert not missing, f"{module}: guide quotes missing triples: {missing}"
        for label in triples.objects(None, SKOS.prefLabel):
            assert str(label) in prose, f"{module}: guide prose omits its quoted label {label}"


@pytest.fixture
def working_modules():
    dependencies = {"core": set()}
    for path in ONTOLOGY.glob("*/manifest.json"):
        manifest = json.loads(path.read_text(encoding="utf-8"))
        dependencies[path.parent.name] = set(manifest["requires"])
    files = {file.stem: file for file in ONTOLOGY.glob("*/*.ttl") if file.parent.name == file.stem}
    return files, dependencies


def test_module_guide(working_modules):
    check_guide(GUIDE.read_text(encoding="utf-8"), *working_modules)


@pytest.mark.parametrize(("original", "changed"), [
    ("| None |", "| `system` |"),
    ("<!-- module: lane -->", "<!-- module: unknown -->"),
    ("skos:broader proc:DSBP-P-000676", "skos:broader proc:DSBP-P-000675"),
    ("is part of Downstream Operations", "is part of Downstream Services"),
])
def test_module_guide_detects_drift(working_modules, original, changed):
    guide = GUIDE.read_text(encoding="utf-8")
    assert original in guide
    with pytest.raises(AssertionError):
        check_guide(guide.replace(original, changed, 1), *working_modules)
