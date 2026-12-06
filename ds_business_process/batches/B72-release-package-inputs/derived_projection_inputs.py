"""Build a reversible, file-only projection copy of an indexed RDF release."""

from hashlib import sha256
import re
import subprocess
import sys
from urllib.parse import urlsplit

import rdflib
from rdflib import BNode, Graph, Literal, URIRef
from rdflib.compare import isomorphic

import build_index


SKOLEMIZER = "skills/rdf-store/scripts/rdfstore.py"


def genid_prefix(authority):
    url = urlsplit(authority)
    if (url.scheme != "https" or not url.hostname or url.username is not None
            or url.path or url.query or url.fragment or authority != f"https://{url.netloc}"
            or any(character.isspace() for character in authority)):
        raise ValueError("Supply an HTTPS authority with no path, query, fragment or user credentials.")
    return authority + "/.well-known/genid/"


def read_graph(data, source):
    # Preserve datatype spellings as well as values in the reversibility check.
    normalize = rdflib.NORMALIZE_LITERALS
    try:
        rdflib.NORMALIZE_LITERALS = False
        return Graph().parse(data=data, publicID=source.as_uri(), format="turtle")
    finally:
        rdflib.NORMALIZE_LITERALS = normalize


def graph_terms(graph):
    for triple in graph:
        for term in triple:
            yield term.datatype if isinstance(term, Literal) else term


def reverse(source, derived, prefix):
    """Return the minted IRIs after proving reversible replacement of anonymous nodes."""
    minted = {term for term in graph_terms(derived) if isinstance(term, URIRef) and term.startswith(prefix)}
    blanks = {term for term in graph_terms(source) if isinstance(term, BNode)}
    if (any(isinstance(term, BNode) for term in graph_terms(derived)) or len(minted) != len(blanks)
            or any(re.fullmatch(r"[0-9a-f]{32}", term[len(prefix):]) is None for term in minted)):
        raise ValueError("Derived RDF must have one valid identifier per source blank node.")
    mapping = {term: BNode() for term in minted}
    restored = Graph()
    for subject, predicate, obj in derived:
        if predicate in minted:
            raise ValueError("A minted identifier cannot be a predicate.")
        restored.add((mapping.get(subject, subject), predicate, mapping.get(obj, obj)))
    if not isomorphic(restored, source):
        raise ValueError("Reversing the derived RDF does not recover the source graph.")
    return minted


def write_graphs(bundle, index, authority, folder):
    prefix = genid_prefix(authority)
    used = set()
    evidence = []
    for row in index["inputs"]:
        original = bundle / row["path"]
        content = build_index.read_package_file(bundle, row["path"])
        if sha256(content).hexdigest() != row["sha256"]:
            raise ValueError(f"Package input changed: {row['path']}")
        graph = read_graph(content, original)
        if any(isinstance(term, URIRef) and term.startswith(prefix) for term in graph_terms(graph)):
            raise ValueError(f"The source already uses the derived identifier namespace: {row['path']}")
        output = folder / original.name
        graph_iri = f"{build_index.MODULE_NAMESPACE}{row['module']}/{row['version']}"
        if any(isinstance(term, BNode) for term in graph_terms(graph)):
            result = subprocess.run([
                sys.executable, "-B", str(bundle / SKOLEMIZER), "skolemize", "--authority", authority,
                "--out", str(folder), "--graph", f"{original}={graph_iri}", str(original),
            ], capture_output=True, text=True)
            if result.returncode:
                raise ValueError(f"Skolemization failed for {row['module']}: {result.stderr.strip()}")
        else:
            output.write_bytes(content)
        derived_bytes = build_index.read_regular(output)
        minted = reverse(graph, read_graph(derived_bytes, output), prefix)
        if used & minted:
            raise ValueError("Two packages minted the same identifier.")
        used.update(minted)
        evidence.append({"module": row["module"], "graph": graph_iri, "source": row["path"],
                         "sourceSha256": row["sha256"], "path": output.name,
                         "sha256": sha256(derived_bytes).hexdigest(), "minted": len(minted)})
    return evidence
