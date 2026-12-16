"""Tests for scripts/lane.sh, which picks the lane of a change (DSBP-DEC-0103): the fast lane only when every file
the change touches is under ds_business_process/ and none is the frozen batches' machinery."""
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
LANE = os.path.join(HERE, "lane.sh")
ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
ENV.update(GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid", GIT_COMMITTER_NAME="t",
           GIT_COMMITTER_EMAIL="t@example.invalid")


def git(repo, *args):
    return subprocess.run(["git", "-c", "core.quotePath=true", *args], cwd=repo, env=ENV, check=True,
                          capture_output=True, text=True, encoding="utf-8").stdout.strip()


@pytest.fixture
def repo(tmp_path):
    if shutil.which("git") is None or BASH is None:
        pytest.skip("needs git and bash")
    git(tmp_path, "init", "-q")
    for name in ("README.md", "ds_business_process/README.md", "ds_business_process/batches/B3-x/a.csv",
                 "ds_business_process/batches/frozen.sha256", "ds_business_process/batches/batch_suite.py"):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("one\n", encoding="utf-8")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-q", "-m", "base")
    return tmp_path


def lane(repo, change=None, base=None):
    start = git(repo, "rev-parse", "HEAD")
    if change:
        change(repo)
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "--allow-empty", "-m", "change")
    head = git(repo, "rev-parse", "HEAD")
    done = subprocess.run([str(BASH), LANE, base or start, head], cwd=repo, env=ENV, capture_output=True, text=True,
                          encoding="utf-8")
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


def write(name, text="two\n"):
    def change(repo):
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return change


def delete(name):
    return lambda repo: (repo / name).unlink()


def test_an_edit_inside_takes_the_fast_lane(repo):
    assert lane(repo, write("ds_business_process/README.md")) == "dsbp"


def test_a_new_batch_file_takes_the_fast_lane(repo):
    assert lane(repo, write("ds_business_process/batches/B4-y/test_b4.py")) == "dsbp"


def test_a_delete_inside_takes_the_fast_lane(repo):
    assert lane(repo, delete("ds_business_process/batches/B3-x/a.csv")) == "dsbp"


def test_a_rename_from_outside_takes_the_full_lane(repo):
    assert lane(repo, lambda r: (r / "README.md").rename(r / "ds_business_process" / "moved.md")) == "full"


def test_a_delete_outside_takes_the_full_lane(repo):
    assert lane(repo, delete("README.md")) == "full"


def test_a_look_alike_folder_takes_the_full_lane(repo):
    assert lane(repo, write("ds_business_process_x/README.md")) == "full"


def test_a_name_git_quotes_takes_the_full_lane(repo):
    assert lane(repo, write("ds_business_process/café.md")) == "full"


def test_no_file_takes_the_full_lane(repo):
    assert lane(repo, lambda r: None) == "full"


def test_an_unknown_base_takes_the_full_lane(repo):
    assert lane(repo, write("ds_business_process/README.md"), base="0" * 40) == "full"


@pytest.mark.parametrize("name", ["ds_business_process/batches/frozen.sha256",
                                  "ds_business_process/batches/batch_suite.py",
                                  "ds_business_process/batches/conftest.py"])
def test_the_frozen_batches_machinery_takes_the_full_lane(repo, name):
    assert lane(repo, write(name)) == "full"


@pytest.mark.parametrize("name", ["ds_business_process/conftest.py", "ds_business_process/pytest.ini",
                                  "ds_business_process/pyproject.toml", "ds_business_process/setup.cfg",
                                  "ds_business_process/tox.ini", "ds_business_process/batches/B4-y/conftest.py"])
def test_a_pytest_setting_under_ds_business_process_takes_the_full_lane(repo, name):
    assert lane(repo, write(name)) == "full"


def test_the_lane_does_not_depend_on_the_user_s_quote_path_setting(repo, tmp_path_factory):
    """With core.quotePath=false in the user's own settings, Git would print a non-ASCII name as it is."""
    home = tmp_path_factory.mktemp("home")  # outside the repository, so its .gitconfig is not committed
    (home / ".gitconfig").write_text("[core]\n\tquotePath = false\n", encoding="utf-8")
    old = dict(ENV)
    ENV.update(HOME=str(home), XDG_CONFIG_HOME=str(home))
    try:
        assert lane(repo, write("ds_business_process/caf\u00e9.md")) == "full"
    finally:
        ENV.clear()
        ENV.update(old)


