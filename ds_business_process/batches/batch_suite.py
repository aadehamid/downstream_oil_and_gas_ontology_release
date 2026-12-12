"""The batches' tests and the frozen batches (DSBP-DEC-0103).

`python ds_business_process/batches/batch_suite.py tests` prints the test file of every batch, one per line, in batch
order: B3, B5, B6, ..., by the number after B. scripts/check.sh runs them from this list, so a new batch adds its test
by adding the file `ds_business_process/batches/B<n>-<name>/test_*.py`, and changes no file outside
ds_business_process/.

Each batch's build_candidate.py builds on the build() of the batches it names (its PREVIOUS or BELOW line, its other
`_load` calls and the batch folders it reads), so each batch test rebuilds its whole chain from B3. The chain does not
follow the batch number: a core batch built in parallel is chained on the last core batch before it in merge order, so
the core chain B37, B41, B43, B40, B47, B48, B49, B56 follows that merge order. `chain()` therefore orders the batches by what their
build scripts name, each after every batch it builds on, the lower number first where the scripts leave the order open.
The newest batch is the one whose test holds RELEASE_FILES, the byte-for-byte comparison of the release files with a
fresh build (DSBP-DEC-0050); it ends the chain, and with no such test the chain's last batch is the newest.

A batch is frozen when `frozen.sha256` holds the SHA-256 of every file of its folder. The file also holds every file
outside the batch folders that the build of the batches the newest builds on reads (the validation module, the
baseline core, the registers). A frozen batch counts as changed when one of those files, a file of its folder or a
file of any batch before it in chain order changed, so a change to a batch marks every batch built on it as changed.

`freeze` also runs every test of the frozen batches with trace_plugin.py, which records each file a test and its
fixtures open, and lists in `frozen.sha256` the tests that rebuild a frozen batch and passed (`drop` lines), with
the SHA-256 of every file they read outside the frozen files (`read` lines): the decision register, BUILD-STATUS,
the registers. A test of the newest batch, or one that reads a file of the newest batch, is never listed.

`DSBP_FROZEN=1` (the fast lane, scripts/check-dsbp.sh) leaves out a listed test only while its batch is unchanged and
every file it read still has its SHA-256. So a change to a decision row runs again each test that read the register.
The newest batch is never frozen, so its test always runs: it rebuilds the whole chain from B3 and compares the
release files byte for byte. Without the variable every test runs: the full check, which runs by hand at the end of
each wave and before the release.

`python ds_business_process/batches/batch_suite.py freeze` writes `frozen.sha256` for every batch but the newest, and
refuses when one of their tests fails. Run it when a batch has merged and the full check passed on it. A pull request
that changes `frozen.sha256` or this machinery takes the full lane (scripts/lane.sh).
`python ds_business_process/batches/batch_suite.py status` gives the chain order and says which batches are frozen,
which have changed since, and how many tests DSBP_FROZEN=1 leaves out now.
"""
from __future__ import annotations

import ast
import hashlib
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MANIFEST = HERE / "frozen.sha256"
FOLDER = re.compile(r"^B(\d+)-")
SKIPPED_PARTS = {"__pycache__", ".pytest_cache"}


def rel(path: Path) -> str:
    return path.resolve().relative_to(ROOT).as_posix()


def batches() -> list[Path]:
    """Every batch folder, in batch order (by the number after B, not by name: B3 before B10)."""
    found = [p for p in HERE.iterdir() if p.is_dir() and FOLDER.match(p.name)]
    return sorted(found, key=lambda p: int(FOLDER.match(p.name).group(1)))


BATCH_NAME = re.compile(r"B\d+-[A-Za-z0-9_-]+")
RELEASE_LINE = re.compile(r"^RELEASE_FILES = ", re.MULTILINE)


def chained_on(folder: Path) -> set[str]:
    """The other batch folders that a batch's build_candidate.py names in a string (its PREVIOUS or BELOW line, a
    `_load`, a path into another batch's folder), its docstrings left out. A batch with no build script names none."""
    script = folder / "build_candidate.py"
    if not script.is_file():
        return set()
    tree = ast.parse(script.read_text(encoding="utf-8"))
    docs = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.body:
            first = n.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                docs.add(id(first.value))
    names = {b.name for b in batches()} - {folder.name}
    found = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs:
            found |= set(BATCH_NAME.findall(n.value)) & names
    return found


