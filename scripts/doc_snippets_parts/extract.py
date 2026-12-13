"""The documents of the tree and the code blocks of a document."""
from __future__ import annotations

import itertools
import ntpath
import os
import posixpath
import re
import shlex
import subprocess
from dataclasses import dataclass
from pathlib import Path

from .registry import TAGS

FENCE = re.compile(r"^( *)(`{3,}|~{3,})(.*)$")
LIST_ITEM = re.compile(r"^( *)([-*+]|\d{1,9}[.)])( +|$)")
SKIP_DIRS = {".git", "__pycache__", ".venv", ".pytest_cache", "node_modules"}
# A character that ends a folder's name, in a path, a list of paths or a command line. The tree's path followed by
# any other character, as kpi-store is followed by - in kpi-store-local, starts the name of another folder. A $
# ends it too: in a shell, kpi-store${EMPTY} is the tree.
_NAME_ENDS = re.compile(r"""[\s/\\:;,=|&<>*?"'`$]""")
# Where one item of a value ends and the next begins: a space, a list separator, = or a quote; on POSIX also :.
_ITEM_ENDS = {False: re.compile(r"""[\s:;,=|"'`]"""), True: re.compile(r"""[\s;,=|"'`]""")}


@dataclass
class Block:
    doc: str            # the document, relative to the root
    line: int           # the line of the opening fence
    lang: str
    tag: str
    value: str          # the context of a run block, the path of a file or excerpt block
    attrs: dict
    flags: set
    body: str
    scope: str = ""     # blocks of one nested example share a scope, and so their own contexts
    expect_follows: bool = False    # the next block of the scope is an `expect` block

    @property
    def where(self) -> str:
        return f"{self.doc}:{self.line}"


def no_git_env(environ) -> dict:
    return {k: v for k, v in environ.items() if not k.startswith("GIT_")}


def _without_device(path: str) -> str:
    r"""A Windows path with its device prefix read as the plain path it stands for: \\?\UNC\server\share or
    \\.\UNC\server\share as \\server\share, and \\?\C:\ or \\.\C:\ as C:\, so that .. stops at the share or drive.
    Any other device path, as \\.\Volume{...}\, is kept: normpath already stops .. at the device."""
    # A run of slashes counts as one anywhere in the prefix, as it does in the rest of the path.
    device = re.match(r"[\\/]{2,}[.?][\\/]+(?:(UNC[\\/]+)|(?=[A-Za-z]:))", path, re.IGNORECASE)
    if not device:
        return path
    return ("\\\\" if device.group(1) else "") + path[device.end():]


def _windows_item(item: str) -> str:
    """An item of a Windows value with each run of slashes made one backslash, except the two that start a share's
    path, so that normpath keeps the share and resolves . and .. inside it."""
    item = _without_device(item)
    share = re.match(r"[\\/]{2,}(?=[^\\/])", item)
    return ("\\\\" if share else "") + re.sub(r"[\\/]+", r"\\", item[share.end() if share else 0:])


def _with_path_start(items, windows: bool):
    """Each item, and also each item from every place where a path may start in it: a run of slashes, or on Windows a
    drive letter. So . and .. are resolved from that path's own start, as after a flag's letter in -I/usr/include or
    /I\\\\server\\share. Where the item holds no . or .. folder, every start reads alike, so only the item itself is
    read. The readings are made one at a time, so a long value never holds them all at once."""
    # A drive letter is matched without its slash, so a share's slashes after it, as in /LIBPATH:\\\\server, start a
    # path of their own.
    start = re.compile(r"[A-Za-z]:(?=[\\/])|(?<![\\/])[\\/]" if windows else r"(?<!/)/")
    dots = re.compile(r"(?:^|[\\/])\.\.?(?=[\\/]|$)" if windows else r"(?:^|/)\.\.?(?=/|$)")
    for item in items:
        if item:
            yield item
            if dots.search(item):
                yield from (item[m.start():] for m in start.finditer(item) if m.start())


def names_tree(value: str, trees, windows: bool = os.name == "nt") -> bool:
    """True when the value names one of the trees or a path inside it, by whole folder names: the tree's path, found
    anywhere in the value as written, or in it or one of its items with . and .. resolved, must end where a folder's
    name ends. So kpi-store-local beside the tree kpi-store is another folder, and kpi-store-local/../kpi-store is
    the tree. On Windows the path is found in any case, with either slash or a run of them, and without the dots
    and spaces that Windows drops from the end of a name. Only the text is read: reaches_tree reads the disk."""
    patterns = []
    for tree in trees:
        parts = (re.sub(r"[\\/]+", "/", _without_device(tree)) if windows else tree).rstrip("/").split("/")
        found = r"[. ]*/".join(map(re.escape, parts)) if windows else re.escape("/".join(parts) or "/")
        # A lookahead finds every match, those that overlap included, as repo inside repos/repo.
        patterns.append(re.compile(f"(?=({found}))", re.IGNORECASE if windows else 0))
    # The whole value is read once; each item of it is also read from every place a path may start in it.
    items = itertools.chain([value], _with_path_start(_ITEM_ENDS[windows].split(value), windows))
    if windows:
        # Each run of slashes, of either kind, becomes one /, in the texts and the tree alike.
        texts = (re.sub(r"[\\/]+", "/", text)
                 for text in itertools.chain([value], (ntpath.normpath(_windows_item(item)) for item in items)))
    else:
        texts = itertools.chain([value], (posixpath.normpath(item) for item in items))
    for text in texts:
        for pattern in patterns:
            for match in pattern.finditer(text):
                rest = text[match.end(1):]
                if not rest or match.group(1) == "/" or _NAME_ENDS.match(rest):
                    return True
                if windows and (not rest.lstrip(". ") or _NAME_ENDS.match(rest.lstrip("."))):
                    return True
    return False


