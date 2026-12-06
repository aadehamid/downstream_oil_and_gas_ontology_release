"""Check that the module guide gives the actual dependency set and quotes asserted triples."""

import json
import re
from pathlib import Path

from rdflib import Graph


PROJECT = Path(__file__).resolve().parents[2]
ONTOLOGY = PROJECT / "ontology"
GUIDE = ONTOLOGY / "MODULES.md"
DEPENDENCY_ROW = re.compile(r"^\| `([a-z-]+)` \| [^|]+ \| (.+?) \|$", re.MULTILINE)
MODULE_BLOCK = re.compile(
    r"^<!-- module: ([a-z-]+) -->\n```turtle\n(.*?)^```$", re.MULTILINE | re.DOTALL
)


def check_guide(files, dependencies):
    guide = GUIDE.read_text(encoding="utf-8")
    rows = DEPENDENCY_ROW.findall(guide)
    examples = MODULE_BLOCK.findall(guide)
    assert len(rows) == len(dict(rows)) == len(dependencies)
    assert len(examples) == len(dict(examples)) == len(files)
    assert guide.count("```turtle\n") == len(examples)
    parsed = {module: set(re.findall(r"`([a-z-]+)`", required)) for module, required in rows}
    assert parsed == dependencies
    assert set(dict(examples)) == files.keys()
    for module, turtle in examples:
        triples = Graph().parse(data=turtle, format="turtle")
        assert len(triples), f"{module}: no triples in the guide example"
        graph = Graph().parse(files[module], format="turtle")
        missing = set(triples) - set(graph)
        assert not missing, f"{module}: guide quotes missing triples: {missing}"


def test_module_guide():
    dependencies = {"core": set()}
    for path in ONTOLOGY.glob("*/manifest.json"):
        manifest = json.loads(path.read_text(encoding="utf-8"))
        dependencies[path.parent.name] = set(manifest["requires"])
    files = {file.stem: file for file in ONTOLOGY.glob("*/*.ttl") if file.parent.name == file.stem}
    check_guide(files, dependencies)