def release_batch() -> str | None:
    """The batch whose test holds RELEASE_FILES (a line that starts `RELEASE_FILES = `); None when no test does.
    Refuses when two batches' tests do."""
    found = [b.name for b in batches() for t in b.glob("test_*.py") if RELEASE_LINE.search(t.read_text(encoding="utf-8"))]
    if len(set(found)) > 1:
        raise SystemExit(f"more than one batch's test holds RELEASE_FILES: {' '.join(sorted(set(found)))}")
    return found[0] if found else None


def chain() -> list[Path]:
    """Every batch folder in chain order: each after every batch its build script names, the lower number first where
    that leaves the order open, and the batch whose test holds RELEASE_FILES last. Refuses a loop, or a batch built on
    the one that holds RELEASE_FILES."""
    import heapq
    folders = {b.name: b for b in batches()}
    number = {n: int(FOLDER.match(n).group(1)) for n in folders}
    needs = {n: chained_on(b) for n, b in folders.items()}
    release = release_batch()
    if release and [n for n, deps in needs.items() if release in deps]:
        raise SystemExit(f"{release} holds RELEASE_FILES but a batch builds on it: "
                         + " ".join(sorted(n for n, deps in needs.items() if release in deps)))
    order, placed = [], set()
    ready = [(number[n], n) for n, deps in needs.items() if not deps and n != release]
    heapq.heapify(ready)
    while ready:
        _, n = heapq.heappop(ready)
        order.append(n)
        placed.add(n)
        for m, deps in needs.items():
            if n in deps and m != release and deps <= placed:
                heapq.heappush(ready, (number[m], m))
    if release:
        if needs[release] - placed:
            raise SystemExit(f"{release} builds on a batch that is not in the chain: "
                             + " ".join(sorted(needs[release] - placed)))
        order.append(release)
    if len(order) != len(folders):
        raise SystemExit("the batches' build scripts name each other in a loop: "
                         + " ".join(sorted(set(folders) - set(order))))
    return [folders[n] for n in order]


def newest() -> str:
    """The newest batch, never frozen: the one whose test holds RELEASE_FILES, or the chain's last."""
    return chain()[-1].name


def tests() -> list[str]:
    """Every batch's test files, relative to the top folder, in batch order."""
    return [rel(t) for b in batches() for t in sorted(b.glob("test_*.py"))]


def folder_files(folder: Path) -> list[str]:
    """Every file of a batch folder but Python's caches, relative to the top folder."""
    out = []
    for dirpath, dirnames, filenames in os.walk(folder):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIPPED_PARTS)
        out += [rel(Path(dirpath) / f) for f in sorted(filenames) if not f.endswith(".pyc")]
    return out


def sha256(path: str) -> str:
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


class Manifest:
    """frozen.sha256, read: `hashes` {path: SHA-256} of the frozen folders' files and of the files their builds read;
    `reads` {path: SHA-256} of the other files a test that may be left out reads; `drops` {test ID: [those paths]}."""

    def __init__(self, hashes=None, reads=None, drops=None):
        self.hashes, self.reads, self.drops = dict(hashes or {}), dict(reads or {}), dict(drops or {})


def read_manifest(path: Path = MANIFEST) -> Manifest:
    """The manifest; an empty one when there is no file."""
    m = Manifest()
    if not path.exists():
        return m
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        if line.startswith("drop\t"):
            _, test, paths = line.split("\t", 2)
            m.drops[test] = paths.split()
        elif line.startswith("read "):
            digest, name = line[5:].split("  ", 1)
            m.reads[name] = digest
        else:
            digest, name = line.split("  ", 1)
            m.hashes[name] = digest
    return m


def frozen_batches(hashes: dict[str, str], order: list[Path] | None = None) -> list[str]:
    """The batch folders the manifest freezes, in chain order. The newest batch never counts as frozen."""
    names = {Path(p).parts[2] for p in hashes if p.startswith("ds_business_process/batches/B")}
    order = chain() if order is None else order
    return [b.name for b in order[:-1] if b.name in names]


def _same(path: str, digest: str, sha=None) -> bool:
    return (ROOT / path).is_file() and (sha or sha256)(path) == digest


