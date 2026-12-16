"""Skips each test that needed a file of the migration map, in a copy that lacks the map (validation/migration_map.py
says why, DSBP-DEC-0431 item 5).

Where the map exists, this file does nothing and every test runs as before. Where it is absent, a failed test is
reported as skipped with migration_map.REASON only on evidence that it needed a map file:

- the test, its fixtures or the import of its test module opened, listed or globbed a map file, or started a command
  with a map file among its arguments. Listing the folder itself (migration_map.files()) and reading the tracked
  receipt are not evidence;
- the error raised is a FileNotFoundError whose file or text names a missing map file (migration_map.mentioned()).
  The text of any other error, other OSErrors included, never counts;
- a command the test ran failed (subprocess.CalledProcessError), and a line of the command's output reports a missing
  file and names a missing map file. A command run without capturing its output leaves it in the test's captured
  stderr, which counts only in this case.

The text of the test's source, its assertion messages and its other captured output never count. A test module whose
import fails after it read a map file is skipped, not reported as a collection error. A test file may `import
migration_map`: this file loads it.

One trade-off is accepted (DSBP-DEC-0431 item 5): a test that read a map file and then failed for another reason is
skipped where the map is absent. A fixture shared by several tests carries that over: once its error is skipped, the
same error raised again for the fixture's other tests is skipped too. Where the map exists, all of them fail.
"""
from __future__ import annotations

import importlib.util
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location(
    "migration_map", Path(__file__).resolve().parent / "validation" / "migration_map.py")
migration_map = sys.modules.setdefault("migration_map", importlib.util.module_from_spec(_spec))
if migration_map.__spec__ is _spec:
    _spec.loader.exec_module(migration_map)

ABSENT = not migration_map.present()
_state = {"active": False, "touched": False}
_attributed: list[BaseException] = []  # a module fixture's error is raised again, as the same object, for each test
_skipped: list[str] = []
_skipped_modules: list[str] = []
_touched_modules: set[str] = set()  # test files whose import read a map file (a table loaded at module level)
_PATH_EVENTS = {"open", "os.scandir", "os.listdir", "glob.glob", "glob.glob/2"}


def _touches(value, pattern: bool = False) -> bool:
    """Whether a path names a map file. Only a glob (pattern=True) may name one by pattern; any other path counts only
    when its name is a map file's (NAMES lists its hash)."""
    try:
        text = os.fsdecode(value)
    except TypeError:
        return False
    if "migration" not in text or not migration_map.is_map_file(text):
        return False
    name = Path(os.path.realpath(text)).relative_to(migration_map.FOLDER).as_posix()
    return (pattern and any(mark in name for mark in "*?[")) or migration_map.is_known(name)


def _audit(event, args):
    if not _state["active"] or _state["touched"]:
        return
    if event in _PATH_EVENTS and args:
        _state["touched"] = _touches(args[0], pattern=event.startswith("glob.glob"))
    elif event == "subprocess.Popen" and len(args) > 1:  # a command handed a map file, as a checker's --map
        _state["touched"] = any(_touches(a) for a in _command_parts(args[1]))


def _command_parts(command) -> list:
    """A command's arguments. Windows reports a command as one string, so a string is split as Windows quotes it."""
    if isinstance(command, (list, tuple)):
        return [a for a in command if isinstance(a, (str, bytes, os.PathLike))]
    if isinstance(command, bytes):
        command = os.fsdecode(command)
    if not isinstance(command, str):
        return []
    try:
        return [part.strip('"') for part in shlex.split(command, posix=False)]
    except ValueError:  # an argument with a lone quote; the audit hook must never raise
        return [command]


def _tracked_glob(original):
    """Path.glob on a missing folder returns nothing without an audit event, so the call itself is noted: a glob in
    the map folder looks for map files."""
    def glob(self, pattern, *args, **kwargs):
        if _state["active"] and not _state["touched"]:
            _state["touched"] = _touches(Path(self) / pattern, pattern=True)
        return original(self, pattern, *args, **kwargs)
    return glob


if ABSENT:
    sys.addaudithook(_audit)
    Path.glob, Path.rglob = _tracked_glob(Path.glob), _tracked_glob(Path.rglob)


def _chain(error):
    seen = []
    while error is not None and not any(error is e for e in seen):
        seen.append(error)
        error = error.__cause__ or error.__context__
    return seen


def _text(value) -> str:
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    return value if isinstance(value, str) else ""


