"""Render a verified RDF snapshot as data for both offline viewers."""

import base64
from collections import Counter, defaultdict
from contextlib import contextmanager
import hashlib
import html
import json
from pathlib import Path
import re
from urllib.parse import quote

import rdflib
from rdflib import BNode, Graph, Literal, OWL, RDF, RDFS, SKOS
from rdflib.compare import to_canonical_graph
from rdflib.namespace import DCTERMS

ASSETS = Path(__file__).resolve().parent / "assets"
LABELS = (SKOS.prefLabel, RDFS.label, DCTERMS.title)
PARENTS = (RDFS.subClassOf, RDFS.subPropertyOf, SKOS.broader)
SUPPORTING_KINDS = ("Anonymous node", "Evidence", "Metadata", "Constraint")
# A prefix line of a Turtle file: "@prefix tg: <https://...> ." or "PREFIX tg: <https://...>".
PREFIX_LINE = re.compile(r"^\s*(?:@prefix|PREFIX)\s+([A-Za-z][\w.-]*):\s*<([^>]*)>", re.MULTILINE | re.IGNORECASE)


@contextmanager
def literals_as_written():
    """Keep each typed literal's text as the package wrote it. By default rdflib rewrites it into the
    datatype's canonical form (a time ending in "Z" becomes one ending in "+00:00"), and the page must
    show the released text."""
    before = rdflib.NORMALIZE_LITERALS
    rdflib.NORMALIZE_LITERALS = False
    try:
        yield
    finally:
        rdflib.NORMALIZE_LITERALS = before


def declared_prefixes(text):
    """The (prefix, namespace) pairs a Turtle file declares. The empty prefix is left out: no one can search by it."""
    return set(PREFIX_LINE.findall(text))


def term_id(value):
    return "_:" + str(value) if isinstance(value, BNode) else str(value)


def short(value):
    return str(value).rstrip("/").rsplit("/", 1)[-1].rsplit("#", 1)[-1]


def build_data(root, sources, release, verified_contents):
    """Render only the bytes captured during verification."""
    with literals_as_written():
        return _build_data(Path(root).resolve(), sources, release, verified_contents)


