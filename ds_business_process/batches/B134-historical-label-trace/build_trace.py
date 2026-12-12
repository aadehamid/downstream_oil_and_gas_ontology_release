"""Trace frozen label decisions to current roles without copying their label text."""

import argparse
import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import re
import runpy
import subprocess

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import SKOS
from rdflib.exceptions import ParserError
from rdflib.plugins.parsers.notation3 import BadSyntax

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
FILES_MAP = runpy.run_path(str(HERE.parent / "B66-release-file-map/build_files_map.py"))
REPO, BASELINE = FILES_MAP["REPO"], FILES_MAP["BASELINE"]
AUTHORITY = runpy.run_path(str(PROJECT / "process-authority/authority_graph.py"))
ORIGINAL_DIR = "business_architecture/ontology/step4/label-report/"
LABEL_FILES = (
    "label-dispositions-v1.csv", "label-dispositions-v1.1.csv",
    "label-dispositions-v1.2.csv", "new-label-review-batch.csv",
)
HISTORICAL_FILES = ("README.md", *LABEL_FILES)
OLD_PROCESSES = "https://w3id.org/mpc/ontology/process/"
DS = Namespace("https://w3id.org/ds-bp/ontology/")
LABEL_ROLES = ((SKOS.prefLabel, "preferred"), (SKOS.altLabel, "alias"), (DS.priorPreferredLabel, "prior"))
TRACE_FIELDS = ("predecessor_path", "data_row", "row_sha256", "target_iri", "label_role")
MAP_FIELDS = ("baseline_iri", "new_iri", "status", "note")
RECEIPT_FIELDS = ("predecessor_path", "sha256", "git_mode")
LEDGER = PROJECT / "migration/historical-label-trace-files.csv"
MERGE_APPROVALS = HERE.parent / "B39-trading-additions/expected-changes.csv"
MERGE_FIELDS = ("key", "baseline_id", "change", "new_label", "new_parent", "expected_level",
                "decision", "evidence", "draft_definition")
B39_MERGE_DECISION = "DSBP-DEC-0114 (owner cards 2026-12-02 02:19 and 02:20 UTC; decision pack 7)"
B39_MERGE_COUNT = 21


def original(name):
    return FILES_MAP["committed_blob"](REPO, BASELINE, ORIGINAL_DIR + name)


def label_rows(name):
    blob = original(name).decode("utf-8")
    reader = csv.DictReader(StringIO(blob, newline=""), strict=True)
    rows = list(reader)
    headers = reader.fieldnames or []
    if (len(headers) != len(set(headers)) or not {"concept_slug", "historical_label"} <= set(headers)
            or not rows or any(None in row or None in row.values()
                               or not row["concept_slug"].strip() or not row["historical_label"].strip()
                               for row in rows)):
        raise ValueError(f"Invalid predecessor label table: {name}")
    return rows


def read_merges():
    merged = {}
    with MERGE_APPROVALS.open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream, strict=True)
        if reader.fieldnames != list(MERGE_FIELDS):
            raise ValueError("Unexpected columns in the approved change table.")
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"Malformed approved change on line {reader.line_num}.")
            if row["change"] not in {"merge", "modify", "rename", "add"}:
                raise ValueError(f"Unrecognized approved change on line {reader.line_num}.")
            if row["change"] != "merge":
                continue
            predecessor = OLD_PROCESSES + row["baseline_id"]
            if (predecessor in merged or re.fullmatch(r"CM(?:-[0-9]+)+", row["baseline_id"]) is None
                    or re.fullmatch(r"DSBP-P-[0-9]{6}", row["new_parent"]) is None
                    or row["decision"] != B39_MERGE_DECISION):
                raise ValueError("Expected one approved destination per merged process.")
            merged[predecessor] = str(DS["process/" + row["new_parent"]])
    if len(merged) != B39_MERGE_COUNT:
        raise ValueError("The merge roster does not cover the 21 decisions approved under DSBP-DEC-0114.")
    return merged


