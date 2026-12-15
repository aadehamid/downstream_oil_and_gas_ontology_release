"""Skips each test that needs the migration map, in a copy that lacks it (validation/migration_map.py says why).

Where ds_business_process/migration/ exists, this file does nothing and every test runs as before. Where it is absent,
a test that fails is reported as skipped with migration_map.REASON instead of failed when it, its fixtures or the
import of its test module opened, listed or globbed a path in that folder, or started a command naming it, or when its
failure or captured output names the folder (a builder run in a subprocess that could not read a map file). A test
that does not touch the map runs and fails as before. A test file may `import migration_map`: this file loads it.
"""
from __future__ import annotations

import importlib.util
import os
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
_touched_modules: set[str] = set()  # test files whose import read the map (a table loaded at module level)
_PATH_EVENTS = {"open", "os.scandir", "os.listdir", "glob.glob", "glob.glob/2"}


def _touches(value) -> bool:
    try:
        text = os.fsdecode(value)
    except TypeError:
        return False
    return "migration" in text and migration_map.inside(text)


def _audit(event, args):
    if not _state["active"] or _state["touched"]:
        return
    if event in _PATH_EVENTS and args:
        _state["touched"] = _touches(args[0])
    elif event == "subprocess.Popen" and len(args) > 1:
        command = args[1] if isinstance(args[1], (list, tuple)) else [args[1]]
        _state["touched"] = any(isinstance(a, (str, bytes, os.PathLike)) and (
            _touches(a) or migration_map.mentioned(os.fsdecode(a))) for a in command)


def _tracked_glob(original):
    """Path.glob on a missing folder returns nothing without an audit event, so the call itself is noted."""
    def glob(self, *args, **kwargs):
        if _state["active"] and not _state["touched"]:
            _state["touched"] = _touches(self)
        return original(self, *args, **kwargs)
    return glob


if ABSENT:
    sys.addaudithook(_audit)
    Path.glob, Path.rglob = _tracked_glob(Path.glob), _tracked_glob(Path.rglob)


def _error_text(error) -> str:
    """An error's text, its captured output (a failed command keeps the builder's stderr) and its causes."""
    parts, seen = [], set()
    while error is not None and id(error) not in seen:
        seen.add(id(error))
        parts.append(str(error))
        for name in ("stdout", "stderr"):
            value = getattr(error, name, None)
            if isinstance(value, (str, bytes)):
                parts.append(value.decode("utf-8", "replace") if isinstance(value, bytes) else value)
        error = error.__cause__ or error.__context__
    return "\n".join(parts)


@pytest.hookimpl(hookwrapper=True)
def pytest_make_collect_report(collector):
    _state.update(active=ABSENT, touched=False)
    try:
        yield
    finally:
        if _state["touched"] and isinstance(collector, pytest.Module):
            _touched_modules.add(str(collector.path))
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
    text = "\n".join([str(report.longrepr), _error_text(error), *(content for _, content in report.sections)])
    if not (_state["touched"] or known or str(item.path) in _touched_modules or migration_map.mentioned(text)):
        return
    if error is not None and not known:
        _attributed.append(error)
    path, line, _ = item.reportinfo()
    report.outcome = "skipped"
    report.longrepr = (str(path), (line or 0) + 1, f"Skipped: {migration_map.REASON}")


def pytest_runtest_logreport(report):
    if report.skipped and isinstance(report.longrepr, tuple) and migration_map.REASON in report.longrepr[2]:
        _skipped.append(report.nodeid)


def pytest_terminal_summary(terminalreporter):
    if ABSENT:
        terminalreporter.write_line(
            f"{len(_skipped)} tests skipped because this copy lacks the migration map "
            f"({migration_map.RELATIVE}/, kept locally and git-ignored). They run where the folder exists.")
