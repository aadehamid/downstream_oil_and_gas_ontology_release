"""The settings file a context's commands read, checked before the context starts.

A block gets no variable that another context lists unless its own context lists it too (run.Runner.env). A local
settings file that names such a variable for a password would make every command that reads it fail, so the check
reads the file first and says which variable to rename.
"""
from __future__ import annotations

import os
import tomllib
from pathlib import Path

FOLD_CASE = os.name == "nt"     # Windows reads the names of variables without case


def _named_variables(table, path=""):
    """Each (key, variable) of a settings file whose key ends in `_env`, at any depth: [neo4j.local]
    password_env = "X" gives ("[neo4j.local] password_env", "X")."""
    for key, value in table.items():
        if isinstance(value, dict):
            yield from _named_variables(value, f"{path}.{key}" if path else key)
        elif key.endswith("_env") and isinstance(value, str):
            yield (f"[{path}] {key}" if path else key), value


def settings_problem(registry, environ, instance):
    """Reads the settings file of the context's `settings_file`. Returns None, or why its blocks cannot run: the
    file names, in a key that ends in `_env`, a variable that another context lists and this one does not. env()
    keeps such a variable from the block and the fixture, so every command that reads it would fail. The path is
    read as the commands read it: ~ is the block's home, and a relative path starts in the folder of the first
    block. A file that cannot be read is left to the commands, which say so themselves."""
    context = instance.context
    if not context.settings_file:
        return None
    source = context.set_env.get(context.settings_file, "env:" + context.settings_file)
    named_by = source[4:] if source.startswith("env:") else context.settings_file
    given = environ.get(source[4:], "") if source.startswith("env:") else source
    if not given:
        return None
    if context.home == "temporary":
        home = instance.home
    else:
        home = Path(environ.get("USERPROFILE" if os.name == "nt" else "HOME") or os.path.expanduser("~"))
    starts_at_home = given[:1] == "~" and given[1:2] in ("", "/", "\\")
    path = home / given[2:] if starts_at_home else Path(given)
    try:
        with open(Path(instance.cwd) / path, "rb") as f:
            settings = tomllib.load(f)
    except (OSError, ValueError):
        return None
    # On Windows, KPI_X and kpi_x are one variable, so there the names are compared without case. The registry
    # writes every name in capitals (registry.load_registry), so env() and this comparison agree.
    same = str.upper if FOLD_CASE else str
    mine = {same(n) for n in (*context.needs_env, *context.pass_env, *context.set_env)}
    for where, name in sorted(_named_variables(settings)):
        others = sorted(c.name for c in registry.contexts.values()
                        if same(name) in {same(n) for n in (*c.needs_env, *c.pass_env, *c.set_env)})
        if others and same(name) not in mine:
            whose = (f"the context `{others[0]}`" if len(others) == 1
                     else "the contexts " + ", ".join(f"`{o}`" for o in others))
            return (f"the settings file that {named_by} names gives {where} = \"{name}\", a variable of {whose}. "
                    f"The check keeps that variable from every block of `{context.name}`, so each command that "
                    "reads it would fail. Name a variable that no context lists, such as KPI_REH_NEO4J_PASSWORD, "
                    "set it to the same value, and run the check again")
    return None
