"""V5 scan of the exact successors selected by the file migration audit."""

import csv
import importlib.util
from io import BytesIO, StringIO
import json
from pathlib import Path, PurePosixPath
import re
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

VALIDATION = Path(__file__).resolve().with_name("dsbp_checks.py")
COUNTERS = ("company_terms", "env_names", "old_ns_iris", "credential_like")
BINARY_SIGNATURES = {
    ".png": b"\x89PNG\r\n\x1a\n",
    ".woff2": b"wOF2",
}
WORKBOOK_ROOTS = {
    "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}workbook",
    "{http://purl.oclc.org/ooxml/spreadsheetml/main}workbook",
}
WORKBOOK_IMAGES = {".png": b"\x89PNG\r\n\x1a\n", ".jpg": b"\xff\xd8\xff",
                   ".jpeg": b"\xff\xd8\xff", ".gif": b"GIF8"}
RDF_FORMATS = {".ttl": "turtle", ".nt": "nt", ".jsonld": "json-ld"}
ADDRESS = re.compile(r"https?://[^\s<>\"'\x60]+", re.IGNORECASE)
OLD_IRI = re.compile(r"https?://w3id\.org/mpc(?=[/?#\s>\"'\x60]|$)", re.IGNORECASE)
OLD_ENV = re.compile(r"\b(?:MPC|KPI_STORE|EPM)_[A-Z0-9_]+\b")
CREDENTIAL = re.compile(
    r"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----|"
    r"(?:https?|bolt(?:\+s|\+ssc)?|neo4j(?:\+s|\+ssc)?)://[^/\s:@\"']+:[^/\s@\"']+@|"
    r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{35,}|"
    r"(?:AKIA|ASIA)[A-Z0-9]{16}|xox[baprs]-[A-Za-z0-9-]{18,})\b"
)
ASSIGNMENT = re.compile(
    r"(?im)\b[A-Z0-9_-]*(?:password|token|api[_-]?key|client[_-]?secret)\b"
    r"""["']?\s*[:=]\s*(?:"([^"\n]+)"|'([^'\n]+)'|([^\s"'\x60#;,)}\]]+))"""
)
ENV_ASSIGNMENT = re.compile(
    r"(?m)^\s*(?:export\s+)?[A-Z0-9_]*(?:PASSWORD|TOKEN|API_KEY|CLIENT_SECRET)"
    r"\s*=\s*(?P<value>[A-Za-z0-9_.+/=-]{8,})(?=\s*(?:#|$))"
)
PLACEHOLDER = re.compile(
    r"(?i)^(?:\$\{?[\w:-]+\}?|<[^>]+>|%(?:[A-Z0-9_]+)%|"
    r"none|null|true|false|changeme|change[-_ ]me|replace[-_ ]me|placeholder|"
    r"(?:your|example|dummy|test|sample)[-_ ][\w -]+|[x*]+)$"
)
VALUE_STREAM_CITATIONS = {
    ("sources", None),
    ("capabilities", None, "sources", None),
    ("stages", None, "sources", None),
    ("stages", None, "processes", None, "sources", None),
}
VIEWER_DATA = '<script id="ontology-data" type="application/json">'
TURTLE_LEXEMES = re.compile(
    r'"""(?:\\[\s\S]|(?!""")[^\\])*"""'
    r"|'''(?:\\[\s\S]|(?!''')[^\\])*'''"
    r'|"(?:\\[\s\S]|[^"\\\r\n])*"'
    r"|'(?:\\[\s\S]|[^'\\\r\n])*'"
    r"|<[^<>\r\n]*>|\\[^\r\n]|(?P<comment>#[^\r\n]*)"
)


def local_jsonld_contexts(value):
    """Reject contexts that would make parsing a local check fetch remote data."""
    if isinstance(value, list):
        return all(local_jsonld_contexts(item) for item in value)
    if not isinstance(value, dict):
        return True
    if "@import" in value:
        return False
    context = value.get("@context")
    if isinstance(context, str) or (
        isinstance(context, list) and any(isinstance(item, str) for item in context)
    ):
        return False
    return all(local_jsonld_contexts(item) for item in value.values())