def _names_missing_map_file(error, sections) -> bool:
    """Whether a failure's error, not its test source or assertion, names a missing map file."""
    if error is None or isinstance(error, (AssertionError, pytest.fail.Exception)):
        return False
    chain = _chain(error)
    if any(isinstance(e, FileNotFoundError) and e.filename is not None and _touches(e.filename) for e in chain):
        return True
    # A FileNotFoundError may name the file only in its message, after an existence check the audit hook cannot see.
    if any(isinstance(e, FileNotFoundError) and _message_reports_missing_map_file(str(e)) for e in chain):
        return True
    failed = [e for e in chain if isinstance(e, subprocess.CalledProcessError)]
    output = [_text(stream) for e in failed for stream in (e.stdout, e.stderr)]
    # A command run without capturing its output leaves it in the test's captured stderr; only then does that count.
    if any(e.stdout is None and e.stderr is None for e in failed):
        output += [content for name, content in sections if "stderr" in name]
    return any(_reports_missing_map_file(text) for text in output)


# Phrases that report a missing file, not missing content: "IRI not found in <map file>" is not one.
_MISSING = ("No such file or directory", "cannot find the file")
_DOES_NOT_EXIST = re.compile(r"(\S+) does not exist")
_TRACEBACK = "FileNotFoundError:"


def _line_reports_missing_map_file(line: str) -> bool:
    """Whether one line reports a missing file and names a missing map file: a missing-file phrase on the line, or the
    map file's path directly before "does not exist"."""
    if any(mark in line for mark in _MISSING) and migration_map.mentioned(line):
        return True
    return any(migration_map.mentioned(path) for path in _DOES_NOT_EXIST.findall(line))


def _message_reports_missing_map_file(message: str) -> bool:
    """Whether a FileNotFoundError's message reports a missing map file, not content missing from one: a missing-file
    report, or a map path in a message that says nothing is "not found" or "does not exist"."""
    if any(_line_reports_missing_map_file(line) for line in message.splitlines()):
        return True
    return migration_map.mentioned(message) and "not found" not in message and "does not exist" not in message


def _reports_missing_map_file(text: str) -> bool:
    """Whether command output reports a missing map file. A traceback line "FileNotFoundError: <message>" is judged by
    its message, as the error itself would be."""
    for line in text.splitlines():
        if _TRACEBACK in line:
            if _message_reports_missing_map_file(line.split(_TRACEBACK, 1)[1].strip()):
                return True
        elif _line_reports_missing_map_file(line):
            return True
    return False


def _skip(report, path, line):
    report.outcome = "skipped"
    report.longrepr = (str(path), line, f"Skipped: {migration_map.REASON}")


@pytest.hookimpl(hookwrapper=True)
def pytest_make_collect_report(collector):
    _state.update(active=ABSENT, touched=False)
    try:
        report = (yield).get_result()
        # Only a failed import counts for the whole module: a module that read the map and imported anyway leaves
        # each of its tests to its own evidence.
        if _state["touched"] and isinstance(collector, pytest.Module) and report.failed:
            _touched_modules.add(str(collector.path))
            _skip(report, collector.path, 1)
    finally:
        _state["active"] = False


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_protocol(item, nextitem):
    _state.update(active=ABSENT, touched=False)
    try:
        yield
    finally:
        _state["active"] = False


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    report = (yield).get_result()
    if not ABSENT or not report.failed:
        return
    error = call.excinfo.value if call.excinfo else None
    known = any(error is seen for seen in _attributed)
    evidence = (_state["touched"] or known or str(item.path) in _touched_modules
                or _names_missing_map_file(error, report.sections))
    if not evidence:
        return
    if error is not None and not known:
        _attributed.append(error)
    path, line, _ = item.reportinfo()
    _skip(report, path, (line or 0) + 1)


def _for_the_map(report) -> bool:
    return report.skipped and isinstance(report.longrepr, tuple) and migration_map.REASON in report.longrepr[2]


def pytest_runtest_logreport(report):
    if _for_the_map(report):
        _skipped.append(report.nodeid)


def pytest_collectreport(report):
    if _for_the_map(report) and report.nodeid not in _skipped_modules:
        _skipped_modules.append(report.nodeid)


def pytest_terminal_summary(terminalreporter):
    if ABSENT:
        counts = [f"{len(_skipped)} tests"] if _skipped else []
        counts += [f"{len(_skipped_modules)} test modules"] if _skipped_modules else []
        if counts:
            terminalreporter.write_line(
                f"{' and '.join(counts)} skipped because this copy lacks the migration map "
                f"({migration_map.RELATIVE}/, kept locally and git-ignored). They run where the folder exists.")
