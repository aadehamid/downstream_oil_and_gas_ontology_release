"""The registry: the contexts a block may run in, the reasons a block may be skipped for, and the release the
documents' examples describe."""
from __future__ import annotations

import hashlib
import importlib
import re
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath, PureWindowsPath

ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT / "scripts" / "doc_snippets.toml"


def tree_module(name):
    """A module of this tree's kpi_store package, such as kpi_store.setup_check. Another copy of the package may
    already be loaded, from a folder that is gone: a test that unpacks the release zip leaves one behind. So a
    package loaded from outside this tree is set aside while this one is imported, and put back afterwards."""
    root = str(ROOT.resolve())
    ours = lambda n: n == "kpi_store" or n.startswith("kpi_store.")   # noqa: E731

    def this_trees(n, module):
        # kpi_store.setup_check is this tree's when it was loaded from kpi_store/setup_check.py at the tree's top,
        # not from a copy anywhere else, inside the tree (a virtual environment) or outside it
        path = ROOT.resolve().joinpath(*n.split("."))
        loaded = Path(getattr(module, "__file__", "") or "/").resolve()
        return loaded in (path.with_suffix(".py"), path / "__init__.py")
    foreign = any(ours(n) and not this_trees(n, m) for n, m in list(sys.modules.items()))
    saved = {n: sys.modules.pop(n) for n in [n for n in sys.modules if ours(n)]} if foreign else {}
    sys.path.insert(0, root)
    try:
        return importlib.import_module(name)
    finally:
        sys.path.remove(root)
        if saved:
            for n in [n for n in sys.modules if ours(n)]:
                del sys.modules[n]
            sys.modules.update(saved)

TAGS = ("run", "expect", "skip", "file", "excerpt", "usage", "parse", "nested")
RUN_LANGS = ("bash", "sh", "python", "powershell", "cmd")
PARSE_LANGS = ("json", "toml", "yaml", "ini", "turtle", "sparql", "sql", "cypher")
# A skipped block in one of these languages is still parsed, so a typing error in it fails.
PARSED_WHEN_SKIPPED = PARSE_LANGS + ("python",)
# A value the reader must fill in, such as <your workspace>.
PLACEHOLDER = re.compile(r"<([A-Za-z0-9][A-Za-z0-9 _-]*)>")
# A placeholder's value goes into a block's text, so it may hold no character a shell reads as syntax.
SAFE_VALUE = re.compile(r"[A-Za-z0-9._/:@=+,\\-]+")
# A check that a block starts (scripts/check.sh in a copy of the tree) must run no block itself, or a guide that
# runs the check would start the check again without end. The running check hands its blocks a random value in
# NESTED and, in NESTED_FILE, the path of a file in its temporary folder that holds the same value. A check that
# finds both, and finds them equal, was started by a block and runs nothing. The variable alone proves nothing:
# a check that finds it without the file refuses to go on, so no leftover variable can turn the check off.
NESTED = "DOC_SNIPPETS_NESTED"
NESTED_FILE = "DOC_SNIPPETS_NESTED_FILE"
# An example shows what a command printed on the release as it was when the documents were written: its versions,
# its counts. After a correction or a new version of a module the same command prints something else, and that
# is right. So the registry records which release the examples describe, as one SHA-256 of the files that change
# with every package version (the catalog of all releases) and with the release's name (release.json). On any other
# release the check runs no block.
SHA256 = re.compile(r"[0-9a-f]{64}")
DESCRIBES_LINE = re.compile(r'^(sha256\s*=\s*")[0-9a-f]{64}(")', re.M)


class RegistryError(Exception):
    """The registry file is wrong: an unknown key, a context with no base."""


@dataclass
class Context:
    name: str
    base: str                                   # "empty" or "release-copy"
    git: bool = False                           # start the copy as a Git repository with one commit
    needs_env: tuple = ()                       # the context runs only when each of these is set
    pass_env: tuple = ()
    home: str = "temporary"                     # "real" keeps the reader's home, for a signed-in command line
    timeout: int = 120                          # seconds for one block
    placeholders: dict = field(default_factory=dict)
    set_env: dict = field(default_factory=dict)  # variables a block gets: text, or env:NAME for another variable's value
    about: str = ""
    owner: str = ""                             # the document whose chain this is; other documents continue it
    fixture: str = ""                           # a command line; `<it> up` before the first block, `<it> down` at the end
    runs: dict = field(default_factory=dict)    # language -> the command line that runs a block's text, given as a file
    settings_file: str = ""                     # the set_env variable whose value is a settings file that names variables

    def missing(self, environ) -> list:
        return [name for name in self.needs_env if not environ.get(name)]


@dataclass
class Registry:
    contexts: dict
    reasons: dict
    temporary: tuple
    describes: tuple = ()       # the files whose digest names the release the examples describe; () compares nothing
    sha256: str = ""            # their digest when the examples were last brought up to date

    @property
    def described(self) -> str:
        """The files of the digest, as messages name them."""
        return " and ".join(self.describes)


def _not_inside(name):
    """True when a path of the registry is absolute or climbs out, on either system: on Windows "/x" has no drive,
    so Path.is_absolute alone would let it through."""
    return (PurePosixPath(name).is_absolute() or PureWindowsPath(name).is_absolute() or name.startswith(("/", "\\"))
            or ".." in PureWindowsPath(name).parts)