def unchanged(hashes: dict[str, str], sha=None) -> list[str]:
    """The frozen batches whose build reads only files that still have their frozen SHA-256, in chain order. A batch
    counts when the shared files, its own folder and the folder of every batch before it in chain order (every batch
    it builds on among them) are unchanged, with no file added or removed."""
    order = chain()
    frozen = set(frozen_batches(hashes, order))
    shared = [p for p in hashes if not p.startswith("ds_business_process/batches/B")]
    ok = all(_same(p, hashes[p], sha) for p in shared)
    out = []
    for b in order:
        if b.name not in frozen:
            break
        held = sorted(p for p in hashes if p.startswith(rel(b) + "/"))
        ok = ok and sorted(folder_files(b)) == held and all(_same(p, hashes[p], sha) for p in held)
        if not ok:
            break
        out.append(b.name)
    return out


def droppable(m: Manifest, sha=None) -> set[str]:
    """The tests DSBP_FROZEN=1 leaves out: each one `freeze` saw pass and rebuild a frozen batch, and read no file
    but the frozen batches' files and the files `reads` holds, while its batch is unchanged and every file of
    `reads` that it read still has its SHA-256."""
    same = set(unchanged(m.hashes, sha))
    fresh = {p for p, digest in m.reads.items() if _same(p, digest, sha)}
    return {t for t, paths in m.drops.items() if t.split("/")[2] in same and set(paths) <= fresh}


def _quiet_env(cache: str) -> dict:
    """The environment of a traced run: Python's caches go to an empty folder of their own, so Python opens each
    module's source, which the trace then sees, never a cached copy in the tree."""
    env = {k: v for k, v in os.environ.items() if k not in ("DSBP_FROZEN", "PYTHONDONTWRITEBYTECODE")}
    env.update(PYTHONPYCACHEPREFIX=cache, PYTHONIOENCODING="utf-8")
    return env


def _trace(folder: str) -> None:
    """Runs one batch's build and prints every file under the top folder that it opened (Python's audit hook)."""
    seen = set()

    def hook(event, args):
        if event == "open" and args and isinstance(args[0], (str, bytes, os.PathLike)):
            p = Path(os.fsdecode(args[0]))
            if p.is_absolute() and p.is_file():
                try:
                    name = rel(p)
                except ValueError:
                    return
                if "__pycache__" not in name.split("/"):
                    seen.add(name)

    sys.addaudithook(hook)
    import importlib.util
    spec = importlib.util.spec_from_file_location("frozen_trace", HERE / folder / "build_candidate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.build()
    for p in sorted(seen):
        print(p)


def _trace_tests(folders: list[Path], cache: str) -> dict[str, dict]:
    """Runs every test of the given batches with trace_plugin.py; refuses when one fails."""
    import json
    import tempfile
    files = [rel(t) for b in folders for t in sorted(b.glob("test_*.py"))]
    with tempfile.TemporaryDirectory() as out:
        env = _quiet_env(cache)
        env.update(BATCH_TRACE_OUT=out, PYTHONPATH=os.pathsep.join([str(HERE), env.get("PYTHONPATH", "")]))
        try:
            import xdist  # noqa: F401
            workers = ["-n", "auto", "--dist", "loadfile"]
        except ImportError:
            workers = []
        done = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "trace_plugin",
                               *workers, "--rootdir", str(ROOT), "--confcutdir", str(ROOT), *files],
                              cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8")
        if done.returncode != 0:
            raise SystemExit("freeze refused: the frozen batches' tests do not pass\n" + done.stdout[-4000:])
        traced = {}
        for f in Path(out).glob("*.json"):
            traced.update(json.loads(f.read_text(encoding="utf-8")))
    return traced


