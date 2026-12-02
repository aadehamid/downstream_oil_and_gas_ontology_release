"""Tests for scripts/hooks/pre-push: it runs the release's check before a push that sends commits, passes the
check's exit code through, and runs nothing for a push that only deletes remote branches. Each test builds a
throwaway Git repository whose scripts/check.sh is a stand-in that records that it ran."""
import os
import shutil
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from kpi_store.setup_check import find_bash  # noqa: E402  (Git Bash on Windows, not the Linux subsystem's launcher)

BASH = find_bash()
HOOK = os.path.join(HERE, "hooks", "pre-push")
ZEROS = "0" * 40
# A pre-push hook may run with GIT_DIR set; a test repository must not inherit it.
CLEAN_ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


@pytest.fixture
def repo(tmp_path):
    if shutil.which("git") is None or BASH is None:
        pytest.skip("needs git and bash")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True, env=CLEAN_ENV)
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "check.sh").write_text('echo ran > "$(dirname "$0")/ran.txt"\nexit "${STAND_IN_EXIT:-0}"\n',
                                                  encoding="utf-8", newline="\n")
    return tmp_path


def push(repo, lines, code=0, cwd=None):
    env = dict(CLEAN_ENV, STAND_IN_EXIT=str(code))
    return subprocess.run([str(BASH), HOOK, "origin", "https://example.invalid/r.git"], input=lines, text=True,
                          capture_output=True, cwd=cwd or repo, env=env)


def test_a_push_with_commits_runs_the_check_and_keeps_its_exit_code(repo):
    line = f"refs/heads/topic {'a' * 40} refs/heads/topic {ZEROS}\n"
    assert push(repo, line).returncode == 0
    assert (repo / "scripts" / "ran.txt").exists()
    (repo / "scripts" / "ran.txt").unlink()
    assert push(repo, line, code=2, cwd=repo / "scripts").returncode == 2   # from a subfolder, exit code kept
    assert (repo / "scripts" / "ran.txt").exists()


def test_a_line_that_only_looks_like_a_delete_runs_the_check(repo):
    # A commit expression with a space can put zeros in the second field; only "(delete)" marks a delete.
    line = f"HEAD^{{/fix 0000 bug}} {'a' * 40} refs/heads/topic {ZEROS}\n"
    assert push(repo, line, code=2).returncode == 2
    assert (repo / "scripts" / "ran.txt").exists()


def test_no_lines_runs_the_check_as_git_hook_run_does(repo):
    assert push(repo, "", code=1).returncode == 1
    assert (repo / "scripts" / "ran.txt").exists()


def test_a_push_that_only_deletes_branches_runs_no_check(repo):
    lines = f"(delete) {ZEROS} refs/heads/old-1 {'b' * 40}\n(delete) {ZEROS} refs/heads/old-2 {'c' * 40}\n"
    result = push(repo, lines, code=1)
    assert result.returncode == 0 and "only deletes remote branches" in result.stdout
    assert not (repo / "scripts" / "ran.txt").exists()


def test_a_push_that_deletes_one_branch_and_sends_another_runs_the_check(repo):
    lines = f"(delete) {ZEROS} refs/heads/old {'b' * 40}\nrefs/heads/new {'d' * 40} refs/heads/new {ZEROS}\n"
    assert push(repo, lines, code=2).returncode == 2
    assert (repo / "scripts" / "ran.txt").exists()


def _commit(repo, name):
    env = dict(CLEAN_ENV, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid", GIT_COMMITTER_NAME="t",
               GIT_COMMITTER_EMAIL="t@example.invalid")
    path = repo / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(name + "\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True, env=env)
    subprocess.run(["git", "commit", "-q", "-m", name], cwd=repo, check=True, env=env)
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, check=True, env=env, capture_output=True,
                          text=True).stdout.strip()


@pytest.mark.parametrize("name, ran", [("ds_business_process/batches/B9-x/a.csv", "dsbp.txt"),
                                       ("kpi_store/a.py", "ran.txt")])
def test_a_push_of_ds_business_process_changes_only_runs_the_scoped_check(repo, name, ran):
    """DSBP-DEC-0103: scripts/lane.sh picks the lane from the remote's commit to the pushed one."""
    shutil.copy(os.path.join(HERE, "lane.sh"), repo / "scripts" / "lane.sh")
    (repo / "scripts" / "check-dsbp.sh").write_text('echo ran > "$(dirname "$0")/dsbp.txt"\n', encoding="utf-8",
                                                     newline="\n")
    base = _commit(repo, "README.md")
    head = _commit(repo, name)
    assert push(repo, f"refs/heads/topic {head} refs/heads/topic {base}\n").returncode == 0
    assert sorted(p.name for p in (repo / "scripts").glob("*.txt")) == [ran]


@pytest.mark.parametrize("end", ["\r\n", "\r\r\n"])   # the second as Python's text mode on Windows writes the first
def test_a_line_that_ends_in_cr_lf_still_takes_the_scoped_check(repo, end):
    """On Windows a program's text output ends its lines in "\r\n"; the hook read the "\r" into the remote's commit,
    lane.sh then could not list the change, and the push took the full check."""
    shutil.copy(os.path.join(HERE, "lane.sh"), repo / "scripts" / "lane.sh")
    (repo / "scripts" / "check-dsbp.sh").write_text('echo ran > "$(dirname "$0")/dsbp.txt"\n', encoding="utf-8",
                                                     newline="\n")
    base = _commit(repo, "README.md")
    head = _commit(repo, "ds_business_process/batches/B9-x/a.csv")
    assert push(repo, f"refs/heads/topic {head} refs/heads/topic {base}{end}").returncode == 0
    assert sorted(p.name for p in (repo / "scripts").glob("*.txt")) == ["dsbp.txt"]