def load_registry(path: Path = REGISTRY) -> Registry:
    with path.open("rb") as f:
        data = tomllib.load(f)
    unknown = set(data) - {"reasons", "temporary_reasons", "contexts", "describes"}
    if unknown:
        raise RegistryError(f"{path.name}: unknown key {sorted(unknown)}")
    reasons = dict(data.get("reasons", {}))
    temporary = tuple(data.get("temporary_reasons", ()))
    for name, meaning in reasons.items():
        if not isinstance(meaning, str):    # a key written under [reasons] by mistake, such as temporary_reasons
            raise RegistryError(f"{path.name}: the reason {name} needs a sentence that says what it means")
    for name in temporary:
        if name not in reasons:
            raise RegistryError(f"{path.name}: temporary reason {name} is not a reason")
    contexts = {}
    for name, raw in data.get("contexts", {}).items():
        raw = dict(raw)
        extra = set(raw) - {"base", "git", "needs_env", "pass_env", "home", "timeout", "placeholders", "set_env", "about", "owner", "fixture", "runs",
                            "settings_file"}
        if extra:
            raise RegistryError(f"{path.name}: context {name} has unknown key {sorted(extra)}")
        if raw.get("base") not in ("empty", "release-copy"):
            raise RegistryError(f"{path.name}: context {name} needs base = \"empty\" or \"release-copy\"")
        if raw.get("home", "temporary") not in ("temporary", "real"):
            raise RegistryError(f"{path.name}: context {name} needs home = \"temporary\" or \"real\"")
        contexts[name] = Context(name=name, base=raw["base"], git=bool(raw.get("git", False)),
                                 needs_env=tuple(raw.get("needs_env", ())), pass_env=tuple(raw.get("pass_env", ())),
                                 home=raw.get("home", "temporary"), timeout=int(raw.get("timeout", 120)),
                                 placeholders=dict(raw.get("placeholders", {})), set_env=dict(raw.get("set_env", {})),
                                 about=raw.get("about", ""), owner=raw.get("owner", ""),
                                 fixture=raw.get("fixture", ""), runs=dict(raw.get("runs", {})),
                                 settings_file=raw.get("settings_file", ""))
        if not isinstance(contexts[name].settings_file, str):
            raise RegistryError(f"{path.name}: context {name} needs settings_file as the name of one variable")
        c = contexts[name]
        if c.settings_file and c.settings_file not in c.set_env and c.settings_file not in c.needs_env:
            raise RegistryError(f"{path.name}: context {name} names settings_file {c.settings_file}, which its "
                                "set_env does not set and its needs_env does not list")
        lower = [v for v in (*c.needs_env, *c.pass_env, *c.set_env) if v != v.upper()]
        if lower:
            # Windows reads a name without case. In capitals, every name means the same variable on every system.
            raise RegistryError(f"{path.name}: context {name} names {lower[0]}: write the names of variables in capitals")
        if contexts[name].owner and _not_inside(contexts[name].owner):
            raise RegistryError(f"{path.name}: context {name} needs owner as a document's path relative to the release's top folder")
        if (contexts[name].fixture or contexts[name].runs) and contexts[name].base != "release-copy":
            raise RegistryError(f"{path.name}: context {name} has a fixture or runs, so it needs base = \"release-copy\": "
                                "their commands are files of the release")
    describes = dict(data.get("describes", {}))
    if "describes" in data:
        names, digest = describes.get("files"), describes.get("sha256")
        if (set(describes) != {"files", "sha256"} or not isinstance(names, list) or not names
                or any(not isinstance(n, str) or not n or _not_inside(n) for n in names)):
            raise RegistryError(f"{path.name}: [describes] needs files, a list of paths relative to the release's top folder, "
                                "and sha256")
        if not isinstance(digest, str) or not SHA256.fullmatch(digest):
            raise RegistryError(f"{path.name}: [describes] sha256 must be 64 hexadecimal digits in lower case")
    return Registry(contexts=contexts, reasons=reasons, temporary=temporary,
                    describes=tuple(describes.get("files", ())), sha256=describes.get("sha256", ""))


def release_digest(root: Path, registry: Registry) -> str | None:
    """The digest of the release in `root`: the SHA-256 of the files the registry names, one after the other in its
    order, with CRLF line ends read as LF, so a checkout on Windows gives the same value. For one file it is that
    file's SHA-256. None when the registry names no file or the folder lacks one: then there is no release to
    compare, as in a folder a test writes."""
    targets = [Path(root) / name for name in registry.describes]
    if not targets or not all(t.is_file() for t in targets):
        return None
    digest = hashlib.sha256()
    for target in targets:
        digest.update(target.read_bytes().replace(b"\r\n", b"\n"))
    return digest.hexdigest()


def write_release_digest(path: Path, digest: str) -> bool:
    """Writes the digest into the registry file's [describes] table. Returns False when the file has no such line."""
    text = path.read_text(encoding="utf-8")
    new, count = DESCRIBES_LINE.subn(lambda m: m.group(1) + digest + m.group(2), text)
    if count != 1:
        return False
    if new != text:
        with path.open("w", encoding="utf-8", newline="\n") as f:
            f.write(new)
    return True