def old_iri_present(graph, predecessor):
    term = URIRef(predecessor)
    return any(pattern in graph for pattern in ((term, None, None), (None, term, None), (None, None, term)))


def validate_target(graph, term, scheme, deprecated, context):
    _, level = AUTHORITY["process_identity"](graph, term, scheme)
    labels = set(graph.objects(term, SKOS.prefLabel))
    if (level == 0 or (term, SKOS.topConceptOf, None) in graph or (None, SKOS.hasTopConcept, term) in graph
            or (term, DS.conceptKind, DS["concept-kind/structural-anchor"]) in graph
            or len(labels) != 1 or any(not isinstance(label, Literal) or label.language != "en"
                                       or not str(label).strip() for label in labels)):
        raise ValueError(f"Expected a non-root process with one English preferred label in {context}.")
    if AUTHORITY["deprecated"](graph, term) != deprecated:
        raise ValueError(f"Unexpected current deprecation state in {context}.")


def verify_merges(graph, mapping, merged):
    scheme = AUTHORITY["core_scheme"](graph)
    for predecessor, target in merged.items():
        row = mapping.get(predecessor)
        if row is None or row["status"] != "excluded" or row["new_iri"] or not row["note"].strip():
            raise ValueError("An approved B39 merge lacks an excluded predecessor disposition.")
        if old_iri_present(graph, predecessor):
            raise ValueError(f"Unexpected predecessor IRI in Core for B39 merge {predecessor}.")
        validate_target(graph, URIRef(target), scheme, False, f"B39 merge {predecessor}")


def trace_rows(name, rows, mapping, graph, merged):
    scheme = AUTHORITY["core_scheme"](graph)
    for ordinal, row in enumerate(rows, 1):
        payload = json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        digest = sha256(payload).hexdigest()
        predecessor = OLD_PROCESSES + row["concept_slug"]
        if predecessor not in mapping:
            raise ValueError(f"Missing predecessor process in {name}, row {ordinal}.")
        trace = mapping[predecessor]
        target = trace["new_iri"]
        retired = trace["status"] == "excluded"
        if old_iri_present(graph, predecessor):
            raise ValueError(f"Unexpected predecessor IRI in Core for {name}, row {ordinal}.")
        if retired:
            if target or not trace["note"].strip():
                raise ValueError(f"Inconsistent excluded process in {name}, row {ordinal}.")
            target = merged.get(predecessor, "")
        elif not target or trace["status"] not in {"retained", "relabeled", "modified", "deprecated"}:
            raise ValueError(f"No current process disposition in {name}, row {ordinal}.")
        if not target:
            yield (ORIGINAL_DIR + name, ordinal, digest, "", "excluded-process")
            continue
        term = URIRef(target)
        validate_target(graph, term, scheme, trace["status"] == "deprecated", f"{name}, row {ordinal}")
        label = Literal(row["historical_label"], lang="en")
        roles = [role for predicate, role in LABEL_ROLES if (term, predicate, label) in graph]
        if roles not in (["alias"], ["prior"]) or (retired and roles != ["alias"]):
            raise ValueError(f"Expected one verified label role in {name}, row {ordinal}.")
        role = "alias-on-merge-survivor" if retired else roles[0]
        yield (ORIGINAL_DIR + name, ordinal, digest, target, role)


def build():
    with (PROJECT / "migration/core-process-map.csv").open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream, strict=True)
        rows = list(reader)
    if reader.fieldnames != list(MAP_FIELDS) or any(None in row or None in row.values() for row in rows):
        raise ValueError("Invalid Core process map.")
    mapping = {row["baseline_iri"]: row for row in rows}
    if len(mapping) != len(rows):
        raise ValueError("Core process mapping repeats a predecessor identity.")
    targets = [row["new_iri"] for row in rows if row["new_iri"]]
    if len(set(targets)) != len(targets):
        raise ValueError("Core process mapping repeats a current identity.")
    graph = Graph().parse(PROJECT / "ontology/core/core.ttl")
    stream = StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(TRACE_FIELDS)
    merged = read_merges()
    verify_merges(graph, mapping, merged)
    for name in LABEL_FILES:
        writer.writerows(trace_rows(name, label_rows(name), mapping, graph, merged))
    return stream.getvalue()