def reaches_tree(value: str, tree: Path, cwd: Path, home: str) -> bool:
    """True when the value, or an item of it, read as a path on this disk is the tree or a path inside it. A path
    is read from each place one may start in an item, as after a flag's letters in -I/work/kpi-store/include. A
    leading ~ is home, a relative path starts at cwd, and links and junctions are followed. A folder is compared
    with the tree as the disk sees it, so other capitals on a disk that ignores case lead into the tree too. A
    variable inside the value, a hard link and a relative path right after a flag's letters are not read."""
    windows = os.name == "nt"
    # A drive letter starts a path only with a slash after it: c:123 is a word, and C: alone is another folder.
    starts = re.compile(r"[\\/~]|[A-Za-z]:(?=[\\/])" if windows else r"[/~]")
    # The whole value is read too, from each path start in it, so a path with a space in it is read whole.
    texts = {value.strip(" \"'"), *(value[m.start():].strip(" \"'") for m in starts.finditer(value))}
    for item in filter(None, re.split(r"""[\s;,=|&"'`]""" if windows else r"""[\s:;,=|&"'`]""", value)):
        texts.add(item)
        texts.update(item[m.start():] for m in starts.finditer(item))
    for text in texts:
        if re.match(r"~(?=[\\/]|$)", text):
            text = home + text[1:]
        elif windows and re.match(r"[A-Za-z]:(?![\\/])", text):
            continue        # a drive's own current folder, which only the shell knows
        try:
            path = Path(os.path.realpath(cwd / text))
            if any(folder.exists() and os.path.samefile(folder, tree) for folder in (path, *path.parents)):
                return True
        except (OSError, ValueError):
            continue
    return False


def tree_entries(root: Path) -> list:
    """Every file and every link of the tree, as paths relative to the root. Git names them when the root is a
    repository: the files it tracks and the new files it would add. A file Git ignores does not ship, so it is
    not part of the tree. A plain folder, such as an unpacked zip, is walked whole."""
    try:
        env = no_git_env(os.environ)
        top = subprocess.run(["git", "-C", str(root), "rev-parse", "--show-toplevel"], capture_output=True,
                             text=True, env=env, encoding="utf-8")
        if top.returncode == 0 and Path(top.stdout.strip()).resolve() == root.resolve():
            out = subprocess.run(["git", "-C", str(root), "ls-files", "-z", "--cached", "--others",
                                  "--exclude-standard"], capture_output=True, check=True, env=env).stdout
            return sorted(p for p in out.decode("utf-8").split("\0") if p and os.path.lexists(root / p))
    except FileNotFoundError:
        pass
    found = []
    for folder, dirs, files in os.walk(root):
        links = [d for d in dirs if (Path(folder) / d).is_symlink()]
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and d not in links)
        found += [(Path(folder) / f).relative_to(root).as_posix() for f in files + links]
    return sorted(found)


def tree_files(root: Path) -> list:
    """The entries of the tree that are files, a link to a file among them."""
    return [p for p in tree_entries(root) if (root / p).is_file()]


def documents(root: Path) -> list:
    """Every Markdown document of the tree. None is left out: a folder of generated or received documents has
    no code block today, and one that gains a block must tag it like any other."""
    return [p for p in tree_files(root) if p.lower().endswith(".md")]


def parse_info(info: str):
    """A fence's info string as (language, tag, value, attributes, flags), or an error text."""
    try:
        words = shlex.split(info)
    except ValueError as e:
        return None, f"the info string cannot be read ({e})"
    if not words:
        return None, "the block has no language and no tag"
    if len(words) == 1:
        return None, f"the block has no tag after its language `{words[0]}`"
    lang, head, rest = words[0], words[1], words[2:]
    tag, _, value = head.partition("=")
    if tag not in TAGS:
        return None, f"unknown tag `{tag}`: use one of {', '.join(TAGS)}"
    attrs, flags = {}, set()
    for word in rest:
        key, eq, val = word.partition("=")
        if eq:
            if key in attrs:
                return None, f"the attribute `{key}` is given twice"
            attrs[key] = val
        else:
            flags.add(word)
    return (lang, tag, value, attrs, flags), None


