"""V5 scan of the exact successors selected by the file migration audit."""

import importlib.util
from io import BytesIO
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
        self.terms_path = terms_path or self.rules.TERMS
        self.allowed_path = allowed_path or self.rules.ALLOWED
        self.terms = self.rules.read_terms(self.terms_path)
        self.allowed = self.rules.read_allowed(self.allowed_path)

    def _company_count(self, text):
        count = 0
        for line in text.splitlines():
            for allowed in self.allowed:
                line = allowed.sub(" ", line)
            addresses = ADDRESS.findall(line)
            plain = ADDRESS.sub(" ", line)
            for term, pattern, _ in self.terms:
                count += len(pattern.findall(plain))
                count += sum(self.rules._iri_names(address, term) for address in addresses)
        return count

    def _rdf_company_count(self, text, rdf_format):
        if rdf_format == "json-ld" and not local_jsonld_contexts(json.loads(text)):
            raise ValueError("JSON-LD must use local contexts")
        graph = self.rules.rdflib.Graph()
        graph.parse(data=text, format=rdf_format, publicID="urn:dsbp:migrated-text:")
        return len(self.rules.company_neutral(graph, self.terms_path, self.allowed_path))

    def __call__(self, name, data):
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
        if rdf_format and not credential_locations:
            try:
                companies = self._rdf_company_count(text, rdf_format)
            except Exception:
                raise ValueError("could not parse local RDF") from None
        else:
            companies = self._company_count(text)
        return dict(zip(COUNTERS, (companies, len(OLD_ENV.findall(text)), len(OLD_IRI.findall(text)),
                                   len(credential_locations)), strict=True))