def jsonld_contexts(value):
    if isinstance(value, dict):
        if "@context" in value:
            yield value["@context"]
        for key, child in value.items():
            if key != "@context":
                yield from jsonld_contexts(child)
    elif isinstance(value, list):
        for child in value:
            yield from jsonld_contexts(child)

def workbook_text(data):
    """Read workbook content and relationships without extracting ZIP members."""
    try:
        with ZipFile(BytesIO(data)) as archive:
            parts = [item for item in archive.infolist() if not item.is_dir()]
            names = {item.filename for item in parts}
            if len(names) != len(parts) or not {"[Content_Types].xml", "xl/workbook.xml"} <= names:
                raise ValueError("expected one workbook and one content-types part")
            yield from sorted(names)
            for item in parts:
                suffix = PurePosixPath(item.filename).suffix.lower()
                with archive.open(item) as stream:
                    if suffix in WORKBOOK_IMAGES:
                        signature = WORKBOOK_IMAGES[suffix]
                        if stream.read(len(signature)) != signature:
                            raise ValueError("invalid workbook image")
                        continue
                    if suffix != ".xml" and not item.filename.lower().endswith(".rels"):
                        raise ValueError("unsupported workbook part")
                    parser = ElementTree.iterparse(stream, events=("start-ns", "comment", "end"))
                    for event, value in parser:
                        if event == "start-ns":
                            yield from value
                        elif event == "comment" and value.text:
                            yield value.text
                    root = parser.root
                    if item.filename == "xl/workbook.xml" and root.tag not in WORKBOOK_ROOTS:
                        raise ValueError("invalid workbook root")
                    yield from xml_text(root)
    except (BadZipFile, ElementTree.ParseError, OSError, RuntimeError, NotImplementedError):
        raise ValueError("could not read workbook content") from None


def xml_text(element):
    yield from element.attrib.values()
    if element.tag.rsplit("}", 1)[-1] in {"si", "is"}:
        # Rich-text runs represent one shared or inline cell value.
        yield "".join(element.itertext())
        for child in element.iter():
            if child is not element:
                yield from child.attrib.values()
        return
    if element.text:
        yield element.text
    for child in element:
        yield from xml_text(child)
        if child.tail:
            yield child.tail


