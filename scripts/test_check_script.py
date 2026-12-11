"""Tests for scripts/check.sh itself: it clears inherited GIT_* variables before any check runs, so a test
that builds a temporary repository cannot reach this one from the pre-push hook (the earlier change incident)."""
import os
import shutil
import subprocess

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
CHECK = os.path.join(HERE, "check.sh")
# The bash on PATH. On Windows a program started by the bare name "bash" is looked for in the system folder first,
# and the bash.exe there starts the Linux subsystem, not Git Bash.
BASH = shutil.which("bash") or "bash"


def _lines():
    with open(CHECK, encoding="utf-8") as f:
        return f.read().split("\n")


def _guard():
    return next(line for line in _lines() if "compgen -e" in line and "GIT_" in line)


def test_the_guard_clears_every_git_variable():
    env = dict(os.environ, GIT_DIR="/nonexistent", GIT_WORK_TREE="/nonexistent", GIT_INDEX_FILE="/nonexistent/i",
               GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="core.bare", GIT_CONFIG_VALUE_0="true")
    script = "set -euo pipefail\n" + _guard() + "\nenv | grep -c '^GIT_' || true\n"
    out = subprocess.run([BASH, "-c", script], env=env, capture_output=True, text=True, check=True, encoding="utf-8").stdout
    assert out.strip() == "0"


def test_the_guard_runs_before_the_first_check():
    lines = _lines()
    guard = lines.index(_guard())
    first = next(i for i, line in enumerate(lines) if line.startswith('before="$(snapshot)"'))
    assert guard < first


# Plan 2 (codebase architecture, 2026-10-30): check.sh lists its module verifies and test files by hand, and
# nothing stopped a new module or test file from being left out. These tests make the lists complete.

def _modules():
    """The module names build_module.py's MODULES table declares, read without importing it."""
    import ast
    path = os.path.join(HERE, "..", "business_architecture", "ontology", "release", "build_module.py")
    tree = ast.parse(open(path, encoding="utf-8").read())
    table = next(n.value for n in tree.body if isinstance(n, ast.Assign) and any(
        isinstance(t, ast.Name) and t.id == "MODULES" for t in n.targets))
    return [k.value for k in table.keys]


def _commands():
    """check.sh's executable text: every comment dropped, whole-line or after a command (a # that starts a word, as
    after a space or a control operator such as ;, &, | or a bracket; no command in check.sh quotes one), and $step4
    written out, so every path reads in full."""
    import re
    code = [re.sub(r"(^|[\s;&|()<>])#.*$", r"\1", line) for line in _lines()]
    return "\n".join(code).replace("$step4", "business_architecture/ontology/step4")


def test_every_module_release_is_verified():
    text = _commands()
    missing = [m for m in _modules() if f"build_module.py {m} --verify" not in text]
    assert _modules() and not missing, missing


def test_every_tracked_test_file_is_run():
    root = os.path.join(HERE, "..")
    if os.path.exists(os.path.join(root, ".git")):  # a folder, or a file in a worktree
        files = subprocess.run(["git", "ls-files", "*test_*.py"], cwd=root, capture_output=True, text=True,
                               check=True, encoding="utf-8").stdout.split()
    else:  # a tree without Git: every test file in it
        files = sorted(os.path.relpath(os.path.join(r, f), root).replace(os.sep, "/") for r, ds, fs in os.walk(root) for f in fs
                       if f.startswith("test_") and f.endswith(".py") and "__pycache__" not in r and ".venv" not in r)
    # The skills' tests (skills/<name>/scripts/) run by module name in the script's own section, not by path.
    files = [f for f in files if not f.startswith("skills/")]
    text = _commands()
    # A batch's test runs from ds_business_process/batches/batch_suite.py's list, which check.sh reads (DSBP-DEC-0103).
    assert "ds_business_process/batches/batch_suite.py tests" in text and '"${BATCH_TESTS[@]}"' in text
    listed = set(_batch_tests())
    missing = [f for f in files if f not in text and f not in listed]  # by its full path, in a command, not in a comment
    assert files and not missing, missing


def _batch_tests():
    import sys
    out = subprocess.run([sys.executable, os.path.join(HERE, "..", "ds_business_process", "batches", "batch_suite.py"),
                          "tests"], capture_output=True, check=True)
    return out.stdout.decode("utf-8").split()