# The workflow's scope job runs lane.sh as it stands on the base branch, never the pull request's own: a pull request
# that changed lane.sh to print "dsbp" would otherwise pick the fast lane for itself.

def _scope_step():
    import yaml
    with open(os.path.join(ROOT, ".github", "workflows", "check.yml"), encoding="utf-8") as f:
        steps = yaml.safe_load(f)["jobs"]["scope"]["steps"]
    return next(step["run"] for step in steps if step.get("id") == "lane")


def scope_lane(repo, change, tmp_path):
    base = git(repo, "rev-parse", "HEAD")
    change(repo)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "change")
    head = git(repo, "rev-parse", "HEAD")
    out = tmp_path / "github_output"
    out.write_text("", encoding="utf-8")
    env = dict(ENV, EVENT="pull_request", BASE=base, HEAD=head, GITHUB_OUTPUT=str(out))
    # GitHub runs a step with bash --noprofile --norc -eo pipefail {0}.
    done = subprocess.run([str(BASH), "--noprofile", "--norc", "-eo", "pipefail", "-c", _scope_step()], cwd=repo,
                          env=env, capture_output=True, text=True,
                          encoding="utf-8")
    assert done.returncode == 0, done.stderr
    return out.read_text(encoding="utf-8").strip()


@pytest.fixture
def ci_repo(repo):
    """The repo with this lane.sh on its base branch, as a pull request's base holds it."""
    (repo / "scripts").mkdir()
    shutil.copyfile(LANE, repo / "scripts" / "lane.sh")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "lane.sh")
    return repo


def _suite(repo, body):
    """Puts a batch_suite.py on the base branch whose status runs body, as the pull request's checkout holds it."""
    write("ds_business_process/batches/batch_suite.py", body)(repo)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "batch_suite.py")


def _status(left_out):
    return f"print('tests left out under DSBP_FROZEN=1: {left_out} of the 3 that may be')\n"


def test_the_scope_job_picks_the_fast_lane_while_a_frozen_test_can_be_left_out(ci_repo, tmp_path):
    _suite(ci_repo, _status(2))
    assert scope_lane(ci_repo, write("ds_business_process/README.md"), tmp_path) == "lane=dsbp"


@pytest.mark.parametrize("body", [_status(0), "raise SystemExit(1)\n", None],
                         ids=["none-left-out", "status-fails", "no-batch-suite"])
def test_the_scope_job_picks_the_full_lane_unless_status_shows_a_test_left_out(ci_repo, tmp_path, body):
    if body is None:
        (ci_repo / "ds_business_process/batches/batch_suite.py").unlink(missing_ok=True)
        git(ci_repo, "add", "-A")
        git(ci_repo, "commit", "-q", "--allow-empty", "-m", "no batch_suite.py")
    else:
        _suite(ci_repo, body)
    assert scope_lane(ci_repo, write("ds_business_process/README.md"), tmp_path) == "lane=full"


def test_the_scope_job_picks_the_full_lane_for_any_other_change(ci_repo, tmp_path):
    assert scope_lane(ci_repo, write("README.md"), tmp_path) == "lane=full"


def test_a_pull_request_cannot_pick_the_fast_lane_with_its_own_lane_sh(ci_repo, tmp_path):
    def change(repo):
        write("scripts/lane.sh", "echo dsbp\n")(repo)
        write("ds_business_process/README.md")(repo)
        write("src/other.py")(repo)
    assert scope_lane(ci_repo, change, tmp_path) == "lane=full"


def test_with_no_lane_sh_on_the_base_the_scope_job_picks_the_full_lane(repo, tmp_path):
    def change(r):
        write("scripts/lane.sh", "echo dsbp\n")(r)
        write("ds_business_process/README.md")(r)
    assert scope_lane(repo, change, tmp_path) == "lane=full"
