"""Render the fixed read-only composite questions from approved schema roles."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

import composite_question_roles as R
from confirm_composite_roles import ordered_paths

TEMPLATES = Path(__file__).resolve().parent / "composite-questions"
# Each registered predecessor question has one template.
QUESTIONS = ("q1", "q4", "q6", "q7")

# The two graph names reach `USE graph.byName(...)` as parameters, so no database name is written into a query.
GRAPH_PARAMS = {R.GOVERNANCE: "governance_graph", R.REFERENCE: "reference_graph"}
PATH_PARAMETER = "system_to_table_paths"
INTERNAL_PARAMS = {*GRAPH_PARAMS.values(), PATH_PARAMETER}

# A role placeholder: two braces, the kind, a colon, the role's name, two braces. Group 1 is the kind, group 2 the name.
PLACEHOLDER = re.compile(r"\{\{\s*([a-z]+)\s*:\s*([A-Za-z0-9_.]+)\s*\}\}")

# The words the write guard refuses: the clauses and commands known to change a graph, a database or the server.
# A procedure call is refused too, because a procedure can write: the templates need none. The guard works by
# word. The runner also uses a read transaction and requires an operator with read-only access.
WRITE_WORDS = ("CREATE", "MERGE", "SET", "DELETE", "DETACH", "REMOVE", "DROP", "FOREACH", "LOAD", "ALTER",
               "INSERT", "GRANT", "DENY", "REVOKE", "RENAME", "START", "STOP", "TERMINATE", "ENABLE", "DEALLOCATE",
               "REALLOCATE", "DRYRUN")


class RenderError(Exception):
    """The template cannot become a query: a write clause, an unknown role, a missing parameter."""


@dataclass
class Rendered:
    """A query ready to run: its text, its parameters with the two graph names, the columns that hold
    language-tagged text, and the roles its placeholders used."""
    question: str
    title: str
    query: str
    params: dict
    language_tagged: tuple[str, ...] = ()
    roles: tuple[str, ...] = field(default_factory=tuple)


def template_text(question: str) -> str:
    """A question's template, read from templates/. The name is checked against QUESTIONS first, so no text from
    the command line becomes part of a path."""
    if question not in QUESTIONS:
        raise RenderError(f"no question named {question}: choose one of {', '.join(QUESTIONS)}")
    with (TEMPLATES / f"{question}.cypher").open(encoding="utf-8", newline="\n") as f:
        return f.read()


def code_only(text: str) -> str:
    """The text with comments, quoted strings, backtick names and placeholders blanked, so a word inside one of
    them is never read as a parameter."""
    pattern = re.compile(r"/\*.*?\*/|//[^\n]*|'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"|`(?:``|[^`])*`|\{\{.*?\}\}",
                         re.S)
    return pattern.sub(" ", text)


# One Cypher token. The order of the alternatives matters: a comment, a string and a backtick name are tried before
# a bare word, so a word inside one of them is never a separate token.
TOKEN = re.compile(r"""
      (?P<skip>\s+|/\*.*?\*/|//[^\n]*)                   # white space and comments say nothing
    | (?P<text>'(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*")      # a quoted string
    | (?P<name>`(?:``|[^`])*`)                           # a name in backticks
    | (?P<placeholder>\{\{.*?\}\})                       # a role placeholder
    | (?P<param>\$[A-Za-z0-9_]+)                         # a parameter
    | (?P<word>\w+)                            # a keyword, a variable or a number
    | (?P<mark>.)                                        # any other single character
""", re.S | re.X)


def tokens(text: str) -> list[tuple[str, str]]:
    """The text as (kind, text) pairs, without white space and comments. A string, a backtick name, a placeholder
    and a parameter are each one token, so nothing inside one is ever read as a keyword."""
    return [(match.lastgroup, match.group()) for match in TOKEN.finditer(text) if match.lastgroup != "skip"]


def _is_subquery(found: list[tuple[str, str]], at: int) -> bool:
    """True when the tokens from `at` open a subquery: `{`, or an import list in parentheses and then `{`.
    The import list is empty, `*`, or variable names with commas between them."""
    def mark(i, char):
        return i < len(found) and found[i] == ("mark", char)

    if mark(at, "{"):
        return True
    if not mark(at, "("):
        return False
    at += 1
    if mark(at, "*"):
        at += 1
    else:
        while at < len(found) and found[at][0] == "word":
            at += 1
            if not mark(at, ","):
                break
            if at + 1 >= len(found) or found[at + 1][0] != "word":
                return False                   # a comma with no name after it
            at += 1
    return mark(at, ")") and mark(at + 1, "{")


def refuse_writes(text: str) -> None:
    """Raises RenderError when the template holds one of WRITE_WORDS as a bare word, a procedure call, or
    IN TRANSACTIONS. The runner also uses a read transaction, so this is the first of two
    guards. It stops such a template before it reaches the server, with a message that names the clause. It also
    refuses a harmless template that uses one of the words as a variable or a map key."""
    found = tokens(text)
    for i, (kind, word) in enumerate(found):
        # A word after a dot is a property name, such as n.set. Everywhere else a bare word can be a keyword.
        if kind != "word" or (i and found[i - 1] == ("mark", ".")):
            continue
        keyword = word.upper()
        if keyword in WRITE_WORDS:
            raise RenderError(f"refused: the template holds the write clause {keyword}; questions only read")
        # An allow list: after CALL only a subquery may follow. Any other form is a procedure call, and a
        # procedure can write.
        if keyword == "CALL" and not _is_subquery(found, i + 1):
            raise RenderError("refused: the template calls a procedure; after CALL only a subquery may follow, "
                              "as CALL { or CALL (variables) {")
        # CALL { ... } IN TRANSACTIONS commits in batches, which a single read transaction cannot hold.
        if keyword == "IN":
            following = [w.upper() for k, w in found[i + 1:i + 4] if k == "word"]
            if "TRANSACTIONS" in following:
                raise RenderError("refused: the template opens its own transactions; a question runs in one "
                                  "read transaction")


def _header(text: str):
    """The template's header: (title, {parameter: its rule}, the needs-any groups, the language-tagged columns).
    It reads the comment lines at the top and stops at the first line of query or the first //# directive. A
    comment line with no known key is prose and is passed over."""
    title, params, needs_any, tagged = "", {}, [], ()
    for line in text.splitlines():
        if not line.startswith("//") or line.startswith("//#"):
            break
        key, _, rest = line[2:].partition(":")
        key, rest = key.strip(), rest.strip()
        if key == "title":
            title = rest
        elif key == "param":
            name, rule, *_ = [part.strip() for part in rest.split("|")] + [""]
            if rule == "required":
                params[name] = {"required": True}
            elif rule.startswith("default "):
                params[name] = {"required": False, "default": json.loads(rule[len("default "):])}
            else:
                raise RenderError(f"parameter {name}: write 'required' or 'default <JSON value>'")
        elif key == "needs-any":
            needs_any.append(rest.split())
        elif key == "language-tagged":
            tagged = tuple(rest.split())
    return title, params, needs_any, tagged


def _conditionals(text: str, bindings: dict) -> str:
    """The template without its //# directive lines and without the parts whose roles have no value. Blocks
    nest: a line stays only when every block around it stays."""
    kept, open_ifs = [], []          # one entry per open //#if: does its current part stay?
    for number, line in enumerate(text.splitlines(), 1):
        directive = line.strip()
        if directive.startswith("//#if "):
            names = directive[len("//#if "):].split()
            unknown = [name for name in names if name not in ROLES]
            if unknown:
                raise RenderError(f"line {number}: no role named {', '.join(unknown)}")
            open_ifs.append(all(bindings[name] is not None for name in names))
        elif directive == "//#else":
            if not open_ifs:
                raise RenderError(f"line {number}: //#else without //#if")
            open_ifs[-1] = not open_ifs[-1]
        elif directive == "//#endif":
            if not open_ifs:
                raise RenderError(f"line {number}: //#endif without //#if")
            open_ifs.pop()
        elif directive.startswith("//#"):
            raise RenderError(f"line {number}: {directive} is not //#if, //#else or //#endif")
        elif all(open_ifs):
            kept.append(line)
    if open_ifs:
        raise RenderError("an //#if has no //#endif")
    return "\n".join(kept) + "\n"


def quote(name: str) -> str:
    """The name in backticks, with a backtick inside it doubled, so a name that holds a backtick, a space or a
    quote is still read as one name. A name that holds a backslash is refused: a Cypher parser that reads Unicode
    escapes (a backslash, u and four hexadecimal digits) before the quotes would turn one into a character, a
    backtick included."""
    if not isinstance(name, str) or not name or "\x00" in name:
        raise RenderError(f"not a usable name: {name!r}")
    if "\\" in name:
        raise RenderError(f"not a usable name: {name!r} holds a backslash, which could be read as the start of an escape")
    return "`" + name.replace("`", "``") + "`"


ROLES = {role.name: role for role in R.ROLES}


def identifier(kind, role_name, bindings):
    role = ROLES.get(role_name)
    if role is None or kind != role.kind:
        raise RenderError(f"The template names an unknown or incorrectly typed role: {role_name}.")
    value = bindings[role_name]
    if value is None:
        raise RenderError(f"The question needs a reviewed binding for {role_name}.")
    if role.kind == R.PATH:
        paths = ordered_paths(value)
        types = "|".join(quote(kind) for kind in sorted({edge[1] for path in paths for edge in path}))
        return f"-[:{types}*1..{max(map(len, paths))}]->"
    return quote(value)


def render_text(question, text, bindings, params, graphs):
    """Build a fixed query using already verified labels, properties and paths."""
    refuse_writes(text)   # on the template as written, before any name from the mapping enters the text
    title, declared, needs_any, tagged = _header(text)
    for group in needs_any:
        unknown = [name for name in group if name not in ROLES]
        if unknown:
            raise RenderError(f"needs-any: no role named {', '.join(unknown)}")
        if all(bindings[name] is None for name in group):
            raise RenderError(f"question {question} needs one of the roles {', '.join(group)}, and none has a value")
    used = []

    def replace(match):
        used.append(match.group(2))
        return identifier(match.group(1), match.group(2), bindings)

    body = _conditionals(text, bindings)
    # Anything in double braces that is not a well-formed placeholder is a typing mistake in the template. Left
    # alone it would reach the server as query text.
    for found in re.findall(r"\{\{.*?\}\}", body, re.S):
        if not PLACEHOLDER.fullmatch(found):
            raise RenderError(f"{found} is not a placeholder of the form {{{{kind:role}}}}")
    query = PLACEHOLDER.sub(replace, body)

    supplied = dict(params or {})
    unknown = sorted(set(supplied) - set(declared))
    if unknown:
        raise RenderError(f"question {question} has no parameter {', '.join(unknown)}")
    values = {}
    for name, rule in declared.items():
        if name in supplied:
            values[name] = supplied[name]
        elif rule["required"]:
            raise RenderError(f"question {question} needs the parameter {name}")
        else:
            values[name] = rule["default"]
    for graph, name in GRAPH_PARAMS.items():
        values[name] = graphs[graph]
    if "system_to_table" in used:
        values[PATH_PARAMETER] = ordered_paths(bindings["system_to_table"])
    # Every $name in the query's code must have a value now. A template that uses a parameter its header does
    # not declare would otherwise fail on the server with a less clear message.
    undeclared = sorted(set(re.findall(r"\$([A-Za-z_][A-Za-z0-9_]*)", code_only(query))) - set(values))
    if undeclared:
        raise RenderError(f"the template uses the parameter {', '.join(undeclared)} and does not declare it")
    return Rendered(question, title, query, values, tagged, tuple(dict.fromkeys(used)))



def render(question, mapping, params, graphs):
    """Return one registered question and its separate database parameters."""
    bindings = mapping["bindings"]
    rendered = render_text(question, template_text(question), bindings, params, graphs)
    values = rendered.params
    for key in ("system", "kpi"):
        if key in values and (not isinstance(values[key], str) or (question != "q1" and not values[key].strip())):
            raise RenderError(f"Supply a text value for {key}.")
    if "sample" in values and (type(values["sample"]) is not int or values["sample"] < 0):
        raise RenderError("Supply a nonnegative integer for sample.")
    if "terms" in values and (not isinstance(values["terms"], list) or not values["terms"]
                              or any(not isinstance(term, str) or not term.strip() for term in values["terms"])):
        raise RenderError("Supply a nonempty list of search terms.")
    if question == "q7" and not (
        all(bindings[role] is not None for role in ("policy.node", "policy.name", "policy.applies_to"))
        or any(bindings[role] is not None for role in ("system.classification", "table.classification"))
    ):
        raise RenderError("Q7 needs a complete named-policy binding or a system or table classification.")
    return rendered