class _Loose:
    """Reads the lines outside fences and reports code that is not in a fence: a block indented by four spaces,
    and a raw <pre> or <code> block. Neither can carry a tag, so neither can be tested.

    The indented block follows CommonMark. A line is code when it is indented four or more spaces beyond the
    list item it sits in and it does not continue a paragraph. So the text of a list item, however deep, and a
    wrapped line under a paragraph are not code."""

    def __init__(self, doc):
        self.doc, self.problems = doc, []
        self.offsets = []           # where the content of each open list item starts
        self.in_paragraph = self.in_code = self.in_comment = self.quoted = False

    def not_text(self):
        """A fence, or anything else that ends a paragraph, was just read."""
        self.in_paragraph = self.in_code = False

    def line(self, number, raw):
        line = raw.expandtabs(4)
        if self.in_comment or line.strip().startswith("<!--"):
            self.in_comment = "-->" not in line
            self.not_text()
            return
        if not line.strip():
            self.in_paragraph = False
            return
        indent = len(line) - len(line.lstrip(" "))
        text = re.sub(r"`[^`]*`", "", line)
        if re.search(r"<pre\b", text, re.I) or re.match(r"\s*<code\b", text, re.I):
            self.problems.append(f"{self.doc}:{number}: a raw HTML code block cannot be tested; use a fenced block")
        if re.match(r"^\s*(>\s*)+(`{3,}|~{3,})", line):
            self.quoted = not self.quoted       # the fence that opens the quoted block is reported, not its end
            if self.quoted:
                self.problems.append(f"{self.doc}:{number}: a code block inside a block quote cannot be tested; "
                                     "move it out of the quote")
        item = LIST_ITEM.match(line)
        if item and not self.in_code:
            while self.offsets and indent < self.offsets[-1]:
                self.offsets.pop()
            if indent - (self.offsets[-1] if self.offsets else 0) < 4 or self.in_paragraph:
                spaces = len(item.group(3))
                self.offsets.append(indent + len(item.group(2)) + (spaces if 1 <= spaces <= 4 else 1))
                self.in_paragraph = True
                return
        if self.in_paragraph:
            return                              # a wrapped line of the paragraph, whatever its indent
        while self.offsets and indent < self.offsets[-1]:
            self.offsets.pop()
        if indent - (self.offsets[-1] if self.offsets else 0) >= 4:
            if not self.in_code:
                self.problems.append(f"{self.doc}:{number}: a code block indented by four spaces cannot be "
                                     "tested; use a fenced block")
            self.in_code = True
            return
        self.in_code = False
        # A heading or a rule is one line and starts no paragraph; anything else does.
        self.in_paragraph = not re.match(r" {0,3}(#{1,6}( |$)|([-*_] *){3,}$)", line)


def extract(doc: str, text: str, first_line: int = 1, scope: str = ""):
    """The fenced blocks of a document's text, in order, and the problems found while reading it. A block
    tagged `nested` holds a small document of its own: its blocks follow it, in their own scope."""
    blocks, problems = [], []
    lines = text.replace("\r\n", "\n").split("\n")
    loose = _Loose(doc)
    i = 0
    while i < len(lines):
        line = lines[i]
        m = FENCE.match(line)
        if not m or loose.in_comment or (m.group(2)[0] == "`" and "`" in m.group(3)):
            loose.line(first_line + i, line)    # also inline code that starts a line with three backticks
            i += 1
            continue
        indent, marks, info = m.group(1), m.group(2), m.group(3).strip()
        loose.not_text()
        opened, body = i, []
        i += 1
        closing = re.compile(rf"^ *{re.escape(marks[0])}{{{len(marks)},}}\s*$")
        while i < len(lines) and not closing.match(lines[i]):
            raw = lines[i]
            body.append(raw[len(indent):] if raw[:len(indent)].strip() == "" else raw.lstrip(" "))
            i += 1
        where = f"{doc}:{first_line + opened}"
        if i >= len(lines):
            problems.append(f"{where}: the code block is never closed")
            break
        i += 1
        parsed, error = parse_info(info)
        if error:
            problems.append(f"{where}: {error}")
            continue
        lang, tag, value, attrs, flags = parsed
        block = Block(doc=doc, line=first_line + opened, lang=lang, tag=tag, value=value, attrs=attrs, flags=flags,
                      body="\n".join(body), scope=scope)
        if tag == "nested":
            if lang != "markdown" or value or attrs or flags:
                problems.append(f"{where}: a nested block is written `markdown nested`, with nothing after it")
                continue
            inner, inner_problems = extract(doc, block.body, first_line + opened + 1, scope=f"{scope}/{block.line}")
            if not inner and not inner_problems:
                problems.append(f"{where}: the nested block holds no code block")
            blocks += inner
            problems += inner_problems
        else:
            blocks.append(block)
    for block, following in zip(blocks, blocks[1:]):
        block.expect_follows = following.tag == "expect" and following.scope == block.scope
    # Problems come out in the order of their lines, whichever reader found them.
    problems = sorted(problems + loose.problems, key=lambda p: int(p[len(doc) + 1:].split(":", 1)[0]))
    return blocks, problems