def test_every_batch_folder_s_test_is_listed_in_batch_order():
    """A new batch adds its test in its own folder and changes no file outside ds_business_process/ (DSBP-DEC-0103)."""
    import re
    tests = _batch_tests()
    numbers = [int(re.match(r"ds_business_process/batches/B(\d+)-", t).group(1)) for t in tests]
    assert tests and numbers == sorted(numbers)
    assert tests[0] == "ds_business_process/batches/B3-structure/test_check_expected.py"


# CI runs check.sh in parts (DSBP-DEC-0103): --no-suite, and the suite in --suite-shard parts. CHECK_DRY_RUN=1 makes
# the script print each command it would start, so these tests compare the parts with the whole without running them.

def _dry(*args):
    env = dict(os.environ, CHECK_DRY_RUN="1", CHECK_DSBP_WORKERS="")
    done = subprocess.run([BASH, CHECK, *args], env=env, capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr
    return [line for line in done.stderr.splitlines() if line.startswith("DRY ")]


def _is_suite(line):
    """The command that runs SUITE, or a part of it: a parallel pytest run of whole files outside ds_business_process/."""
    command = line.split(" :: ", 1)[1]
    return "--dist load" in command and "::" not in command and "ds_business_process/" not in command


def _serial(line, *, workers=None):
    """A command without the DS Business Process pytest-xdist options."""
    workers = workers or os.environ.get("CHECK_WORKERS") or "auto"
    for words in (" --with pytest-xdist==3.8.0", f" -n {workers} --maxprocesses=8 --dist load"):
        line = line.replace(words, "")
    return line


def _suite_files(line):
    return [w for w in line.split("--dist load", 1)[1].split() if w.endswith(".py")]


def _workflow_shards():
    """(the shard numbers of the workflow's matrix, the N its command gives): the full lane's parts."""
    import re
    import yaml
    path = os.path.join(HERE, "..", ".github", "workflows", "check.yml")
    with open(path, encoding="utf-8") as f:
        jobs = yaml.safe_load(f)["jobs"]
    job = next(j for j in jobs.values() if "shard" in j.get("strategy", {}).get("matrix", {}))
    commands = " ".join(step.get("run", "") for step in job["steps"])
    total = re.search(r"--suite-shard \"?\$\{\{ matrix\.shard \}\}/(\d+)", commands)
    assert total, commands
    return job["strategy"]["matrix"]["shard"], int(total.group(1))


def test_the_parts_of_ci_run_every_command_of_the_whole_script_once():
    whole = _dry()
    suite = [line for line in whole if _is_suite(line)]
    assert len(suite) == 1
    assert _dry("--no-suite") == [line for line in whole if not _is_suite(line)]
    shards, total = _workflow_shards()
    assert shards == list(range(1, total + 1)) and 4 <= total <= 6
    parts = []
    for k in shards:
        lines = _dry("--suite-shard", f"{k}/{total}")
        assert len(lines) == 1 and _is_suite(lines[0])
        assert lines[0].split("--dist load")[0] == suite[0].split("--dist load")[0]
        parts.append(_suite_files(lines[0]))
    every = _suite_files(suite[0])
    flat = [f for part in parts for f in part]
    assert all(parts) and sorted(flat) == sorted(every) and len(set(flat)) == len(every)


def test_restricted_windows_parts_cover_the_full_check_once():
    import re
    import yaml

    path = os.path.join(HERE, "..", ".github", "workflows", "check.yml")
    with open(path, encoding="utf-8") as file:
        job = yaml.safe_load(file)["jobs"]["check-plain-account"]
    matrix = job["strategy"]["matrix"]["part"]
    assert "== 'dsbp' && '[0]'" in matrix
    parts = [int(part) for part in re.search(r"'\[([0-9,]+)\]'\s*\)\s*}", matrix)[1].split(",")]
    run = next(step["run"] for step in job["steps"] if step.get("name") == "run this part of the check")
    total = int(re.search(r'--dsbp-shard "\$PART/(\d+)"', run)[1])
    assert parts == list(range(total + 1))
    assert 'command=(scripts/check.sh --without-dsbp-tests)' in run

    whole = _dry()
    remaining = _dry("--without-dsbp-tests")
    removed = [line for line in whole if line not in remaining]
    assert len(removed) == 1
    command, files = removed[0].split(" ds_business_process/", 1)
    expected = ("ds_business_process/" + files).split()
    assert expected[0] == "ds_business_process/validation/test_dsbp_checks.py"
    assert remaining == [line for line in whole if line != removed[0]]

    selected = []
    for part in parts[1:]:
        lines = _dry("--dsbp-shard", f"{part}/{total}")
        assert len(lines) == 1 and lines[0].startswith(command + " ds_business_process/")
        selected.extend(lines[0][len(command):].split())
    assert sorted(selected) == sorted(expected)
    assert len(set(selected)) == len(expected)


@pytest.mark.parametrize("workers", [None, "4"])
def test_the_scoped_check_runs_the_ds_business_process_checks_as_the_whole_script_does(monkeypatch, workers):
    if workers is None:
        monkeypatch.delenv("CHECK_WORKERS", raising=False)
    else:
        monkeypatch.setenv("CHECK_WORKERS", workers)
    whole, scoped = _dry(), _dry("--dsbp")
    dsbp = [line for line in whole if "ds_business_process/" in line and "doc_snippets" not in line]
    # the tests (spread over the processors in the scoped check), the graph's summary and its check
    assert len(dsbp) == 3 and all(line in [_serial(x) for x in scoped] for line in dsbp)
    for words in ("epm_facts.py names", "build_docs_html.py --check", "doc_snippets.py links", "check_standalone.py"):
        line = next(x for x in whole if words in x and not _is_suite(x))
        assert line in scoped, words
    assert not any(_is_suite(x) or "--verify" in x for x in scoped)
    # the pinned check V1 on the real releases
    assert any("ONTOLOGY_PINNED_ONLY=1" in x and x.endswith("test_v1_passes_on_the_real_releases") for x in scoped)


# The tests of SUITE that read the real DS_Business_Process documents along with the rest of the tree. A change to
# ds_business_process/ only can make them fail, so the scoped check runs them (DSBP-DEC-0103).
DSBP_READERS = [
    "scripts/test_doc_snippets.py::test_every_markdown_document_of_the_tree_is_in_scope",
    "scripts/test_doc_snippets.py::test_the_hand_written_pages_of_the_tree_are_in_scope_and_the_generated_ones_are_not",
    "scripts/test_doc_snippets.py::test_every_block_of_the_tree_has_a_valid_tag",
    "scripts/test_doc_snippets.py::test_every_block_that_no_test_runs_is_in_the_table_and_the_table_names_no_other",
    "scripts/test_doc_snippets.py::test_this_tree_s_documents_hold_no_broken_link",
    "scripts/test_docs_html.py",
    "scripts/test_check_standalone.py",
    "business_architecture/ontology/kpi/test_measures.py::Privacy::test_no_person_name_from_the_measure_list_is_in_the_repo",
]


def test_the_scoped_check_runs_the_suite_tests_that_read_the_ds_business_process_documents():
    whole, scoped = _dry(), _dry("--dsbp")
    every = _suite_files(next(x for x in whole if _is_suite(x)))
    line = next(x for x in scoped if "scripts/test_check_script.py" in x)
    assert line.split()[-len(DSBP_READERS):] == DSBP_READERS
    # the tests of scripts/lane.sh and of the workflow's scope job: a change could otherwise break the choice of the
    # lane and pass in the lane it picked
    assert "scripts/test_lane.py" in line.split()
    assert all(r.split("::")[0] in every for r in DSBP_READERS)


def _done_job():
    import yaml
    path = os.path.join(HERE, "..", ".github", "workflows", "check.yml")
    with open(path, encoding="utf-8") as f:
        jobs = yaml.safe_load(f)["jobs"]
    return jobs, jobs["done"]


def test_the_validation_jobs_can_read_the_protected_predecessor():
    jobs, _ = _done_job()
    def runs_baseline_checks(command):
        return any(
            ("scripts/check.sh" in line and "--suite-shard" not in line)
            or "scripts/check-dsbp.sh" in line
            or ("-m kpi_store.runner" in line and "--skip check" not in line)
            for line in command.splitlines()
        )

    for name, job in jobs.items():
        steps = job.get("steps", [])
        if not any(runs_baseline_checks(step.get("run", "")) for step in steps):
            continue
        checkouts = [step for step in steps if step.get("uses", "").startswith("actions/checkout@")]
        assert checkouts, name
        assert all(step.get("with", {}).get("fetch-depth") == 0 for step in checkouts), name


def test_the_done_job_needs_every_other_job_and_runs_unless_the_run_was_cancelled_with_no_failure():
    """A run that a newer push cancels shows as cancelled, not failed; a job that failed still fails done, also in a
    cancelled run, and a job skipped because one before it failed fails done too (failure() covers every ancestor)."""
    jobs, done = _done_job()
    assert sorted(done["needs"]) == sorted(name for name in jobs if name != "done")
    assert done["if"] == "${{ !cancelled() || failure() }}"


def _aggregate(**results):
    _, done = _done_job()
    step = done["steps"][0]
    names = {"LANE": "full", "SCOPE": "success", "CHECK": "success", "SUITE": "success", "PLAIN": "success",
             "SIGNIN": "success", "STORES": "skipped", "STORES_REQUESTED": "off"}
    names.update(results)
    assert set(names) == set(step["env"]), sorted(step["env"])
    env = dict(os.environ, **names)
    return subprocess.run([BASH, "-c", step["run"]], env=env, capture_output=True, text=True,
                          encoding="utf-8").returncode


@pytest.mark.parametrize("bad", ["failure", "cancelled", "skipped"])
def test_the_done_job_fails_unless_every_needed_job_succeeded(bad):
    assert _aggregate() == 0
    assert _aggregate(LANE="dsbp", SUITE="skipped") == 0
    for job in ("SCOPE", "CHECK", "SUITE", "PLAIN", "SIGNIN"):
        assert _aggregate(**{job: bad}) == 1, job
    assert _aggregate(LANE="dsbp", SUITE="skipped", CHECK=bad) == 1
    assert _aggregate(STORES_REQUESTED="on", STORES=bad) == 1
    if bad != "skipped":
        assert _aggregate(STORES=bad) == 1


def test_done_requires_the_requested_store_job_and_skips_unrequested_loads():
    _, done = _done_job()
    step, = done["steps"]
    assert step["env"]["STORES_REQUESTED"] == "${{ needs.sign-in.outputs.stores }}"
    assert _aggregate(STORES_REQUESTED="on", STORES="success") == 0
    assert _aggregate(STORES="success") == 1


def test_a_wrong_shard_is_refused():
    for bad in ("0/5", "6/5", "5", "a/b"):
        done = subprocess.run([BASH, CHECK, "--suite-shard", bad], env=dict(os.environ, CHECK_DRY_RUN="1"),
                              capture_output=True, text=True, encoding="utf-8")
        assert done.returncode == 2, bad


def _run_tests_function():
    """check.sh's run_tests function, as text."""
    lines = _lines()
    start = next(i for i, line in enumerate(lines) if line.startswith("run_tests() {"))
    return "\n".join(lines[start:lines.index("}", start) + 1])


def _call_run_tests(command):
    script = "set -euo pipefail\n" + _run_tests_function() + f"\n(run_tests bash -c '{command}')\necho after\n"
    return subprocess.run([BASH, "-c", script], capture_output=True, text=True, encoding="utf-8")


def test_a_failed_test_command_prints_its_output_and_stops_the_script():
    """The output was lost: the script ended at the failed command, before the line that prints it."""
    done = _call_run_tests("echo Ran 3 tests in 1s; echo the reason; exit 4")
    assert done.returncode == 1 and "the reason" in done.stdout and "after" not in done.stdout


def test_a_test_command_that_ran_no_test_fails_and_one_that_ran_some_passes():
    assert _call_run_tests("echo Ran 0 tests in 0s").returncode == 1
    done = _call_run_tests("echo Ran 3 tests in 1s")
    assert done.returncode == 0 and done.stdout.endswith("after\n")


def _find_python(tmp_path, exits):
    """Runs check.sh's search for a Python with stand-ins first on PATH: {name: the exit status of that stand-in}."""
    lines = _lines()
    start = lines.index('PYTHON=""')
    end = next(i for i, line in enumerate(lines) if line.startswith('[ -n "$PYTHON" ]'))
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name, status in exits.items():
        stand_in = bin_dir / name
        stand_in.write_text(f"#!/bin/sh\nexit {status}\n", encoding="utf-8", newline="\n")
        stand_in.chmod(0o755)
    # cd and pwd give the folder as bash names it; under Git Bash that is /c/..., which PATH needs.
    script = 'PATH="$(cd "$1" && pwd):$PATH"\n' + "\n".join(lines[start:end + 1]) + '\necho "$PYTHON"\n'
    return subprocess.run([BASH, "-c", script, "find-python", str(bin_dir)], capture_output=True, text=True, encoding="utf-8")


def test_the_script_takes_the_first_python_that_runs(tmp_path):
    """Windows may hold a python3.exe that only opens the Store. A name counts only when it runs."""
    done = _find_python(tmp_path, {"python3": 9, "python": 0, "py": 0})
    assert (done.returncode, done.stdout) == (0, "python\n")


def test_the_script_stops_when_no_python_runs(tmp_path):
    done = _find_python(tmp_path, {"python3": 9, "python": 1, "py": 1})
    assert done.returncode == 1 and done.stdout == ""
    assert done.stderr == "no Python 3.11 or later was found: tried python3, python and py\n"
