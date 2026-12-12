"""Under DSBP_FROZEN=1 (the fast lane, scripts/check-dsbp.sh), leaves out each test that `frozen.sha256` lists as one
that may be left out, while every file it and its fixtures read is unchanged. batch_suite.py says how
(DSBP-DEC-0103). Also provides a fixture for tests that require symbolic links."""
from __future__ import annotations

import errno
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import batch_suite as suite  # noqa: E402

_LEFT_OUT: list[str] = []


@pytest.fixture
def make_symlink():
    """Skip only tests that require a link unavailable to the current account."""
    def create(link, target, *, target_is_directory=False):
        try:
            link.symlink_to(target, target_is_directory=target_is_directory)
        except NotImplementedError:
            pytest.skip("Symbolic links are unavailable on this host.")
        except OSError as error:
            simulated = error.errno == errno.EINVAL and os.environ.get("KPI_CHECK_NO_LINKS") == "1"
            denied = getattr(error, "winerror", None) == 1314
            unavailable = error.errno in {errno.EACCES, errno.EPERM, errno.ENOSYS, errno.ENOTSUP}
            if not (simulated or denied or unavailable):
                raise
            pytest.skip("Symbolic links are unavailable on this host.")

    return create


def pytest_collection_modifyitems(config, items):
    if os.environ.get("DSBP_FROZEN") != "1":
        return
    drop_ids = suite.droppable(suite.read_manifest())
    keep, drop = [], []
    for item in items:
        (drop if item.nodeid in drop_ids else keep).append(item)
    if drop:
        config.hook.pytest_deselected(items=drop)
        items[:] = keep
        _LEFT_OUT.append(f"{len(drop)} tests left out")


def pytest_terminal_summary(terminalreporter):
    """Says what DSBP_FROZEN=1 left out. Under pytest-xdist the workers collect, so the count is not known here."""
    if os.environ.get("DSBP_FROZEN") != "1":
        return
    m = suite.read_manifest()
    frozen, same = suite.frozen_batches(m.hashes), suite.unchanged(m.hashes)
    terminalreporter.write_line(
        f"DSBP_FROZEN=1 (DSBP-DEC-0103): {len(same)} of {len(frozen)} frozen batches match "
        f"ds_business_process/batches/frozen.sha256. A test of theirs is left out only when frozen.sha256 lists it and "
        f"every file it read is unchanged; the full check runs every test. " + "".join(f"{x}. " for x in _LEFT_OUT))
    changed = [b for b in frozen if b not in same]
    if changed:
        terminalreporter.write_line(
            f"Rebuilt because a file they read changed since frozen.sha256: {' '.join(changed)}. Run "
            "`python ds_business_process/batches/batch_suite.py freeze` once the full check passes.")
