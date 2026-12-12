"""Verify the reviewed definitions and the unchanged Party agreement identities."""

import csv
from pathlib import Path
import subprocess

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.compare import graph_diff, to_isomorphic
from rdflib.namespace import DCTERMS, RDF, SKOS, XSD

from ds_business_process.validation.replay_structural_annotations import predecessor_outputs, replay


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
MODULE = Path("ontology/party/party.ttl")
APPROVED = Path("migration/party-approved.txt")
B216_COMMIT = "212a92c87ab9ad960a59b324fbc4240e2cc75640"
DSBP = Namespace("https://w3id.org/ds-bp/ontology/")
AGREEMENT = Namespace(str(DSBP) + "agreement-type/")


def test_agreement_replay_matches_the_reviewed_definitions_and_sources():
    generated = predecessor_outputs("party")
    previous = replay("party", *generated, through="B215-commercial-deal-context")
    current = replay("party", *generated, through=HERE.name)
    for path, data in current.items():
        historical = subprocess.check_output([
            "git", "--no-replace-objects", "show", f"{B216_COMMIT}:ds_business_process/{path.as_posix()}",
        ], cwd=PROJECT)
        assert historical == data, path
    shapes = MODULE.with_name("party-shapes.ttl")
    assert current[shapes] == previous[shapes]
    before = Graph().parse(data=previous[MODULE], format="turtle")
    after = Graph().parse(data=current[MODULE], format="turtle")
    _, removed, added = graph_diff(to_isomorphic(before), to_isomorphic(after))

    with (HERE / "sources.csv").open(newline="", encoding="utf-8") as stream:
        sources = {row["key"]: row for row in csv.DictReader(stream)}
    reviewed = {
        AGREEMENT["consignment-commission"]: (
            "An agreement under which a selling party sells a supplier's product at its site for a commission "
            "while the supplier retains ownership until the customer sale.",
            "Use this code for arrangements with both consignment and commission features. Record the contractual "
            "conditions for holding and selling the product and remitting proceeds. The applicable law governs "
            "priority against creditors.",
            ("pettit-oil-consignment",),
        ),
        AGREEMENT["exchange-buy-sell"]: (
            "An agreement under which counterparties exchange product or arrange purchases and sales of product "
            "with one another.",
            "Distinguish an exchange from a buy-sell under the agreement and applicable accounting and tax rules. "
            "A barrel-for-barrel exchange can allow differentials, taxes, fees and other agreed payments. Exchange "
            "statements record and reconcile balances. Purchase and sale terms govern amounts due for those transactions.",
            ("us-oil-exchange-terms", "irs-refining-sales-and-transfers"),
        ),
        AGREEMENT["throughput-storage"]: (
            "A service agreement for moving or storing a party's volumes through pipelines, terminals or tanks.",
            "Record the capacity, throughput and handling services agreed by the parties. Storage and throughput "
            "may share an agreement and carry separate charges. Follow the contract's requirements for title, "
            "custody and storage arrangements.",
            ("sfpp-terminaling-agreement", "crowley-bethel-storage-throughput"),
        ),
    }
    assert set(removed) == {
        (term, SKOS.definition, definition)
        for term in reviewed for definition in before.objects(term, SKOS.definition)
    }
    expected = set()
    for term, (definition, note, keys) in reviewed.items():
        expected.add((term, SKOS.definition, Literal(definition, lang="en")))
        expected.add((term, SKOS.scopeNote, Literal(note, lang="en")))
        expected.update((term, DCTERMS.source, URIRef(sources[key]["url"])) for key in keys)

    source_ids = set()
    for source in sources.values():
        iri = URIRef(source["url"])
        source_ids.add(iri)
        expected.update({
            (iri, RDF.type, DCTERMS.BibliographicResource),
            (iri, DCTERMS.title, Literal(source["title"], lang="en")),
            (iri, DCTERMS.publisher, Literal(source["publisher"], lang="en")),
            (iri, DCTERMS.hasVersion, Literal(source["version"], lang="en")),
            (iri, DSBP.accessDate, Literal(source["access_date"], datatype=XSD.date)),
        })
        if source["issued"]:
            expected.add((iri, DCTERMS.issued, Literal(source["issued"], datatype=XSD.date)))
    assert set(added) == expected
    assert set(current[APPROVED].decode().splitlines()) - set(previous[APPROVED].decode().splitlines()) == {
        str(iri) for iri in {*reviewed, *source_ids}
    }
