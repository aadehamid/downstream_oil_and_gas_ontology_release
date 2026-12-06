"""Build a reversible, file-only projection copy of an indexed RDF release."""

from hashlib import sha256
from ipaddress import IPv6Address
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

import rdflib
from rdflib import BNode, Graph, Literal, URIRef
from rdflib.compare import isomorphic
from rdflib.exceptions import ParserError
from rdflib.namespace import OWL, RDF, XSD
from rdflib.plugins.parsers.notation3 import BadSyntax

import build_index


SKOLEMIZER = "skills/rdf-store/scripts/rdfstore.py"


def genid_prefix(authority):
    message = "Supply a valid HTTPS authority with no path, query, fragment or user credentials."
    try:
        url = urlsplit(authority)
        host = url.hostname or ""
        port = url.port
        if ":" in host:
            IPv6Address(host)
            valid_host = "%" not in host and re.fullmatch(r"\[[0-9A-Fa-f:.]+\](?::[0-9]+)?", url.netloc)
        else:
            valid_host = bool(re.fullmatch(
                r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
                r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*\.?", host))
    except ValueError as error:
        raise ValueError(message) from error
    if (url.scheme != "https" or not url.netloc.isascii() or not valid_host or port == 0 or url.netloc.endswith(":")
            or url.username is not None or authority != f"https://{url.netloc}"
            or any(character.isspace() for character in authority)):
        raise ValueError(message)
    return authority + "/.well-known/genid/"


def read_graph(data, source):
    # Preserve datatype spellings as well as values in the reversibility check.
    normalize = rdflib.NORMALIZE_LITERALS
    try:
        rdflib.NORMALIZE_LITERALS = False
        return Graph().parse(data=data, publicID=source if isinstance(source, str) else source.as_uri(),
                             format="turtle")
    except (ParserError, BadSyntax) as error:
        raise ValueError(f"Invalid Turtle in {source}: {error}") from error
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
        if isinstance(obj, Literal) and obj.datatype in minted:
            raise ValueError("A minted identifier cannot be a literal datatype.")
        restored.add((mapping.get(subject, subject), predicate, mapping.get(obj, obj)))
    if not isomorphic(rdf11_strings(restored), rdf11_strings(source)):
        raise ValueError("Reversing the derived RDF does not recover the source graph.")
    return minted


def rdf11_strings(graph):
    """Give the RDF 1.1 forms of string and language literals one representation."""
    equivalent = Graph()
    for subject, predicate, obj in graph:
        if isinstance(obj, Literal):
            if obj.datatype == XSD.string:
                obj = Literal(str(obj))
            elif obj.language:
                obj = Literal(str(obj), lang=obj.language.lower())
        equivalent.add((subject, predicate, obj))
    return equivalent


def verified_graph(bundle, row):
    content = build_index.read_package_file(bundle, row["path"])
    if sha256(content).hexdigest() != row["sha256"]:
        raise ValueError(f"Package input changed: {row['path']}")
    module_iri = URIRef(build_index.MODULE_NAMESPACE + row["module"])
    graph_iri = f"{module_iri}/{row['version']}"
    graph = read_graph(content, graph_iri)
    if (set(graph.subjects(RDF.type, OWL.Ontology)) != {module_iri}
            or set(graph.subject_objects(OWL.versionIRI)) != {(module_iri, URIRef(graph_iri))}):
        raise ValueError(f"The RDF ontology identity differs from the index: {row['path']}")
    return graph, graph_iri

def write_graphs(bundle, index, authority, folder, *, skolemizer):
    prefix = genid_prefix(authority)
    folder = build_index.operator_directory(folder)
    skolemizer = Path(skolemizer).absolute()
    used = set()
    evidence = []
    for row in index["inputs"]:
        graph, graph_iri = verified_graph(bundle, row)
        if any(isinstance(term, URIRef) and term.startswith(prefix) for term in graph_terms(graph)):
            raise ValueError(f"The source already uses the derived identifier namespace: {row['path']}")
        output = folder / Path(row["path"]).name
        statements = graph.serialize(format="nt", encoding="utf-8")
        if any(isinstance(term, BNode) for term in graph_terms(graph)):
            with TemporaryDirectory(prefix="verified-rdf-", dir=folder.parent) as scratch:
                snapshot = Path(scratch) / output.name
                snapshot.write_bytes(statements)
                result = subprocess.run([
                    sys.executable, "-I", "-B", "-X", "utf8", str(skolemizer), "skolemize", "--authority", authority,
                    "--out", str(folder), str(snapshot),
                ], cwd=folder.parent, capture_output=True, encoding="utf-8")
            if result.returncode:
                raise ValueError(f"Skolemization failed for {row['module']}: {result.stderr.strip()}")
        else:
            output.write_bytes(b"".join(sorted(statements.splitlines(keepends=True))))
        derived_bytes = build_index.read_regular(output)
        minted = reverse(graph, read_graph(derived_bytes, graph_iri), prefix)
        if used & minted:
            raise ValueError("Two packages minted the same identifier.")
        used.update(minted)
        evidence.append({"module": row["module"], "graph": graph_iri, "source": row["path"],
                         "sourceSha256": row["sha256"], "path": output.name,
                         "sha256": sha256(derived_bytes).hexdigest(), "minted": len(minted)})
    return evidence