def _build_data(root, sources, release, verified_contents):
    graph = Graph()
    membership = defaultdict(set)
    statement_sources = defaultdict(list)
    inputs = []
    prefixes = set()
    subject_roles = defaultdict(set)
    for path, module, version, role in sources:
        path = Path(path).resolve()
        raw = verified_contents[path]
        relative = path.relative_to(root).as_posix()
        base_iri = "https://w3id.org/ds-bp/ontology/" + quote(relative)
        part = to_canonical_graph(Graph().parse(data=raw, publicID=base_iri, format="turtle"))
        # Canonical blank IDs from different files must remain scoped to their file.
        prefix = hashlib.sha256(relative.encode()).hexdigest()[:16]

        def scoped(node):
            return BNode(prefix + str(node)) if isinstance(node, BNode) else node

        for s, p, o in part:
            triple = tuple(scoped(n) for n in (s, p, o))
            graph.add(triple)
            subject_roles[triple[0]].add(role)
            statement_sources[triple].append(len(inputs))
            if module:
                membership[triple[0]].add((module, version))
        inputs.append(
            {
                "path": relative,
                "sha256": hashlib.sha256(raw).hexdigest(),
                "module": module,
                "version": version,
                "role": role,
            }
        )
        prefixes |= declared_prefixes(raw.decode("utf-8"))
    nodes = []
    subjects = set(graph.subjects())
    for s in sorted(subjects, key=term_id):
        types = set(graph.objects(s, RDF.type))
        labels = [
            o for p in LABELS for o in graph.objects(s, p) if isinstance(o, Literal)
        ]
        labels.sort(key=lambda o: (o.language not in ("en", None), str(o)))
        label = (
            str(labels[0])
            if labels
            else ("Anonymous constraint" if isinstance(s, BNode) else short(s))
        )
        kind = "Individual"
        if isinstance(s, BNode):
            kind = "Anonymous node"
        elif "ontology" not in subject_roles[s]:
            kind = "Constraint" if "shapes" in subject_roles[s] else "Metadata"
        elif OWL.Class in types or RDFS.Class in types:
            kind = "Class"
        elif any(
            t in types
            for t in (
                RDF.Property,
                OWL.ObjectProperty,
                OWL.DatatypeProperty,
                OWL.AnnotationProperty,
            )
        ):
            kind = "Property"
        elif SKOS.Concept in types:
            kind = "Concept"
        elif SKOS.ConceptScheme in types:
            kind = "Concept scheme"
        elif OWL.Ontology in types or any(
            short(t) in ("Catalog", "Dataset", "Distribution") for t in types
        ):
            kind = "Metadata"
        elif any(
            short(t) in ("CanonicalFact", "EvidenceRow", "BibliographicResource")
            for t in types
        ):
            kind = "Evidence"
        elif any(str(t).startswith("http://www.w3.org/ns/shacl#") for t in types):
            kind = "Constraint"
        values = []
        for p, o in sorted(
            graph.predicate_objects(s),
            key=lambda v: (str(v[0]), term_id(v[1]), v[1].n3()),
        ):
            values.append(
                {
                    "p": str(p),
                    "v": term_id(o),
                    "literal": isinstance(o, Literal),
                    "lang": o.language if isinstance(o, Literal) else None,
                    "datatype": str(o.datatype)
                    if isinstance(o, Literal) and o.datatype
                    else None,
                }
            )
            values[-1]["sourceIndices"] = statement_sources[(s, p, o)]
        nodes.append(
            {
                "id": term_id(s),
                "label": label,
                "kind": kind,
                "modules": [
                    {"name": m, "version": v}
                    for m, v in sorted(membership[s] or {("Release metadata", release)})
                ],
                "parents": sorted(
                    term_id(o)
                    for p in PARENTS
                    for o in graph.objects(s, p)
                    if o in subjects
                ),
                "values": values,
            }
        )
    counts = dict(sorted(Counter(n["kind"] for n in nodes).items()))
    return {
        "release": release,
        "nodes": nodes,
        "inputs": inputs,
        "counts": counts,
        "triples": len(graph),
        "supportingKinds": SUPPORTING_KINDS,
        # Search reads a prefixed name such as tg:replaces through these pairs.
        "prefixes": sorted(prefixes),
        "terms": sum(n["kind"] not in SUPPORTING_KINDS for n in nodes),
    }


def embed(data):
    """The data as JSON that is safe inside a script element."""
    return (
        json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        .replace("<", "\\u003c")
        .replace("&", "\\u0026")
    )


def write_page(output, page):
    """Write UTF-8 with LF line ends, so every system writes the same bytes."""
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8", newline="\n") as f:
        f.write(page)


def render_data(data, title):
    """Embed the extracted RDF data and the font assets in a self-contained page."""
    font_css = "".join(
        '@font-face{font-family:"IBM Plex Sans";font-style:normal;font-weight:'
        + weight
        + ";src:url(data:font/woff2;base64,"
        + base64.b64encode(
            (ASSETS / "fonts" / ("plex-" + weight + ".woff2")).read_bytes()
        ).decode()
        + ') format("woff2");}'
        for weight in ("400", "500", "600")
    )
    template = (ASSETS / "viewer.html.in").read_text(encoding="utf-8")
    if template.count("/* EMBEDDED_DATA */") != 1:
        raise ValueError("The viewer template needs exactly one data placeholder.")
    replacements = {
        "/* EMBEDDED_FONTS */": font_css,
        "FONT_LICENSE_TEXT": html.escape((ASSETS / "fonts/OFL.txt").read_text(encoding="utf-8")),
        "/* EMBEDDED_DATA */": embed(data),
    }
    replacements["RELEASE_TITLE_TEXT"] = html.escape(title)
    pattern = "|".join(re.escape(token) for token in replacements)
    return re.sub(pattern, lambda match: replacements[match[0]], template)
