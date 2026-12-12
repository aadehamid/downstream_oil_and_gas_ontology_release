"""Check the displayed figures against the selected RDF inputs."""
import hashlib
import json

import pytest
from rdflib import BNode, Graph, Literal, URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import RDF, SKOS

from test_b69_offline_viewer import candidate, reference


def resource(identifier):
    return BNode(identifier[2:]) if identifier.startswith("_:") else URIRef(identifier)


def test_published_figures_match_the_selected_graphs(tmp_path):
    owl_ontology = "<http://www.w3.org/2002/07/owl#Ontology>"
    inputs = [
        f'<{candidate.TERM_NAMESPACE}modules/first> a {owl_ontology} . '
        '<urn:item> <urn:shared> "same" ; <urn:constraint> _:node . _:node <urn:limit> "one"@en . '
        f'<urn:item> a <{SKOS.Concept}> ; <{SKOS.broader}> <urn:parent> ; <{SKOS.definition}> "A test concept." .',
        f'<{candidate.TERM_NAMESPACE}modules/second> a {owl_ontology} . '
        '<urn:item> <urn:shared> "same" ; <urn:constraint> _:node . _:node <urn:limit> "deux"@fr .',
    ]
    rows = []
    versions = {"first": "1.0.0", "second": "1.1.0"}
    for (module, version), contents in zip(versions.items(), inputs, strict=True):
        path = tmp_path / f"{module}.ttl"
        path.write_text(contents, encoding="utf-8")
        rows.append({"path": path.name, "module": module, "version": version,
                     "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    index = {"inputs": rows, "modules": ["first", "second"], "commit": "1" * 40,
             "release": "Reference <candidate>", "preview": True}
    page, data = candidate.render(index, tmp_path)
    assert "<title>Reference &lt;candidate&gt;</title>" in page
    graphs = [Graph(), Graph()]
    for node in data["nodes"]:
        subject = resource(node["id"])
        for value in node["values"]:
            obj = resource(value["v"])
            if value["literal"]:
                obj = Literal(value["v"], lang=value["lang"], datatype=value["datatype"], normalize=False)
            for source in value["sourceIndices"]:
                graphs[source].add((subject, URIRef(value["p"]), obj))
    sources = [Graph().parse(data=text, format="turtle") for text in inputs]
    assert all(isomorphic(graph, source) for graph, source in zip(graphs, sources, strict=True))

    source_graph = sources[0] + sources[1]
    concepts = set(source_graph.subjects(RDF.type, SKOS.Concept))
    assert len(source_graph) < sum(map(len, sources))
    assert [(info["name"], info["version"]) for info in data["moduleInfo"]] == list(versions.items())
    reference_page, record_json = reference.render(index, tmp_path, index_bytes=json.dumps(index).encode())
    record = json.loads(record_json)
    assert record["modules"] == [{"name": name, "version": version} for name, version in versions.items()]
    assert record["triples_available"] == len(source_graph)
    for rendered in (page, reference_page):
        payload = rendered.split('<script id="ontology-data" type="application/json">', 1)[1].split("</script>", 1)[0]
        published = json.loads(payload)
        assert published["triples"] == len(source_graph)
        assert published["counts"]["Concept"] == len(concepts)
        concept_nodes = [node for node in published["nodes"] if node["kind"] == "Concept"]
        assert {node["id"] for node in concept_nodes} == set(map(str, concepts))
        for predicate in (SKOS.broader, SKOS.definition):
            values = {(node["id"], value["v"]) for node in concept_nodes for value in node["values"]
                      if value["p"] == str(predicate)}
            assert values == {(str(s), str(o)) for s, o in source_graph.subject_objects(predicate)}

    index["modules"].append("missing")
    with pytest.raises(ValueError, match="module set differ"):
        candidate.render(index, tmp_path)
    index["modules"].pop()
    (tmp_path / rows[0]["path"]).write_text('<urn:changed> <urn:shared> "same" .', encoding="utf-8")
    with pytest.raises(ValueError, match="input hash differs"):
        candidate.render(index, tmp_path)