def freeze() -> list[str]:
    """Writes frozen.sha256 for every batch but the newest; returns the frozen batches. Refuses, and writes nothing,
    when a frozen batch's test fails."""
    import tempfile
    order = chain()
    folders, last = order[:-1], order[-1]
    if not folders:
        raise SystemExit("there is no batch before the newest to freeze")
    below = [b for b in folders if b.name in chained_on(last) and (b / "build_candidate.py").is_file()]
    below = below or [folders[-1]]
    read = set()
    with tempfile.TemporaryDirectory() as cache:
        for b in below:
            done = subprocess.run([sys.executable, __file__, "_trace", b.name], cwd=ROOT, check=True,
                                  capture_output=True, text=True, encoding="utf-8", env=_quiet_env(cache))
            read |= {p for p in done.stdout.splitlines() if p and not p.startswith("ds_business_process/batches/")}
        traced = _trace_tests(folders, cache)
    names = sorted(set(read)) + [p for b in folders for p in sorted(folder_files(b))]
    frozen = set(names)
    reads, drops = set(), {}
    plans = {}
    for test, seen in sorted(traced.items()):
        path = test.split("::")[0]
        if not seen["passed"] or Path(path).parent.parent != Path("ds_business_process/batches") \
                or Path(path).parent.name == last.name:
            continue  # the newest batch's tests, the release-file comparison among them, always run
        if path not in plans:
            plans[path] = rebuilding(ROOT / path)
        fixtures, direct = plans[path]
        function = test.split("::")[-1].split("[")[0]
        if not (function in direct or fixtures & set(seen["fixtures"])):
            continue
        extra = sorted(set(seen["files"]) - frozen)
        if any(p.startswith("ds_business_process/batches/") and "/" in p[len("ds_business_process/batches/"):]
               for p in extra):
            continue  # it reads the newest batch's files, which are never frozen
        reads |= set(extra)
        drops[test] = extra
    lines = ["# The frozen batches' files and every other file their build reads, with SHA-256; then the other files",
             "# that a test which may be left out reads (read ...), and those tests (drop ...) (DSBP-DEC-0103).",
             "# Written by `python ds_business_process/batches/batch_suite.py freeze`; ds_business_process/batches/batch_suite.py",
             "# says how DSBP_FROZEN=1 reads it."]
    lines += [f"{sha256(p)}  {p}" for p in names]
    lines += [f"read {sha256(p)}  {p}" for p in sorted(reads)]
    lines += [f"drop\t{t}\t{' '.join(paths)}" for t, paths in sorted(drops.items())]
    MANIFEST.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return [b.name for b in folders]


# What pytest leaves out under DSBP_FROZEN=1 ----------------------------------------------------------------------------

def _calls_build(node: ast.AST) -> bool:
    """Detect calls to a build directly, through runpy, or in a subprocess."""
    for n in ast.walk(node):
        if isinstance(n, ast.Call):
            f = n.func
            name = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
            if name == "build":
                return True
            if (isinstance(f, ast.Subscript) and isinstance(f.slice, ast.Constant)
                    and f.slice.value == "build" and isinstance(f.value, ast.Call)
                    and ast.unparse(f.value.func) == "runpy.run_path"):
                return True
            if name in ("run", "check_call", "check_output", "Popen") and "build_candidate" in ast.unparse(n):
                return True
    return False


def rebuilding(test_file: Path) -> tuple[set[str], set[str]]:
    """(the fixtures, the tests) of a batch test file that rebuild a batch themselves. A test that asks for one of the
    fixtures, directly or through another fixture, rebuilds too."""
    tree = ast.parse(test_file.read_text(encoding="utf-8"))
    fixtures, direct = set(), set()
    for n in tree.body:
        if isinstance(n, ast.FunctionDef) and _calls_build(n):
            is_fixture = any("fixture" in ast.unparse(d) for d in n.decorator_list)
            (fixtures if is_fixture else direct).add(n.name)
    return fixtures, direct


def main(argv: list[str]) -> int:
    cmd = argv[1] if len(argv) > 1 else ""
    if cmd == "tests":
        sys.stdout.buffer.write("".join(f"{t}\n" for t in tests()).encode("utf-8"))
    elif cmd == "freeze":
        print("frozen:", " ".join(freeze()))
    elif cmd == "status":
        m = read_manifest()
        frozen, same = frozen_batches(m.hashes), unchanged(m.hashes)
        print("chain order:", " ".join(b.name for b in chain()))
        print("newest (never frozen):", newest())
        print("frozen:", " ".join(frozen) or "none")
        print("unchanged since frozen:", " ".join(same) or "none")
        print("rebuilt under DSBP_FROZEN=1:", " ".join(b.name for b in chain() if b.name not in same))
        print(f"tests left out under DSBP_FROZEN=1: {len(droppable(m))} of the {len(m.drops)} that may be")
    elif cmd == "_trace" and len(argv) == 3:
        _trace(argv[2])
    else:
        print("usage: batch_suite.py tests | freeze | status", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
