"""Validate names and vocabulary rows before the Architect drafts a change."""

from itertools import zip_longest
import re
import unicodedata

from ds_business_process.intake import rules
from ds_business_process.intake.reference_choices import STANDARD_PREFIXES

VOCABULARY = "vocabulary"
REFERENCE_TABLE = "reference-table"
FULL_NAME = re.compile(r"[\w$-]{1,255}(?:\.[\w$-]{1,255}){2}")
MODULE_KEY = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")
NAME_LIMIT = 40
RESERVED_PREFIXES = {"dsbp", "term", "item", "sh", "shp"} | set(STANDARD_PREFIXES)

def text_problem(text):
    """Check nonblank text values for whitespace and control characters."""
    if not text or text != text.strip():
        return "use text without leading or trailing space"
    if any(unicodedata.category(char) == "Cc" and char not in "\t\n\r" for char in text):
        return "remove the control character"
    return None


def slug(text):
    return "-".join(re.findall(r"[a-z0-9]+", text.lower()))


def replica_key(name, system):
    tail = slug(name.rsplit(".", 1)[-1]).removeprefix(system + "-")
    return f"replica-{system}-{tail}" if tail and system else ""


def vocabulary_problem(answers):
    """Return the first invalid vocabulary row or hierarchy, if any."""
    names = [name.strip() for name in rules.positions(answers, "N4")]
    definitions, others, broader = (rules.positions(answers, question) for question in ("N5", "N6", "N7"))
    by_name = {}
    used = set()
    for name in filter(None, names):
        key = slug(name)
        if not key:
            return f'N4: "{name}" has no letter or digit to make the term\'s short key from'
        if key in used:
            return f'N4: "{name}" has the short key {key}, as another term has. Give each term a name of its own'
        used.add(key)
        by_name[name.casefold()] = name
    if not by_name:
        return "N4 names no term"

    under = {}
    for name, definition, other, parent in zip_longest(names, definitions, others, broader, fillvalue=""):
        if not name:
            if definition or other or parent:
                return "Each N5, N6 or N7 answer needs a corresponding term in N4."
            continue
        if not definition:
            return f"N5 needs a definition for {name}."
        aliases = [alias.strip().casefold() for alias in other.split(";")] if other.strip() else []
        if "" in aliases:
            return f'N6: give each other name of "{name}" a value, or leave the whole answer blank'
        if len(set(aliases)) != len(aliases) or name.casefold() in aliases:
            return f'N6: an other name of "{name}" is named twice or is the term\'s own name. Give each other name once'
        if parent:
            if parent.casefold() not in by_name:
                return f'N7: "{name}" is under "{parent}", which is not a term of N4. Name a term of this list'
            under[name] = by_name[parent.casefold()]
    for name in under:
        seen, current = set(), name
        while current in under and current not in seen:
            seen.add(current)
            current = under[current]
        if current in seen:
            return (f'N7: the chain of broader terms of "{name}" comes back to "{current}". '
                    "Give the chain a term at the top")
    return None
