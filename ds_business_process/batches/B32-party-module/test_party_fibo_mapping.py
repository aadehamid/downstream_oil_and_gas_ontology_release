"""Exercise the packaged Party mapping checker with a local RDF/XML fixture."""

from hashlib import sha256
from pathlib import Path

import pytest
from rdflib import Graph, Literal
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS

from ds_business_process.validation import packaged_core, party_fibo

PARTY_DIR = Path(__file__).resolve().parents[2] / "ontology" / "party"


@pytest.fixture
def package(tmp_path, monkeypatch):
    bundle = tmp_path / "bundle"
    party = bundle / "party"
    party.mkdir(parents=True)
    for name in ("party.ttl", "mappings.sssom.tsv"):
        (party / name).write_bytes((PARTY_DIR / name).read_bytes())
    (bundle / "kpi.ttl").touch()
    (party / "catalog.ttl").touch()
    (party / "shapes.ttl").touch()
    selection = {
        "inputs": [{"module": "party", "path": "party/party.ttl"}, {"module": "kpi", "path": "kpi.ttl"}],
        "packageRecords": {
            "party": {"catalog": {"path": "party/catalog.ttl"}, "shapes": {"path": "party/shapes.ttl"}}
        },
    }
    graph = Graph()
    graph.add((party_fibo.FIBO[""], OWL.versionIRI, party_fibo.VERSION))
    graph.add((party_fibo.FIBO.CustomerAccount, RDF.type, OWL.Class))
    source = tmp_path / "ClientsAndAccounts.rdf"
    graph.serialize(destination=source, format="xml")
    monkeypatch.setattr(party_fibo, "SHA256", sha256(source.read_bytes()).hexdigest())
    audit, _ = packaged_core.import_package_tools()
    return bundle, selection, audit.package_index_builder(), source


def test_packaged_party_mapping_requires_publisher_and_exact_table(package):
    bundle, selection, verifier, source = package
    assert packaged_core.fibo_mapping_findings(*package) == []
    assert "supply --fibo-caa-source" in packaged_core.fibo_mapping_findings(
        bundle, selection, verifier, None
    )[0]
    table = bundle / "party/mappings.sssom.tsv"
    original = table.read_bytes()
    table.write_bytes(b"\n".join(original.splitlines()[:-1]))
    assert "sole approved" in packaged_core.fibo_mapping_findings(*package)[0]
    table.unlink()
    assert "must carry" in packaged_core.fibo_mapping_findings(*package)[0]


def test_packaged_party_mapping_rejects_modified_publisher_and_released_foreign_iri(package):
    bundle, _, _, source = package
    original = source.read_bytes()
    source.write_bytes(original + b" ")
    assert "SHA-256" in packaged_core.fibo_mapping_findings(*package)[0]
    source.write_bytes(original)
    graph = Graph()
    graph.add((party_fibo.DSBP.MeasureDefinition, RDFS.seeAlso, party_fibo.FIBO.CustomerAccount))
    graph.serialize(destination=bundle / "kpi.ttl", format="turtle")
    assert packaged_core.fibo_mapping_findings(*package) == [
        "V2: FIBO ClientsAndAccounts terms must stay outside release RDF: kpi.ttl."
    ]


def test_packaged_party_mapping_rejects_deprecation_and_stale_version(package):
    bundle, _, _, _ = package
    path = bundle / "party/party.ttl"
    graph = Graph().parse(path)
    graph.add((party_fibo.DSBP.CustomerAccount, OWL.deprecated, Literal(True)))
    graph.remove((party_fibo.CITATION, DCTERMS.hasVersion, None))
    graph.serialize(destination=path, format="turtle")
    assert packaged_core.fibo_mapping_findings(*package) == [
        "V2: the Party CustomerAccount mapping endpoint must be an active OWL class.",
        "V2: the Party CustomerAccount citation must record the pinned FIBO version.",
    ]


def test_verifier_rejects_an_extra_mapping_through_a_broader_namespace_alias(package):
    bundle, _, _, _ = package
    table = bundle / "party/mappings.sssom.tsv"
    text = table.read_text()
    text = text.replace("#mapping_set_id:", "#  fibo: https://spec.edmcouncil.org/fibo/ontology/\n#mapping_set_id:")
    extra = text.splitlines()[-1].replace("dsbp:CustomerAccount", "dsbp:Organization").replace(
        "fibo-caa:CustomerAccount", "fibo:FBC/ProductsAndServices/ClientsAndAccounts/CustomerAccount"
    )
    table.write_text(text + extra + "\n")
    assert "sole approved" in packaged_core.fibo_mapping_findings(*package)[0]


def test_verifier_rejects_publisher_with_wrong_version_or_missing_class(package, monkeypatch):
    _, _, _, source = package
    graph = Graph().parse(source, format="xml")
    version = (party_fibo.FIBO[""], OWL.versionIRI, party_fibo.VERSION)
    graph.remove(version)
    graph.serialize(destination=source, format="xml")
    monkeypatch.setattr(party_fibo, "SHA256", sha256(source.read_bytes()).hexdigest())
    assert "must declare" in packaged_core.fibo_mapping_findings(*package)[0]

    graph.add(version)
    graph.remove((party_fibo.FIBO.CustomerAccount, RDF.type, OWL.Class))
    graph.serialize(destination=source, format="xml")
    monkeypatch.setattr(party_fibo, "SHA256", sha256(source.read_bytes()).hexdigest())
    assert "must resolve" in packaged_core.fibo_mapping_findings(*package)[0]
