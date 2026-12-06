"""Check which RDF inputs and authorities may supply a derived projection graph."""

from hashlib import sha256
from pathlib import Path

import pytest

import build_index
import derived_projection_inputs as derived


MODULE = build_index.MODULE_NAMESPACE + "core"
VERSION = MODULE + "/1.0.0-rc.2"
OWL = "http://www.w3.org/2002/07/owl#"
HEADER = f"<{MODULE}> a <{OWL}Ontology> ; <{OWL}versionIRI> <{VERSION}> ."


def fixture_package(tmp_path, header=HEADER):
    bundle = tmp_path / "bundle=fixture"
    path = Path("releases/core/1.0.0-rc.2/core.ttl")
    original = bundle / path
    original.parent.mkdir(parents=True)
    original.write_text(f"{header}\n<item> <urn:test:relationship> _:detail .\n"
                        f"_:detail <urn:test:describes> <item> .\n", encoding="utf-8")
    row = {"module": "core", "version": "1.0.0-rc.2", "path": path.as_posix(),
           "sha256": sha256(original.read_bytes()).hexdigest()}
    out = tmp_path / "output"
    out.mkdir()
    return bundle, {"inputs": [row]}, out


@pytest.mark.parametrize("header", [
    "",
    HEADER.replace(VERSION, MODULE + "/1.0.0"),
    HEADER.replace(MODULE, "https://example.org/other-module"),
    HEADER + f" <urn:second> a <{OWL}Ontology> .",
    HEADER + f' <{MODULE}> <{OWL}versionIRI> "not an IRI" .',
    HEADER + f" <urn:second> <{OWL}versionIRI> <urn:second:version> .",
])
def test_derived_graph_refuses_wrong_ontology_identity(tmp_path, header):
    bundle, index, out = fixture_package(tmp_path, header)
    with pytest.raises(ValueError, match="ontology identity"):
        derived.write_graphs(bundle, index, "https://example.org", out, skolemizer=Path("unused"))
    assert not list(out.iterdir())


@pytest.mark.parametrize("authority", [
    "", "https://example.org:", "https://example.org:abc", "https://example.org:99999",
    "https://example.org/extra", "https://bad|host", "https://user@example.org",
    "https://[::1]extra", "https://bücher.example",
])
def test_genid_refuses_malformed_authorities(authority):
    with pytest.raises(ValueError, match="HTTPS authority"):
        derived.genid_prefix(authority)


def test_derived_graph_uses_verified_bytes_and_resolves_relative_iris(tmp_path):
    bundle, index, out = fixture_package(tmp_path)
    script = Path(__file__).resolve().parents[3] / derived.SKOLEMIZER
    evidence, = derived.write_graphs(bundle, index, "https://example.org", out, skolemizer=script)
    assert evidence["graph"] == VERSION
    assert evidence["minted"] == 1
    graph = derived.read_graph((out / evidence["path"]).read_bytes(), VERSION)
    assert any(str(term) == MODULE + "/item" for term in derived.graph_terms(graph))


def test_named_graph_staging_preserves_lexical_form_and_is_order_independent(tmp_path):
    bundle, index, out = fixture_package(tmp_path)
    row, = index["inputs"]
    original = bundle / row["path"]
    records = ['<item> <urn:test:p> "01"^^<http://www.w3.org/2001/XMLSchema#integer> .',
               '<second> <urn:test:p> <item> .']
    from_first_run = None
    for i, ordered in enumerate((records, list(reversed(records)))):
        original.write_text("\n".join([HEADER, *ordered]), encoding="utf-8")
        row["sha256"] = sha256(original.read_bytes()).hexdigest()
        folder = out / str(i)
        folder.mkdir()
        evidence, = derived.write_graphs(bundle, index, "https://example.org", folder, skolemizer=Path("unused"))
        assert evidence["minted"] == 0
        output = (folder / evidence["path"]).read_bytes()
        assert b'"01"^^' in output
        if from_first_run is None:
            from_first_run = output
        else:
            assert output == from_first_run


def test_reversal_refuses_minted_identifier_used_as_datatype():
    prefix = derived.genid_prefix("https://example.org")
    identifier = f"<{prefix}{'a' * 32}>"
    source = derived.read_graph('_:detail <urn:test:p> "01" .', VERSION)
    projected = derived.read_graph(f'{identifier} <urn:test:p> "01"^^{identifier} .', VERSION)
    with pytest.raises(ValueError, match="literal datatype"):
        derived.reverse(source, projected, prefix)


def test_skolemizer_resolves_relative_inputs_in_an_isolated_workspace(tmp_path, monkeypatch):
    bundle, index, folder = fixture_package(tmp_path)
    real_script = Path(__file__).resolve().parents[3] / derived.SKOLEMIZER
    row, = index["inputs"]
    original = bundle / row["path"]
    with original.open("a", encoding="utf-8") as source:
        source.write('<item> <urn:test:label> "échantillon"^^<http://www.w3.org/2001/XMLSchema#string> ;\n')
        source.write('    <urn:test:translation> "Sample"@en-GB .\n')
    row["sha256"] = sha256(original.read_bytes()).hexdigest()
    monkeypatch.chdir(tmp_path)
    script = Path("verify_skolemizer.py")
    script.write_text(
        "import runpy\nimport sys\nfrom pathlib import Path\n"
        "assert sys.flags.isolated and sys.dont_write_bytecode and sys.flags.utf8_mode\n"
        "assert Path.cwd() == Path(sys.argv[sys.argv.index('--out') + 1]).parent\n"
        f"runpy.run_path({str(real_script)!r}, run_name='__main__')\n",
        encoding="utf-8",
    )
    evidence, = derived.write_graphs(Path(bundle.name), index, "https://example.org", Path(folder.name),
                                     skolemizer=script)
    assert evidence["minted"] == 1
    result = (folder / evidence["path"]).read_text(encoding="utf-8")
    assert "échantillon" in result
    assert "@en-gb" in result.lower()


def test_reversal_refuses_a_changed_numeric_lexical_form():
    prefix = derived.genid_prefix("https://example.org")
    identifier = f"<{prefix}{'a' * 32}>"
    datatype = "^^<http://www.w3.org/2001/XMLSchema#integer>"
    source = derived.read_graph(f'_:detail <urn:test:p> "01"{datatype} .', VERSION)
    projected = derived.read_graph(f'{identifier} <urn:test:p> "1"{datatype} .', VERSION)
    with pytest.raises(ValueError, match="does not recover"):
        derived.reverse(source, projected, prefix)