def verify_archive():
    modes = {path: mode for path, mode in FILES_MAP["baseline_modes"](REPO).items()
             if path.startswith(ORIGINAL_DIR)}
    if set(modes) != {ORIGINAL_DIR + name for name in HISTORICAL_FILES}:
        raise ValueError("The protected label-report inventory changed.")
    with (HERE / "history.csv").open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream, strict=True)
        receipts = list(reader)
    expected = [{"predecessor_path": path, "git_mode": mode.decode("ascii"),
                 "sha256": sha256(FILES_MAP["committed_blob"](REPO, BASELINE, path)).hexdigest()}
                for path, mode in sorted(modes.items())]
    if reader.fieldnames != list(RECEIPT_FIELDS) or receipts != expected:
        raise ValueError("The historical label receipts differ from the protected predecessor.")
    rows = FILES_MAP["collect"]([LEDGER])
    _, missing, findings = FILES_MAP["audit"](rows, set(modes), REPO)
    successor = (HERE / "README.md").relative_to(REPO).as_posix()
    if missing or findings or any(
        (row["target_path"], row["disposition"], row["kind"], row["basis"]) != (
            successor, "superseded", "excluded", "DSBP-DEC-0262 (file exclusion awaits owner approval)"
        ) or any(row[field] for field in FILES_MAP["COLUMNS"][-4:]) for row in rows
    ):
        raise ValueError("The historical label archive ledger differs from the proposed supersessions.")
    shards = sorted(LEDGER.parent.glob("*-files.csv"))
    selected = [row for row in FILES_MAP["collect"](shards) if row["path"].startswith(ORIGINAL_DIR)]
    if selected != rows:
        raise ValueError("The historical label archive must occur only in its own ledger.")


def phrase_tokens(text):
    return re.findall(r"[^\W_]+", text.casefold())


def phrase_windows(words, size):
    return {tuple(words[index:index + size]) for index in range(len(words) - size + 1)}


def verify_protected_text():
    tables = [row for name in LABEL_FILES for row in label_rows(name)]
    entries = [phrase_tokens(row.get(field, "")) for row in tables
               for field in ("historical_label", "rationale", "reviewer_rationale", "rename_note")]
    report = [phrase_tokens(block) for block in original("README.md").decode("utf-8").split("\n\n")]
    protected = {10: set().union(*(phrase_windows(words, 10) for words in report))}
    for words in entries:
        if len(words) >= 2:
            length = min(len(words), 10)
            protected.setdefault(length, set()).update(phrase_windows(words, length))
    artifacts = (HERE / "README.md", HERE / "history.csv", HERE / "label-trace.csv", LEDGER, *sorted(HERE.glob("*.py")))
    for artifact in artifacts:
        words = phrase_tokens(artifact.read_text(encoding="utf-8"))
        if any(phrases & phrase_windows(words, length) for length, phrases in protected.items()):
            raise ValueError(f"Protected historical label or rationale in {artifact.name}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="Check the checked-in trace without writing it.")
    args = parser.parse_args()
    try:
        FILES_MAP["verify_commit"](REPO, BASELINE)
        if args.verify:
            verify_archive()
            verify_protected_text()
        expected = build()
        if args.verify and (HERE / "label-trace.csv").read_bytes() != expected.encode("utf-8"):
            raise ValueError("The historical label trace differs from the current Core.")
    except subprocess.CalledProcessError:
        parser.exit(1, "Could not read the protected predecessor from Git.\n")
    except (BadSyntax, ParserError):
        parser.exit(1, "The current Core Turtle could not be parsed.\n")
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(1, f"{error}\n")
    if args.verify:
        print("The historical label receipts, ledger and trace agree with the protected predecessor and current Core.")
    else:
        print(expected, end="")


if __name__ == "__main__":
    main()