class MigratedTextScan:
    def __init__(self, terms_path=None, allowed_path=None):
        spec = importlib.util.spec_from_file_location("dsbp_text_v5_rules", VALIDATION)
        self.rules = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(self.rules)
        except ModuleNotFoundError as error:
            if error.name != "rdflib":
                raise
            raise ValueError("V5 migrated text requires rdflib.") from error
        self.allowed_path = allowed_path or self.rules.ALLOWED
        if terms_path is None and hasattr(self.rules, "register_terms"):
            # The register of the newest release line; company_neutral applies it when terms_path is None.
            self.terms_path = None
            self.terms = self.rules.register_terms(self.rules.CURRENT_REGISTER)
        else:
            # A checker from before release 1.0.1 has one register file.
            self.terms_path = terms_path or self.rules.TERMS
            self.terms = self.rules.read_terms(self.terms_path)
        self.allowed = self.rules.read_allowed(self.allowed_path)

    def _company_count(self, text, *, citation=False):
        count = 0
        for line in text.splitlines():
            for allowed in self.allowed:
                line = allowed.sub(" ", line)
            addresses = ADDRESS.findall(line)
            plain = ADDRESS.sub(" ", line)
            for term, pattern, kind in self.terms:
                if citation and kind in getattr(self.rules, "CITABLE", ("company",)):
                    continue
                count += len(pattern.findall(plain))
                count += sum(self.rules._iri_names(address, term) for address in addresses)
        return count

    def _core_trace_company_count(self, text, core, register):
        rdf = self.rules.rdflib
        graph = rdf.Graph().parse(data=core, format="turtle")
        DCTERMS, OWL, RDF, SKOS = (rdf.namespace.DCTERMS, rdf.namespace.OWL, rdf.namespace.RDF, rdf.namespace.SKOS)
        scheme, = graph.subjects(RDF.type, OWL.Ontology)
        sources = self.rules._cited_sources(graph)
        process_ids = {}
        citations = set()
        for process, source in graph.subject_objects(DCTERMS.source):
            if (process, SKOS.inScheme, scheme) not in graph:
                continue
            notation = graph.value(process, SKOS.notation, any=False)
            if notation is None or process_ids.setdefault(str(notation), process) != process:
                raise ValueError("expected distinct Core process notations")
            if isinstance(source, rdf.URIRef) and source in sources and self.rules._is_url(source):
                citations.add((str(notation), str(source)))

        source_columns = ("key", "address", "also_cited_as", "title", "publisher", "version", "issued",
                          "access_date", "tier", "kind", "listed_in", "status", "flag", "cited_by", "note")
        keys = set()
        addresses = {}
        for row in self._csv_rows(register.decode("utf-8-sig"), source_columns):
            key = row["key"]
            if not key.strip() or key in keys:
                raise ValueError("expected distinct source register keys")
            keys.add(key)
            for address in filter(None, (row["address"], *row["also_cited_as"].split())):
                if address in addresses:
                    raise ValueError("expected distinct source register addresses")
                addresses[address] = key

        columns = ("process_id", "relation", "target", "source_key", "source_status", "source_flag")
        count = 0
        for row in self._csv_rows(text, columns):
            cited = (row["relation"] == "source"
                     and (row["process_id"], row["target"]) in citations
                     and addresses.get(row["target"]) == row["source_key"])
            count += sum(self._company_count(value, citation=cited and name == "target")
                         for name, value in row.items())
        return count

    @staticmethod
    def _csv_rows(text, columns):
        rows = csv.DictReader(StringIO(text, newline=""), strict=True)
        if tuple(rows.fieldnames or ()) != columns:
            raise ValueError("unexpected CSV columns")
        for row in rows:
            if None in row or None in row.values():
                raise ValueError("unexpected CSV row width")
            yield row

    def _value_stream_company_count(self, text):
        def count(value, path):
            if isinstance(value, dict):
                return sum(self._company_count(key) + count(item, (*path, key)) for key, item in value.items())
            if isinstance(value, list):
                return sum(count(item, (*path, None)) for item in value)
            if isinstance(value, str):
                cited = (path in VALUE_STREAM_CITATIONS and ADDRESS.fullmatch(value) is not None
                         and self.rules.MINTED.match(value) is None)
                return self._company_count(value, citation=cited)
            return 0

        try:
            document = json.loads(text)
        except (ValueError, RecursionError):
            raise ValueError("could not parse the verified value stream export") from None
        if not isinstance(document, dict):
            raise ValueError("expected a value stream object")
        return count(document, ())

    def _viewer_company_count(self, text):
        before, opening, rest = text.partition(VIEWER_DATA)
        payload, closing, after = rest.partition("</script>")
        if not opening or not closing or VIEWER_DATA in after:
            raise ValueError("expected one ontology payload in the verified viewer")
        rdf = self.rules.rdflib
        graph = rdf.Graph()

        def resource(value):
            return rdf.BNode(value[2:]) if value.startswith("_:") else rdf.URIRef(value)

        try:
            document = json.loads(payload)
            nodes = document.pop("nodes")
            displays = []
            for node in nodes:
                iri = resource(node.pop("id"))
                label = node.pop("label")
                if not isinstance(label, str):
                    raise ValueError("expected a string viewer label")
                remaining = []
                for statement in node.pop("values"):
                    predicate = rdf.URIRef(statement.pop("p"))
                    value = statement.pop("v")
                    lang, datatype = statement.pop("lang"), statement.pop("datatype")
                    is_literal = statement.pop("literal")
                    if is_literal is True:
                        item = rdf.Literal(value, lang=lang, datatype=datatype, normalize=False)
                    elif is_literal is False and lang is None and datatype is None:
                        item = resource(value)
                    else:
                        raise ValueError("unexpected viewer statement metadata")
                    graph.add((iri, predicate, item))
                    remaining.append(statement)
                node["valueMetadata"] = remaining
                displays.append((iri, label))
        except (AttributeError, KeyError, RecursionError, TypeError, ValueError):
            raise ValueError("could not read the verified viewer ontology payload") from None
        citations = self.rules._cited_sources(graph)
        company_names = self._company_count(before + "\n" + after)
        company_names += len(self.rules.company_neutral(graph, self.terms_path, self.allowed_path))
        company_names += self._company_count(json.dumps(document, ensure_ascii=False))
        company_names += self._company_count(json.dumps(nodes, ensure_ascii=False))
        for iri, label in displays:
            short = str(iri).rstrip("/").rsplit("/", 1)[-1].rsplit("#", 1)[-1]
            titles = {str(title) for title in graph.objects(iri, rdf.namespace.DCTERMS.title)}
            cited = iri in citations and (label in titles or (label == short and self.rules.MINTED.match(str(iri)) is None))
            company_names += self._company_count(label, citation=cited)
        return company_names

    def _rdf_company_count(self, text, rdf_format, packaged_rml_sources):
        rdf = self.rules.rdflib
        if rdf_format == "json-ld":
            document = json.loads(text)
            if not local_jsonld_contexts(document):
                raise ValueError("JSON-LD must use local contexts")
            dataset = rdf.Dataset()
            dataset.parse(data=text, format=rdf_format, publicID="urn:dsbp:migrated-text:")
            count = sum(self._company_count(json.dumps(context, ensure_ascii=False))
                        for context in jsonld_contexts(document))
            for graph in dataset.graphs():
                if graph.identifier != dataset.default_graph.identifier and isinstance(graph.identifier, rdf.URIRef):
                    count += self._company_count(str(graph.identifier))
                count += len(self.rules.company_neutral(graph, self.terms_path, self.allowed_path))
            return count
        graph = rdf.Graph()
        graph.parse(data=text, format=rdf_format, publicID="urn:dsbp:migrated-text:")
        count = len(self.rules.company_neutral(
            graph, self.terms_path, self.allowed_path, packaged_rml_sources=packaged_rml_sources))
        count += sum(self._company_count(f"{prefix} {namespace}") for prefix, namespace in graph.namespaces())
        count += sum(self._company_count(match["comment"])
                     for match in TURTLE_LEXEMES.finditer(text) if match["comment"])
        return count

    def __call__(self, name, data, *, verified_value_stream=False, verified_viewer=False, packaged_rml_sources=(),
                 core_trace_inputs=None):
        suffix = PurePosixPath(name).suffix.lower()
        binary_signature = BINARY_SIGNATURES.get(suffix)
        if binary_signature is not None:
            if not data.startswith(binary_signature):
                raise ValueError("expected a recognized binary signature")
            return dict.fromkeys(COUNTERS, "")
        if suffix == ".xlsx":
            text = "\n".join(workbook_text(data))
        else:
            try:
                text = data.decode("utf-8-sig")
            except UnicodeDecodeError:
                raise ValueError("expected UTF-8 text") from None
        if "\x00" in text:
            raise ValueError("text contains a NUL byte")
        # Check literal credentials before any parsing. Parser exceptions can include source text.
        credential_locations = {match.start() for match in CREDENTIAL.finditer(text)}
        for match in ASSIGNMENT.finditer(text):
            quoted, single_quoted, bare = match.groups()
            value = quoted or single_quoted or bare
            if bare is None and len(value) >= 8 and not PLACEHOLDER.fullmatch(value):
                credential_locations.add(match.start(match.lastindex))
        for match in ENV_ASSIGNMENT.finditer(text):
            if not PLACEHOLDER.fullmatch(match["value"]):
                credential_locations.add(match.start("value"))
        rdf_format = RDF_FORMATS.get(suffix)
        if verified_value_stream:
            companies = self._value_stream_company_count(text)
        elif core_trace_inputs is not None:
            try:
                companies = self._core_trace_company_count(text, *core_trace_inputs)
            except Exception:
                raise ValueError("could not verify the Core source trace citation fields") from None
        elif verified_viewer:
            companies = self._viewer_company_count(text)
        elif rdf_format:
            try:
                companies = self._rdf_company_count(text, rdf_format, packaged_rml_sources)
            except Exception:
                raise ValueError("could not parse local RDF") from None
        else:
            companies = self._company_count(text)
        return dict(zip(COUNTERS, (companies, len(OLD_ENV.findall(text)), len(OLD_IRI.findall(text)),
                                   len(credential_locations)), strict=True))

