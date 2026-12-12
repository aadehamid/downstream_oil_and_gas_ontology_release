"""Exercise the rights gate against packages built and indexed by the real tools."""

import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

import pytest
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


RIGHTS = load("b75_rights", HERE / "check_rights.py")
INDEX = load("b75_index", HERE.parent / "B72-release-package-inputs/build_index.py")
SCRIPTS = ROOT / "skills/ontology/scripts"
sys.path.insert(0, str(SCRIPTS))
try:
    PACKAGE = load("b75_package", SCRIPTS / "build_package.py")
    CATALOG = load("b75_catalog", SCRIPTS / "build_catalog.py")
    CORE_REPORTS = load("b75_core_reports", HERE.parent / "B72-release-package-inputs/core_reports.py")
finally:
    sys.path.pop(0)


def digest(data):
    return hashlib.sha256(data).hexdigest()


RELEASE_MODULES = {
    "core", "data-product", "integration", "kpi", "lane", "logical-model", "market-data",
    "organization", "party", "system", "technical-graph", "transport-mode", "value-stream",
}


def assemble(path, *, preview=True, complete=False, structured=False):
    version = "1.0.0-rc.1" if preview else "1.0.0"
    pins = {name: version for name in (RELEASE_MODULES if complete or not preview else {"core"})}
    notice = path / "APQC-NOTICE.txt"
    notice.write_bytes((HERE / notice.name).read_bytes())
    for module in pins:
        iri = "https://w3id.org/ds-bp/ontology/modules/" + module
        ttl = path / f"{module}.ttl"
        source = '''
<https://w3id.org/ds-bp/ontology/source/apqc-pcf-7.2.2>
    a <http://purl.org/dc/terms/BibliographicResource> ;
    <http://purl.org/dc/terms/rights> "Used with attribution per the APQC/IBM license."@en .
'''
        rights = (f"<{iri}> <http://purl.org/dc/terms/license> "
                  "[ <urn:terms> [ <urn:detail> \"See the accompanying notice\" ] ] .\n") if structured else ""
        ttl.write_text(f"<{iri}> a <http://www.w3.org/2002/07/owl#Ontology> .\n"
                       + (source if module == "core" else "") + rights, encoding="utf-8")
        answers = {
            "module": module, "version": version, "ontology_iri": iri, "title": module, "description": "Fixture.",
            "notice": notice.name, "sources": [ttl.name], "shapes": [], "requires": {}, "known_gaps": [],
            "changes": ["Initial rights test fixture."], "catalog_iri": iri.rsplit("/", 1)[0] + "/catalog",
            "rights": ("Pre-release working copy. On release this module is licensed under CC BY 4.0." if preview else
                       "Licensed under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/)."),
            "issued": None if preview else "2000-01-01",
            "approval": None if preview else {"who": "Fixture", "recorded_in": "Test only", "words": "Test approval"},
            "_base": str(path),
        }
        built = PACKAGE.build(answers, path / "releases")
        folder = path / "releases" / module / version
        folder.mkdir(parents=True)
        for name, body in built.items():
            (folder / name).write_bytes(body.encode("utf-8"))
        if module == "core":
            CORE_REPORTS.write_reports(folder)
    aggregate = Graph()
    for module in pins:
        aggregate.parse(path / "releases" / module / version / "catalog.ttl", format="turtle")
    aggregate.serialize(path / "releases/catalog.ttl", format="turtle")
    return pins


def index(path, pins, preview=True):
    result = INDEX.release_index(path, pins, "a" * 40)
    if preview:
        result["preview"] = True
    return result


def replace_package_file(path, pins, name, data):
    folder = path / "releases/core" / pins["core"]
    (folder / name).write_bytes(data)
    manifest_file = folder / "manifest.json"
    manifest = json.loads(manifest_file.read_text())
    manifest["files"][name] = digest(data)
    manifest_file.write_text(json.dumps(manifest), encoding="utf-8")


