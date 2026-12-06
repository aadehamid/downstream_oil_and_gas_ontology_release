"""Check that the vocabulary example keeps ambiguous and unmapped keys visible."""

from pathlib import Path
import re
import sqlite3

from rdflib import Graph, Literal, Namespace, RDF, RDFS, SKOS
from rdflib.namespace import OWL


PROJECT = Path(__file__).resolve().parents[2]
GUIDE = PROJECT / "best-practices/controlled-vocabulary.md"
REF = Namespace("https://w3id.org/ds-bp/ontology/")


def test_lookup_returns_candidates_and_keeps_the_warehouse_key_unresolved():
    markdown = GUIDE.read_text(encoding="utf-8")
    sql, reporting = re.findall(r"^\x60\x60\x60sql parse\n(.*?)^\x60\x60\x60$", markdown, re.M | re.S)
    with sqlite3.connect(":memory:") as db:
        answers = db.execute(sql).fetchall()
        assert answers == [
            ("1000123", "Buyer", "local key", "orders", "partners", "sold_to"),
            ("1000123", None, "unresolved", "warehouse", "customers", "customer_id"),
            ("TEST-9", None, "out of scope", "archive", "tests", "customer_id"),
            ("customer", "Buyer", "search term", None, None, None),
            ("customer", "Loading-Authorized Party", "search term", None, None, None),
        ]
        assert db.execute(reporting).fetchall() == [("P-42", 125)]
        two_payers = reporting.replace("(1, 'P-42', 'payer')", "(1, 'P-42', 'payer'), (1, 'P-43', 'payer')")
        assert db.execute(two_payers).fetchall() == []
        context = "('1000123', 'orders', 'partners', 'sold_to')"
        assert context in sql
        invoicee = sql.replace(context, context.replace("sold_to", "bill_to"))
        assert ("1000123", "Invoicee", "local key", "orders", "partners", "bill_to") in db.execute(invoicee).fetchall()
        without_context = sql.replace(context, "('1000123', NULL, NULL, NULL)").replace(
            ",\n         ('1000123', 'warehouse', 'customers', 'customer_id')", "")
        assert [row[:3] for row in db.execute(without_context) if row[0] == "1000123"] == [
            ("1000123", "Buyer", "local key"), ("1000123", "Invoicee", "local key"),
            ("1000123", None, "unresolved"),
        ]
        invalid = sql.replace("'sold-to', 'mapped'", "'missing-role', 'mapped'")
        assert ("1000123", None, "invalid target", "orders", "partners", "sold_to") in db.execute(invalid).fetchall()
        unknown = sql.replace(context, context.replace("1000123", "unknown"))
        assert [row for row in db.execute(unknown) if row[2] == "local key"] == []


def test_guide_uses_the_party_module_identities_and_labels():
    guide = GUIDE.read_text(encoding="utf-8")
    graph = Graph().parse(PROJECT / "ontology/party/party.ttl")
    roles = re.findall(r"(Buyer|Invoicee|Payer|Loading-Authorized Party), `(party-role/[^\x60]+)`", guide)
    assert len(roles) == 4
    for label, identifier in roles:
        assert (REF[identifier], SKOS.prefLabel, Literal(label, lang="en")) in graph
        assert (REF[identifier], SKOS.inScheme, REF["party-role"]) in graph
    assert (REF["party-role/consignee"], SKOS.prefLabel, Literal("Consignee", lang="en")) in graph
    assert ("Site, `Site`" in guide and (REF.Site, RDF.type, OWL.Class) in graph
            and (REF.Site, RDFS.label, Literal("site", lang="en")) in graph)
