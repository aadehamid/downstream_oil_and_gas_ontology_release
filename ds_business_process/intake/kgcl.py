"""Read and write the eight Knowledge Graph Change Language statements from the predecessor workflow."""

import re
import sys
import unicodedata
from argparse import ArgumentParser
from dataclasses import dataclass
from pathlib import Path

KINDS = ("create synonym", "remove synonym", "change definition", "rename", "create edge", "delete edge", "create node",
         "add definition")
NOT_APPLIED = "not a change this release applies"
TYPOGRAPHIC = "\u2019"   # how a KGCL line writes a straight apostrophe of a text

_ID = r"[A-Za-z0-9_]+:[A-Za-z0-9_.-]+"
_TEXT = r"'([^']*)'"
_FORMS = {
    "create synonym": re.compile(rf"create exact synonym {_TEXT} for ({_ID})"),
    "remove synonym": re.compile(rf"remove synonym {_TEXT} for ({_ID})"),
    "change definition": re.compile(rf"change definition of ({_ID}) to {_TEXT}"),
    "rename": re.compile(rf"rename ({_ID}) from {_TEXT} to {_TEXT}"),
    "create edge": re.compile(rf"create edge ({_ID}) ({_ID}) ({_ID})"),
    "delete edge": re.compile(rf"delete edge ({_ID}) ({_ID}) ({_ID})"),
    "create node": re.compile(rf"create node ({_ID}) {_TEXT}"),
    "add definition": re.compile(rf"add definition {_TEXT} to ({_ID})"),
}
ID = re.compile(_ID)


@dataclass(frozen=True)
class Change:
    """One KGCL statement. `subject` is the id the statement is about. `text` is the synonym, the new definition,
    the new name or a new node's label; `old` is a rename's current name. An edge has `predicate` and `target`
    instead of text."""
    kind: str
    subject: str
    text: str = ""
    old: str = ""
    predicate: str = ""
    target: str = ""


def text_problem(text):
    """Why a text cannot go into a KGCL line, or None when it can."""
    if not text:
        return "the text is empty"
    if text != text.strip():
        return "the text starts or ends with a space"
    if TYPOGRAPHIC in text:
        return (f"the text holds the typographic apostrophe {TYPOGRAPHIC}, which a KGCL line uses to write a straight "
                "apostrophe; write it as a straight apostrophe (')")
    if "\\" in text:
        return "the text holds a backslash, which the official KGCL tools would write twice"
    if any(unicodedata.category(c) in ("Cc", "Zl", "Zp") for c in text):
        return "the text holds a line break or another control character, and a KGCL line is one line"
    return None


def _texts(change):
    """The quoted texts of a change: a rename has two, an edge none, the others one."""
    if change.kind == "rename":
        return (change.old, change.text)
    return () if change.kind.endswith("edge") else (change.text,)


def _encode(text):
    return text.replace("'", TYPOGRAPHIC)


def _decode(text):
    return text.replace(TYPOGRAPHIC, "'")


def _check_text(text, line):
    problem = text_problem(text)
    if problem:
        raise ValueError(f"{problem}: {line}")


def read_line(line):
    """The Change one KGCL line states. Raises ValueError for any other line."""
    for kind, form in _FORMS.items():
        m = form.fullmatch(line)
        if not m:
            continue
        if kind in ("create synonym", "remove synonym", "add definition"):
            change = Change(kind, subject=m.group(2), text=_decode(m.group(1)))
        elif kind in ("change definition", "create node"):
            change = Change(kind, subject=m.group(1), text=_decode(m.group(2)))
        elif kind == "rename":
            change = Change(kind, subject=m.group(1), old=_decode(m.group(2)), text=_decode(m.group(3)))
        else:
            change = Change(kind, subject=m.group(1), predicate=m.group(2), target=m.group(3))
        for text in _texts(change):
            _check_text(text, line)
        return change
    raise ValueError(f"{NOT_APPLIED}: {line}")


def read_lines(text):
    """The Changes of a change file: one KGCL line each. Blank lines are skipped; any other line must be a change."""
    return [read_line(line) for line in text.splitlines() if line.strip()]


def write_line(change):
    """The KGCL line of one Change. Raises ValueError when the change cannot be written."""
    if change.kind not in KINDS:
        raise ValueError(f"{NOT_APPLIED}: {change.kind}")
    ids = (change.subject, change.predicate, change.target) if change.kind.endswith("edge") else (change.subject,)
    for value in ids:
        if not ID.fullmatch(value or ""):
            raise ValueError(f"{value!r} is not an id of the form prefix:name (for {change.kind})")
    for text in _texts(change):
        problem = text_problem(text)
        if problem:
            raise ValueError(f"{problem} (for {change.kind} of {change.subject})")
    if change.kind == "create synonym":
        return f"create exact synonym '{_encode(change.text)}' for {change.subject}"
    if change.kind == "remove synonym":
        return f"remove synonym '{_encode(change.text)}' for {change.subject}"
    if change.kind == "change definition":
        return f"change definition of {change.subject} to '{_encode(change.text)}'"
    if change.kind == "rename":
        return f"rename {change.subject} from '{_encode(change.old)}' to '{_encode(change.text)}'"
    if change.kind == "create node":
        return f"create node {change.subject} '{_encode(change.text)}'"
    if change.kind == "add definition":
        return f"add definition '{_encode(change.text)}' to {change.subject}"
    return f"{change.kind} {change.subject} {change.predicate} {change.target}"


def write_lines(changes):
    """A change file's text: one line per change, each ending with a line end."""
    return "".join(write_line(c) + "\n" for c in changes)


def main(argv=None, *, prog=None):
    parser = ArgumentParser(prog=prog, description=__doc__)
    parser.add_argument("file", type=Path, help="UTF-8 KGCL change file.")
    args = parser.parse_args(argv)
    try:
        normalized = write_lines(read_lines(args.file.read_text(encoding="utf-8")))
    except (OSError, ValueError) as error:
        parser.exit(2, f"{error}\n")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.stdout.write(normalized)
    return 0