@pytest.mark.parametrize("preview", [True, False])
def test_cli_checks_the_selected_phase(tmp_path, preview):
    pins = assemble(tmp_path, preview=preview)
    selection = tmp_path / "package-index.json"
    pin_file = tmp_path / "pins.txt"
    pin_file.write_text("".join(f"{name} {version}\n" for name, version in sorted(pins.items())), encoding="utf-8")
    index_command = [sys.executable, str(HERE.parent / "B72-release-package-inputs/build_index.py"),
                     "--source", ".", "--pins", str(pin_file), "--commit", "a" * 40, "--out", str(selection)]
    if preview:
        index_command.append("--preview")
    subprocess.run(index_command, cwd=tmp_path, check=True, capture_output=True, text=True)
    subprocess.run(index_command + ["--verify"], cwd=tmp_path, check=True, capture_output=True, text=True)
    program = [sys.executable, str(HERE / "check_rights.py"), "--source", ".", "--index", str(selection)]
    option = ["--preview"] if preview else []
    result = subprocess.run(program + option, cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    wrong = subprocess.run(program + ([] if preview else ["--preview"]), cwd=tmp_path, capture_output=True, text=True)
    message = "Use --preview" if preview else "package version must match"
    assert wrong.returncode == 1 and message in wrong.stderr


def test_rights_check_accepts_independently_indexed_authority_files(tmp_path):
    pins = assemble(tmp_path)
    authority = tmp_path / INDEX.AUTHORITY_FILES[0]
    authority.parent.mkdir()
    authority.write_bytes(b"{}\n")
    reviewed = index(tmp_path, pins)
    assert RIGHTS.verify_index(tmp_path.resolve(), reviewed, preview=True) == reviewed


def test_complete_candidate_one_index_checks_rights_and_prepares_a_projection(tmp_path):
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    pins = assemble(bundle, complete=True)
    selection = tmp_path / "reviewed-index.json"
    pin_file = bundle / "pins.txt"
    pin_file.write_text("".join(f"{name} {version}\n" for name, version in sorted(pins.items())), encoding="utf-8")
    template = bundle / "template.json"
    template.write_text(json.dumps({"projection_config": "projection.json", "out": "../projection-output"}),
                        encoding="utf-8")
    run = bundle / "rehearsal.json"
    index_command = [sys.executable, str(HERE.parent / "B72-release-package-inputs/build_index.py"),
                     "--source", str(bundle), "--pins", str(pin_file), "--commit", "a" * 40,
                     "--out", str(selection), "--store-template", str(template), "--store-run", str(run)]
    subprocess.run(index_command, check=True, capture_output=True, text=True)
    subprocess.run(index_command + ["--verify"], check=True, capture_output=True, text=True)
    package_index = json.loads(selection.read_text(encoding="utf-8"))
    assert "preview" not in package_index
    projection = json.loads(run.read_text(encoding="utf-8"))
    assert projection["candidate"] is True
    assert projection["data"] == [row["path"] for row in package_index["inputs"]]
    program = [sys.executable, str(HERE / "check_rights.py"), "--source", str(bundle), "--index", str(selection)]
    result = subprocess.run(program + ["--preview"], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    result = subprocess.run(program, capture_output=True, text=True)
    assert result.returncode == 1 and "package version must match" in result.stderr
    assert not (tmp_path / "projection-output").exists()


def test_partial_candidate_requires_the_preview_marker(tmp_path):
    pins = assemble(tmp_path)
    with pytest.raises(ValueError, match="complete package selection"):
        RIGHTS.check(tmp_path, index(tmp_path, pins, preview=False), preview=True)


def test_issued_index_rejects_an_explicit_false_preview_marker(tmp_path):
    pins = assemble(tmp_path, preview=False)
    selection = index(tmp_path, pins, preview=False)
    selection["preview"] = False
    with pytest.raises(ValueError, match="preview marker"):
        RIGHTS.check(tmp_path, selection, preview=False)


def test_notice_matches_the_workbook_transcription():
    assert digest((HERE / "APQC-NOTICE.txt").read_bytes()) == "2d4a0a2aa4b7893c35cacf2872caa117bd9f16e9c94a52c4e38715a23c09430a"


@pytest.mark.parametrize("name,data,error", [
    ("core.ttl", b"not valid Turtle #", "cannot parse turtle"),
    ("core.jsonld", b'{"@context":"https://example.test/blocked"}', "remote JSON-LD contexts"),
    ("APQC-NOTICE.txt", b"Short attribution without the text", "exact APQC-NOTICE"),
])
def test_coherent_manifest_does_not_hide_unauthorized_content(tmp_path, name, data, error):
    pins = assemble(tmp_path)
    replace_package_file(tmp_path, pins, name, data)
    with pytest.raises(ValueError, match=error):
        RIGHTS.check(tmp_path, index(tmp_path, pins), preview=True)


def test_conflicting_license_in_jsonld_fails_even_with_exact_turtle_rights(tmp_path):
    pins = assemble(tmp_path)
    folder = tmp_path / "releases/core" / pins["core"]
    graph = Graph().parse(folder / "core.jsonld", format="json-ld")
    graph.add((URIRef("https://w3id.org/ds-bp/ontology/modules/core"), DCTERMS.license,
               URIRef("https://creativecommons.org/licenses/by/4.0/")))
    replace_package_file(tmp_path, pins, "core.jsonld", graph.serialize(format="json-ld").encode())
    with pytest.raises(ValueError, match="license conflicts"):
        RIGHTS.check(tmp_path, index(tmp_path, pins), preview=True)


def test_aggregate_catalog_each_distribution_needs_its_notice(tmp_path):
    pins = assemble(tmp_path)
    catalog = tmp_path / "releases/catalog.ttl"
    graph = Graph().parse(catalog)
    first = next(graph.triples((None, DCTERMS.references, None)))
    graph.remove(first)
    graph.serialize(catalog, format="turtle")
    with pytest.raises(ValueError, match="link each distribution"):
        RIGHTS.check(tmp_path, index(tmp_path, pins), preview=True)


def test_preview_refuses_an_issue_date(tmp_path):
    pins = assemble(tmp_path)
    file = tmp_path / "releases/core" / pins["core"] / "manifest.json"
    manifest = json.loads(file.read_text())
    manifest["issued"] = "2000-01-01"
    file.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="preview must have no issue date"):
        RIGHTS.check(tmp_path, index(tmp_path, pins), preview=True)


def test_preview_checks_each_version_and_module(tmp_path):
    pins = assemble(tmp_path)
    selection = index(tmp_path, pins)
    selection["inputs"][0]["version"] = "1.0.0"
    with pytest.raises(ValueError, match="preview index needs candidate package versions"):
        RIGHTS.check(tmp_path, selection, preview=True)
    selection["inputs"][0].update(module="unknown", version="1.0.0-rc.1")
    with pytest.raises(ValueError, match="unknown module"):
        RIGHTS.check(tmp_path, selection, preview=True)


def test_notice_cannot_use_a_symbolic_link(tmp_path):
    pins = assemble(tmp_path)
    notice = tmp_path / "APQC-NOTICE.txt"
    renamed = notice.with_name("alternate.txt")
    notice.rename(renamed)
    try:
        notice.symlink_to(renamed)
    except (OSError, NotImplementedError):
        pytest.skip("file links are unavailable")
    with pytest.raises(ValueError, match="regular file"):
        RIGHTS.check(tmp_path, index(tmp_path, pins), preview=True)


def test_rights_gate_traces_both_serializations_to_one_graph(tmp_path):
    pins = assemble(tmp_path)
    folder = tmp_path / "releases/core" / pins["core"]
    graph = Graph().parse(folder / "core.jsonld", format="json-ld")
    graph.add(tuple(URIRef(f"urn:added:{part}") for part in ("subject", "predicate", "object")))
    replace_package_file(tmp_path, pins, "core.jsonld", graph.serialize(format="json-ld").encode())
    with pytest.raises(ValueError, match="must describe the same graph"):
        RIGHTS.check(tmp_path, index(tmp_path, pins), preview=True)


@pytest.mark.parametrize("name,content,problem", [
    ("core.jsonld", b'[123]', "cannot parse json-ld"),
    ("shapes.ttl", b'<urn:shape> <http://purl.org/dc/terms/license> <urn:other-license> .', "license conflicts"),
])
def test_conflicting_shape_rights_and_malformed_jsonld_fail_cleanly(tmp_path, name, content, problem):
    pins = assemble(tmp_path)
    replace_package_file(tmp_path, pins, name, content)
    with pytest.raises(ValueError, match=problem):
        RIGHTS.check(tmp_path, index(tmp_path, pins), preview=True)


def test_aggregate_catalog_refuses_extra_datasets(tmp_path):
    pins = assemble(tmp_path)
    path = tmp_path / "releases/catalog.ttl"
    with path.open("a", encoding="utf-8") as stream:
        stream.write("<urn:unselected> a <http://www.w3.org/ns/dcat#Dataset> .\n")
    with pytest.raises(ValueError, match="catalog datasets differ"):
        RIGHTS.check(tmp_path, index(tmp_path, pins), preview=True)


def test_structured_rights_match_ontology_across_package_catalogs(tmp_path):
    pins = assemble(tmp_path, structured=True)
    RIGHTS.check(tmp_path, index(tmp_path, pins), preview=True)
    catalog = tmp_path / "releases/catalog.ttl"
    data = catalog.read_bytes()
    assert b"See the accompanying notice" in data
    catalog.write_bytes(data.replace(b"See the accompanying notice", b"Different terms"))
    with pytest.raises(ValueError, match="must carry the ontology header rights"):
        RIGHTS.check(tmp_path, index(tmp_path, pins), preview=True)


@pytest.mark.parametrize("name", ["canonical-facts.csv", "counts.json"])
def test_core_report_cannot_be_removed_from_a_resealed_manifest(tmp_path, name):
    pins = assemble(tmp_path)
    folder = tmp_path / "releases/core" / pins["core"]
    manifest_file = folder / "manifest.json"
    manifest = json.loads(manifest_file.read_bytes())
    del manifest["files"][name]
    manifest_file.write_text(json.dumps(manifest), encoding="utf-8")
    (folder / name).unlink()

    # Keep the catalogue claims intact and rebuild the file index from this broken package.
    with pytest.raises(ValueError, match=f"the package manifest must list both Core reports: {name}"):
        RIGHTS.check(tmp_path, index(tmp_path, pins), preview=True)


def test_core_report_download_enforces_the_owning_package_and_notice(tmp_path):
    pins = assemble(tmp_path, complete=True)
    catalog = tmp_path / "releases/catalog.ttl"
    graph = Graph().parse(catalog)
    report = URIRef(f"{RIGHTS.MODULE_ROOT}core/releases/{pins['core']}/counts.json")
    notice = URIRef(f"{RIGHTS.MODULE_ROOT}core/releases/{pins['core']}/{RIGHTS.NOTICE_NAME}")
    citation = (report, DCTERMS.references, notice)
    assert citation in graph
    graph.remove(citation)
    graph.serialize(catalog, format="turtle")
    with pytest.raises(ValueError, match="link each distribution"):
        RIGHTS.check(tmp_path, index(tmp_path, pins), preview=True)

    graph.add(citation)
    wrong_dataset = URIRef(f"{RIGHTS.MODULE_ROOT}party/{pins['party']}")
    graph.add((wrong_dataset, RIGHTS.DCAT.distribution, report))
    graph.serialize(catalog, format="turtle")
    with pytest.raises(ValueError, match="expected packaged distributions"):
        RIGHTS.check(tmp_path, index(tmp_path, pins), preview=True)
