"""Under DSBP_FROZEN=1 (the fast lane, scripts/check-dsbp.sh), leaves out the tests of each frozen batch that rebuild
it, while every file its build reads is unchanged. batch_suite.py says how (DSBP-DEC-0103). Without the variable this file
changes nothing."""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import batch_suite as suite  # noqa: E402

_LEFT_OUT: list[str] = []


def pytest_collection_modifyitems(config, items):
    if os.environ.get("DSBP_FROZEN") != "1":
        return
    same = set(suite.unchanged(suite.read_manifest()))
    if not same:
        return
    keep, drop, plan = [], [], {}
    for item in items:
        path = Path(str(item.fspath)).resolve()
        folder = path.parent.name if path.parent.parent == suite.HERE else ""
        if folder not in same:
            keep.append(item)
            continue
        if path not in plan:
            plan[path] = suite.rebuilding(path)
        fixtures, direct = plan[path]
        name = getattr(item, "originalname", None) or item.name
        rebuilds = name in direct or bool(fixtures & set(getattr(item, "fixturenames", ())))
        (drop if rebuilds else keep).append(item)
    if drop:
        config.hook.pytest_deselected(items=drop)
        items[:] = keep
        _LEFT_OUT[:] = [f"{len(drop)} tests of {len(same)} frozen batches left out: their inputs match "
                        f"ds_business_process/batches/frozen.sha256 (DSBP_FROZEN=1, DSBP-DEC-0103). "
                        f"The full check rebuilds them."]


def pytest_terminal_summary(terminalreporter):
    for line in _LEFT_OUT:
        terminalreporter.write_line(line)
