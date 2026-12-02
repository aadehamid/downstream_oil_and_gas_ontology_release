"""A pytest plugin that `batch_suite.py freeze` loads (`-p trace_plugin`) to record, for each test, every file of the
tree that the test and its fixtures open (DSBP-DEC-0103). A fixture's files count for every test that uses it, also
when an earlier test set it up. A path under the tree that a test passes to a new process counts too, with the other
Python files beside a script it starts, since the audit hook cannot see inside that process. Each process writes one
JSON file to the folder that BATCH_TRACE_OUT names: {test ID: {"files": [...], "passed": bool}}.

Its limits: it records only while a test or a fixture runs, so a file a test module reads when it is imported or
collected (for a parametrize list, say) is not counted for its tests; and it records files opened, not folders
listed, so a test that walks a folder is not tied to the files it would find there. No test that frozen.sha256 lists
depends on either today (round 2 of the pipeline review checked each one). A later test that does could be left out
when it should run: give such a test no rebuilding fixture, or read the file inside a fixture."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
_bucket: set[str] | None = None
_fixture_files: dict[int, set[str]] = {}
_tests: dict[str, dict] = {}


def _add(raw) -> None:
    if _bucket is None or not isinstance(raw, (str, bytes, os.PathLike)):
        return
    try:
        p = Path(os.fsdecode(raw))
        if not p.is_absolute() or not p.is_file():
            return
        name = p.resolve().relative_to(ROOT).as_posix()
    except (ValueError, OSError):
        return
    if "__pycache__" not in name.split("/"):
        _bucket.add(name)


def _hook(event, args):
    if _bucket is None:
        return
    if event == "open" and args:
        _add(args[0])
    elif event == "subprocess.Popen" and len(args) > 1:
        argv = args[1] if isinstance(args[1], (list, tuple)) else [args[1]]
        for a in argv:
            _add(a)
            if isinstance(a, (str, os.PathLike)) and os.fspath(a).endswith(".py") and Path(a).is_file():
                for sibling in Path(a).resolve().parent.glob("*.py"):
                    _add(sibling)


sys.addaudithook(_hook)


@pytest.hookimpl(hookwrapper=True)
def pytest_fixture_setup(fixturedef, request):
    global _bucket
    before = _bucket
    _bucket = _fixture_files.setdefault(id(fixturedef), set())
    try:
        yield
    finally:
        _bucket = before


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_call(item):
    global _bucket
    _bucket = set()
    try:
        yield
    finally:
        files, _bucket = _bucket, None
        for defs in item._fixtureinfo.name2fixturedefs.values():
            for fixturedef in defs:
                files |= _fixture_files.get(id(fixturedef), set())
        _tests[item.nodeid] = {"files": sorted(files), "fixtures": sorted(item.fixturenames), "passed": True}


def pytest_runtest_logreport(report):
    if report.nodeid in _tests and report.failed:
        _tests[report.nodeid]["passed"] = False
    if report.when == "call" and report.nodeid in _tests and report.outcome != "passed":
        _tests[report.nodeid]["passed"] = False


def pytest_sessionfinish(session):
    out = os.environ.get("BATCH_TRACE_OUT")
    if out:
        name = os.environ.get("PYTEST_XDIST_WORKER", "main")
        Path(out, f"{name}.json").write_text(json.dumps(_tests), encoding="utf-8")
