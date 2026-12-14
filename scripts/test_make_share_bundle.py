"""The shared folder that scripts/make_share_bundle.py makes, and the walkthrough page that describes it.

The rehearsals behind the bundle's file list (KPI-DEC-0007) ran by hand: the check, a KPI change, a new module and
the check again, on a folder this script made. These tests keep the list and the page honest as the release changes:
every pattern still names a file, the parts the rehearsals needed are still in, the shortened check.sh is still a
valid script that names only shipped files, and CODE-WALKTHROUGH.md names each folder the bundle ships and no other.

Run: uv run --with pytest python -m pytest -q scripts/test_make_share_bundle.py
"""
import fnmatch
import io
import os
import posixpath
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import make_share_bundle as msb  # noqa: E402

sys.path.insert(0, str(ROOT))
from kpi_store.setup_check import find_bash  # noqa: E402  (Git Bash on Windows, not the Linux subsystem's launcher)

BASH = find_bash()

O = "business_architecture/ontology"


def tracked():
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    if not (ROOT / ".git").exists():
        pytest.skip("the release folder is not a Git copy")
    out = subprocess.check_output(["git", "-C", str(ROOT), "ls-files", "-z"], env=env).decode("utf-8")
    return [p for p in out.split("\0") if p and (ROOT / p).is_file()]


@pytest.fixture(scope="module")
def shipped():
    return sorted(p for p in tracked() if msb.wanted(p))


def holds(files):
    """has(path) for short_check: the path is a shipped file, or a folder that holds one."""
    names = set(files)
    folders = {"/".join(p.split("/")[:i]) for p in files for i in range(1, p.count("/") + 1)}
    return lambda path: path in names or path.rstrip("/") in folders


def test_every_pattern_names_a_file_of_the_release():
    files = tracked()
    stale = [k for k in msb.KEEP if not any(fnmatch.fnmatch(p, k) for p in files)]
    stale += [d for d in msb.DROP if not any(fnmatch.fnmatch(p, d) for p in files)
              and d not in ("*/__pycache__/*", "*.pyc")]   # these two guard a copy that Python has run in
    assert not stale, f"patterns that name no file of the release: {stale}"


@pytest.mark.parametrize("path", [
    # Each one is a file without which a rehearsal step failed (KPI-DEC-0007)
    f"{O}/releases/previous/core/2.3.0/manifest.json",       # the builders read the earlier packages, such as core 2.3.0
    f"{O}/build/output/step2-identity-map.json",              # the organization builder reads it
    f"{O}/step4/scoped-sequence/shapes.ttl",                  # the projection manifest reads it
    f"{O}/kpi/test_measures.py",                              # apply runs the module's tests, in two folders
    f"{O}/population/test_population.py",
    f"{O}/validation/test_all_module_shapes.py",              # and the shapes check over the whole graph
    f"{O}/regression/expected.csv",                           # a new module is registered here
    "business_architecture/reference/APQC-PCF-Downstream-Petroleum-v7.2.2.xlsx",
    "conftest.py", "scripts/pinned-tests.txt",                # the check after a change leaves the pinned tests out
    "scripts/build_docs_html.py", "HANDOUT.md", "business_architecture/domain/business-glossary.md",
    "business_architecture/domain/kpi-store-decisions/KPI-DEC-0001.md",   # the technical graph cites it
    "skills/rdf-store/scripts/rdfstore.py", "skills/ontology-change/SKILL.md",
    "CODE-WALKTHROUGH.md", "CODE-WALKTHROUGH.html", "kpi-intake/kpi-intake-form.html",
    "business_architecture/business_process/downstream_process_map.json",
])
def test_the_bundle_ships_what_a_rehearsal_needed(shipped, path):
    assert path in shipped


@pytest.mark.parametrize("path", [
    "kpi_store/tests/test_new_kpi.py", "scripts/test_make_share_bundle.py", "scripts/make_share_bundle.py",
    "scripts/doc_snippets.py", ".github/workflows/check.yml", "KNOWN-OPEN-ITEMS.md",
    "business_architecture/domain/kpi-store-decisions/KPI-DEC-0002.md", "kpi_store/questions/run.py",
    f"{O}/viewer/build.py", "skills/ontology-visualization/SKILL.md",
])
def test_the_bundle_leaves_out_the_build_teams_tools_and_records(path):
    assert path in tracked() and not msb.wanted(path)


@pytest.mark.parametrize("folder", ["kpi_store/tests/", "kpi_store/questions/", ".github/", f"{O}/viewer/",
                                    "business_architecture/business_process/proposals/", "skills/ontology-visualization/"])
def test_no_file_of_a_left_out_folder_ships(shipped, folder):
    assert [p for p in shipped if p.startswith(folder)] == []


def test_the_short_check_is_a_valid_script_that_names_only_shipped_files(shipped, tmp_path):
    text = (ROOT / "scripts" / "check.sh").read_text(encoding="utf-8")
    short = msb.short_check(text, holds(shipped))
    script = tmp_path / "check.sh"
    script.write_text(short, encoding="utf-8", newline="\n")
    done = subprocess.run([BASH, "-n", str(script)], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    has = holds(shipped)
    assert [p for p in msb.PATH.findall(short) if not has(p)] == []
    assert not any(line.startswith("(cd skills") for line in short.splitlines())
    assert 'echo "all checks passed"' in short
    assert "test_check_script" not in short    # no comment claims the scripts' tests, which the folder leaves out
    # The ontology's tests still run, and no list ends on a backslash before a line that is not part of it.
    assert f"{O}/kpi/test_measures.py" in short and f"{O}/population/test_population.py" in short
    # No comment is left to describe a check that is gone, and the note says what is left out.
    for gone in ("doc_snippets", "check_standalone", "bundled skills' own checks"):
        assert gone not in short, f"the short check still mentions {gone}"
    assert short.splitlines()[1] == msb.SHARED_NOTE.splitlines()[0]
    lines = short.splitlines()
    for here, after in zip(lines, lines[1:]):
        if here.rstrip().endswith("\\"):
            assert after.startswith(" ") and after.strip(), f"a list continues into {after!r}"


def test_short_check_hands_the_end_of_a_list_to_the_line_before():
    text = "run x \\\n  a.py \\\n  scripts/test_gone.py\necho done\n"
    assert msb.short_check(text, lambda p: False) == "run x \\\n  a.py\necho done\n"


def test_short_check_drops_a_comment_with_its_commands_and_keeps_the_others():
    text = ("# heading\n\n# about a\nrun scripts/a.py\n# about gone\nrun scripts/gone.py\n"
            "# about both\nrun scripts/gone.py\nrun scripts/a.py\n# names scripts/gone.py\nrun scripts/a.py\n# trailing\n")
    assert msb.short_check(text, lambda p: p == "scripts/a.py") == (
        "# heading\n\n# about a\nrun scripts/a.py\n# about both\nrun scripts/a.py\nrun scripts/a.py\n# trailing\n")


def test_short_index_keeps_only_the_rows_of_the_records_the_folder_holds():
    text = ("| Record | Decision |\n|---|---|\n| [KPI-DEC-0001](KPI-DEC-0001.md) | one |\n"
            "| [KPI-DEC-0002](KPI-DEC-0002.md) | two |\nA line after.\n")
    assert msb.short_index(text, lambda p: p == "KPI-DEC-0001.md") == (
        "| Record | Decision |\n|---|---|\n| [KPI-DEC-0001](KPI-DEC-0001.md) | one |\nA line after.\n")


def test_main_copies_the_kept_files_and_refuses_a_folder_that_exists(tmp_path, capsys):
    src, dst = tmp_path / "release", tmp_path / "shared"
    for rel, text in {"README.md": "# r\n", "kpi_store/runner.py": "x = 1\n", "kpi_store/tests/test_runner.py": "",
                      "KNOWN-OPEN-ITEMS.md": "", "scripts/check.sh": "run kpi_store/tests/test_runner.py\necho ok\n",
                      ".git/HEAD": "ref\n"}.items():
        (src / rel).parent.mkdir(parents=True, exist_ok=True)
        (src / rel).write_text(text, encoding="utf-8")
    with pytest.raises(SystemExit, match="holds .git, and Git could not list the files it tracks"):
        msb.main(src, dst)     # a .git that is not a repository: nothing is guessed
    shutil.rmtree(src / ".git")
    msb.main(src, dst)
    got = sorted(p.relative_to(dst).as_posix() for p in dst.rglob("*") if p.is_file())
    assert got == ["README.md", "kpi_store/runner.py", "scripts/check.sh"]
    assert (dst / "scripts" / "check.sh").read_bytes() == b"echo ok\n"
    # The zip beside the folder unpacks to one folder of the same name and the same files.
    with zipfile.ZipFile(tmp_path / "shared.zip") as z:
        assert sorted(n for n in z.namelist() if not n.endswith("/")) == [f"shared/{p}" for p in got]
    assert sorted(p.name for p in tmp_path.iterdir()) == ["release", "shared", "shared.zip"]
    with pytest.raises(SystemExit, match="exists already"):
        msb.main(src, dst)
    shutil.rmtree(dst)
    with pytest.raises(SystemExit, match="exists already"):   # the zip alone is enough to refuse
        msb.main(src, dst)


def test_a_failed_run_leaves_nothing_and_a_second_run_works(tmp_path, monkeypatch):
    src, dst = tmp_path / "release", tmp_path / "out" / "shared"
    for rel in ("README.md", "kpi_store/runner.py", "scripts/check.sh"):
        (src / rel).parent.mkdir(parents=True, exist_ok=True)
        (src / rel).write_text("x\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="not a release folder"):
        msb.main(tmp_path / "nothing", dst)
    real, copied = shutil.copy2, []
    def fail_on_second(a, b):
        if copied:
            raise OSError("the disk is full")
        copied.append(a)
        return real(a, b)
    monkeypatch.setattr(msb.shutil, "copy2", fail_on_second)
    with pytest.raises(OSError, match="the disk is full"):
        msb.main(src, dst)
    assert list((tmp_path / "out").iterdir()) == []
    monkeypatch.setattr(msb.shutil, "copy2", real)
    msb.main(src, dst)
    assert sorted(p.name for p in (tmp_path / "out").iterdir()) == ["shared", "shared.zip"]


def release(root, files):
    """A small release folder: these files, and a check.sh."""
    for rel, text in {"scripts/check.sh": "echo ok\n", **files}.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))
    return root


def workbook(text):
    """The bytes of a zip-format file, as a workbook is, with text in one member."""
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("xl/sharedStrings.xml", f"<sst><si><t>{text}</t></si></sst>")
    return data.getvalue()


def made(root):
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())


def test_a_git_copy_ships_only_the_files_git_tracks(tmp_path, capsys):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    src = release(tmp_path / "release", {"README.md": "# r\n", "kpi_store/runner.py": "x = 1\n"})
    for args in (["init", "-q"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "r"]):
        subprocess.run(["git", "-C", str(src), *args], check=True, env=env)
    (src / "kpi_store" / "local_settings.py").write_text("token = 1\n", encoding="utf-8")   # not tracked
    (src / "README.md").write_text("# r, changed\n", encoding="utf-8")                      # tracked, not committed
    msb.main(src, tmp_path / "shared")
    assert made(tmp_path / "shared") == ["README.md", "kpi_store/runner.py", "scripts/check.sh"]
    assert (tmp_path / "shared" / "README.md").read_text(encoding="utf-8") == "# r, changed\n"
    assert "shipped with changes that are not committed (1): README.md" in capsys.readouterr().out


def joined(*parts):
    """A path or a link built from its parts, so that this file holds none that check_standalone.py refuses."""
    return "/".join(parts)


@pytest.mark.parametrize("text", [
    joined("", "Users", "someone", "work"), joined("", "home", "someone", "x"), "C:\\" + "Users\\someone\\x",
    joined("", "private", "tmp", "x"), joined("", "var", "folders", "ab"), joined("D:", "Dropbox", "x"),
    "prepared by Jane Q Example", joined("github.com", "jqexample", "release")])
def test_what_points_at_a_person_or_a_machine_stops_the_run_and_nothing_is_written(tmp_path, text):
    src = release(tmp_path / "release", {"README.md": f"see {text}\n"})
    out = tmp_path / "out"
    with pytest.raises(SystemExit, match="1 files point at a person or a machine, so nothing was written.*README.md"):
        msb.main(src, out / "shared", forbid=["Jane Q Example", "jqexample"])
    assert list(out.iterdir()) == []


def test_a_name_in_a_workbook_part_or_a_file_name_stops_the_run(tmp_path):
    src = release(tmp_path / "release", {"kpi-intake/form.xlsx": workbook("ask Jane Q Example"),
                                         "kpi-intake/from Dropbox/x.md": ""})
    with pytest.raises(SystemExit) as stop:
        msb.main(src, tmp_path / "out" / "shared", forbid=["Jane Q Example"])
    assert "kpi-intake/form.xlsx: Jane Q Example" in str(stop.value)
    assert "kpi-intake/from Dropbox/x.md: Dropbox" in str(stop.value)
    assert not (tmp_path / "out" / "shared").exists()


def test_text_that_only_looks_personal_ships(tmp_path):
    src = release(tmp_path / "release", {"README.md": (
        "a folder of your own, such as `/Workspace/Users/` and your sign-in name\n"
        "the market and the steward\n"
        'git config user.name "KPI Store operator"; git config user.email "kpi-store-operator@example.invalid"\n'),
        "kpi-intake/form.xlsx": workbook("no one")})
    msb.main(src, tmp_path / "shared", forbid=["Mark", "Ward"])   # whole words only
    assert made(tmp_path / "shared") == ["README.md", "kpi-intake/form.xlsx", "scripts/check.sh"]


def test_the_handouts_git_name_and_e_mail_are_no_ones(tmp_path):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True, env=env)
    for key, value in (("user.name", "KPI Store operator"), ("user.email", "kpi-store-operator@example.invalid")):
        subprocess.run(["git", "-C", str(tmp_path), "config", key, value], check=True, env=env)
    marks = msb.personal_marks(tmp_path)
    assert "KPI Store operator" not in marks and "kpi-store-operator@example.invalid" not in marks


def test_a_folder_in_or_around_the_release_is_refused(tmp_path):
    src = release(tmp_path / "release", {"README.md": "# r\n"})
    for dst in (src, src / "kpi_store" / "shared", tmp_path):
        with pytest.raises(SystemExit, match="Name a folder outside the release"):
            msb.main(src, dst, replace=True)


def git_copy(root, files):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    release(root, files)
    for args in (["init", "-q"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "r"]):
        subprocess.run(["git", "-C", str(root), *args], check=True, env=env, capture_output=True)
    return root


def test_the_note_names_a_changed_check_a_deleted_file_and_a_copy_with_no_commit(tmp_path, capsys):
    src = git_copy(tmp_path / "release", {"README.md": "# r\n", "kpi_store/runner.py": "x = 1\n"})
    (src / "scripts" / "check.sh").write_text("echo changed\n", encoding="utf-8")
    (src / "kpi_store" / "runner.py").unlink()
    msb.main(src, tmp_path / "a")
    assert ("shipped with changes that are not committed (2): kpi_store/runner.py, scripts/check.sh"
            in capsys.readouterr().out)
    fresh = release(tmp_path / "fresh", {"README.md": "# r\n"})
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    for args in (["init", "-q"], ["add", "-A"]):
        subprocess.run(["git", "-C", str(fresh), *args], check=True, env=env)
    msb.main(fresh, tmp_path / "b")
    out = capsys.readouterr().out
    assert "at commit no commit yet" in out and "not committed (2): README.md, scripts/check.sh" in out


def test_a_failed_git_diff_is_said_and_not_read_as_a_clean_copy(tmp_path, capsys, monkeypatch):
    src = git_copy(tmp_path / "release", {"README.md": "# r\n"})
    real = msb._git
    monkeypatch.setattr(msb, "_git", lambda root, *args: None if args[:1] == ("diff",) else real(root, *args))
    msb.main(src, tmp_path / "shared")
    assert "Git could not say which shipped files are not committed (git diff failed)" in capsys.readouterr().out


def test_a_broken_git_folder_inside_another_copy_stops_the_run(tmp_path):
    outer = git_copy(tmp_path / "outer", {"x.md": ""})
    src = release(outer / "release", {"README.md": "# r\n", ".git/HEAD": "ref\n"})
    with pytest.raises(SystemExit, match="Git could not list the files it tracks"):
        msb.main(src, tmp_path / "shared")


def test_a_link_or_a_drive_top_is_refused_as_the_new_folder(tmp_path):
    src = release(tmp_path / "release", {"README.md": "# r\n"})
    keep = tmp_path / "keep"
    keep.mkdir()
    (keep / "mine.txt").write_text("mine\n", encoding="utf-8")
    try:
        (tmp_path / "shared").symlink_to(keep, target_is_directory=True)
    except OSError:
        pytest.skip("this account cannot make a link")
    with pytest.raises(SystemExit, match="is a link or a short name"):
        msb.main(src, tmp_path / "shared", replace=True)
    assert made(keep) == ["mine.txt"]
    with pytest.raises(SystemExit, match="top of a drive"):
        msb.main(src, Path(tmp_path.anchor), replace=True)


def test_a_zip_that_differs_from_the_folder_stops_the_run(tmp_path, monkeypatch):
    src = release(tmp_path / "release", {"README.md": "# r\n"})
    real = shutil.make_archive
    def short_zip(base, fmt, root_dir, base_dir):
        name = real(base, fmt, root_dir=root_dir, base_dir=base_dir)
        with zipfile.ZipFile(name, "a") as z:
            z.writestr(f"{base_dir}/stray.txt", "not in the folder\n")
        return name
    monkeypatch.setattr(msb.shutil, "make_archive", short_zip)
    with pytest.raises(SystemExit, match="byte for byte, so nothing was written: stray.txt"):
        msb.main(src, tmp_path / "out" / "shared")
    assert list((tmp_path / "out").iterdir()) == []


def test_replace_puts_the_new_folder_in_place_and_names_the_changes(tmp_path, capsys, monkeypatch):
    src = release(tmp_path / "release", {"README.md": "# r\n", "kpi_store/runner.py": "x = 1\n", "kpi_store/old.py": ""})
    dst = tmp_path / "shared"
    msb.main(src, dst)
    (src / "kpi_store" / "old.py").unlink()
    (src / "kpi_store" / "new.py").write_text("", encoding="utf-8")
    (src / "README.md").write_text("# r, changed\n", encoding="utf-8")
    before = made(dst), (tmp_path / "shared.zip").read_bytes()
    real = os.replace
    def fail_on_the_folder(a, b):
        if Path(b) == dst and Path(a).parent.name.startswith(".shared-") and "-before-" not in Path(a).parent.name:
            raise OSError("the folder is open in another program")
        return real(a, b)
    monkeypatch.setattr(msb.os, "replace", fail_on_the_folder)
    with pytest.raises(OSError, match="open in another program"):
        msb.main(src, dst, replace=True)
    assert (made(dst), (tmp_path / "shared.zip").read_bytes()) == before   # the folder made before is back
    assert sorted(p.name for p in tmp_path.iterdir()) == ["release", "shared", "shared.zip"]
    monkeypatch.setattr(msb.os, "replace", real)
    capsys.readouterr()
    msb.main(src, dst, replace=True)
    out = capsys.readouterr().out
    assert made(dst) == ["README.md", "kpi_store/new.py", "kpi_store/runner.py", "scripts/check.sh"]
    assert "replaced the folder made before: 1 files added, 1 removed, 1 changed" in out
    assert "  added: kpi_store/new.py\n  removed: kpi_store/old.py\n  changed: README.md\n" in out
    assert sorted(p.name for p in tmp_path.iterdir()) == ["release", "shared", "shared.zip"]


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    """The bundle of this release, made by the script."""
    tracked()   # skips where the release is not a Git copy
    dst = tmp_path_factory.mktemp("bundle") / "shared"
    msb.main(ROOT, dst)
    return dst


def test_the_pinned_list_names_every_shipped_pinned_test_and_no_other(built):
    tests = lambda text: [line for line in text.splitlines() if line.strip() and not line.startswith("#")]  # noqa: E731
    full = tests((ROOT / msb.PINNED).read_text(encoding="utf-8"))
    short = tests((built / msb.PINNED).read_text(encoding="utf-8"))
    assert short == [line for line in full if (built / line.split("::", 1)[0]).is_file()]
    assert short and len(short) < len(full)    # the folder leaves some pinned test files out, and keeps some
    # A comment stays only with a test it describes: none of a group whose tests are all left out.
    text = (built / msb.PINNED).read_text(encoding="utf-8")
    assert "doc_snippets.py" not in text and "kpi_store.intake build" not in text
    assert text.startswith((ROOT / msb.PINNED).read_text(encoding="utf-8").split("\n", 4)[0])


def test_the_short_pinned_list_keeps_a_comment_with_its_tests_only():
    text = "# top\na.py::t\n# about b\nb.py::t\n# about c and d\nc.py::t\nd.py::t\n# about e\ne.py::t\n"
    has = lambda path: path in {"a.py", "d.py"}  # noqa: E731
    assert msb.short_pinned(text, has) == "# top\na.py::t\n# about c and d\nd.py::t\n"


def test_compare_names_a_missing_an_extra_and_a_changed_file(built, tmp_path):
    copy = tmp_path / "copy"
    shutil.copytree(built, copy)
    assert msb.compare(ROOT, copy) == ([], [], [])
    (copy / "kpi_store" / "runner.py").unlink()
    (copy / "stray.txt").write_text("not of the release\n", encoding="utf-8")
    (copy / "HANDOUT.md").write_text("changed\n", encoding="utf-8")
    assert msb.compare(ROOT, copy) == (["kpi_store/runner.py"], ["stray.txt"], ["HANDOUT.md"])


def test_every_relative_link_of_the_bundle_points_at_a_file_it_holds(built):
    from doc_snippets_parts.links import broken_links
    assert broken_links(built) == []


def test_the_bundles_decisions_index_lists_only_the_record_it_holds(built):
    index = (built / msb.DECISIONS / "README.md").read_text(encoding="utf-8")
    assert re.findall(r"^\| \[(KPI-DEC-\d+)\]", index, re.M) == ["KPI-DEC-0001"]


def folders(shipped):
    """Every folder the bundle ships, as a path with forward slashes."""
    return {"/".join(p.split("/")[:i]) for p in shipped for i in range(1, p.count("/") + 1)}


WALKTHROUGH = (ROOT / "CODE-WALKTHROUGH.md").read_text(encoding="utf-8")


def test_the_walkthrough_names_each_folder_a_reader_meets(shipped):
    """A folder is named when the walkthrough names it or a folder in it as a path from the top of the release, or
    names it by a short name that only it ends with. A short name such as `examples/` that two folders end with
    (kpi_store/examples and kpi-intake/examples) names neither."""
    have = folders(shipped)
    meet = {f for f in have if f.count("/") == 0}                       # the top of the folder
    meet |= {f for f in have if f.startswith(("business_architecture/", "kpi_store/", "skills/")) and f.count("/") == 1}
    meet |= {f for f in have if f.startswith(f"{O}/") and f.count("/") == 2}

    def ends(folder, name):
        return folder == name or folder.endswith("/" + name)

    def named(folder):
        for name, whole in walkthrough_names():
            name, whole = name.rstrip("/"), whole.rstrip("/")
            if whole == folder or whole.startswith(folder + "/"):
                return True
            if ends(folder, name) and sum(ends(f, name) for f in have) == 1:
                return True
        return False

    missing = sorted(f for f in meet if not named(f))
    assert missing == [], f"folders the walkthrough does not name: {missing}"


# The folders the update guide tells the reader to make ("Make the folder `...`"), as paths from the top of the
# release. The release does not ship them, and the walkthrough names them so that a reader who has one finds it
# explained.
UPDATE_GUIDE = (ROOT / "HOW-TO-UPDATE.md").read_text(encoding="utf-8")
MADE_BY_THE_READER = {n.replace("\\", "/").rstrip("/") + "/" for n in re.findall(r"Make the folder `([^`]+)`", UPDATE_GUIDE)}


def walkthrough_names():
    """Every folder the walkthrough names, as (the name as written, the name as a path from the top of the release).
    A heading's own names count. A section whose heading names one folder, such as
    "## 4. `business_architecture/ontology/`: the modules", holds the short names of what is in that folder, so a
    short name there is read under it; a name that is already a whole path is kept as written."""
    names, base = [], ""
    for line in WALKTHROUGH.splitlines():
        if line.startswith("## "):
            heading = re.findall(r"`([\w./<>-]+/)`", line)
            names += [(name, name) for name in heading]
            base = heading[0] if len(heading) == 1 else ""   # a heading that names several folders sets none
            continue
        for name in re.findall(r"`([\w./<>-]+/)`", line):
            whole = name if name.startswith(("business_architecture/", "kpi_store/", "skills/", "scripts/")) else base + name
            names.append((name, whole))
    return names


def test_every_folder_the_walkthrough_names_ships(shipped):
    have = folders(shipped)
    gone = sorted(n for n, whole in walkthrough_names()
                  if "<" not in n and whole not in MADE_BY_THE_READER
                  and not any(f == n.rstrip("/") or f.endswith("/" + n.rstrip("/")) for f in have))
    assert gone == [], f"the walkthrough names folders the bundle does not ship: {gone}"


def test_the_walkthrough_names_each_folder_the_update_guide_makes():
    """The test reads the guide's instruction "Make the folder `...`". If the guide words it otherwise, the first
    assertion fails and says so, rather than the test passing with nothing to check."""
    assert MADE_BY_THE_READER, "the update guide no longer says which folder to make; update this test"
    assert sorted(MADE_BY_THE_READER - {whole for _, whole in walkthrough_names()}) == []


def test_the_walkthrough_names_no_folder_that_a_release_moves():
    """A version folder moves to releases/previous/ at the module's next release, so a name such as
    releases/kpi/1.3.0/ or 1.3.0/ is wrong after the first change. Name it with a placeholder, such as <version>.
    A folder already in releases/previous/ stays where it is."""
    assert sorted(n for n, whole in walkthrough_names()
                  if re.search(r"(^|/)\d+\.\d+\.\d+/", n) and "releases/previous/" not in whole) == []


def test_part_1_of_the_ontology_walkthrough_names_no_folder_that_a_release_moves():
    """Part 1 of epm-walkthrough.html explains the release a reader has, and its commands run on that release.
    HOW-TO-UPDATE.md ("What you can ignore") leaves out only Part 2, so Part 1 must stay true after the reader's
    first release, which moves the old version folder to releases/previous/. Name a version folder with a
    placeholder, such as <version>, or with a * in a command. The test looks for a module's name followed by a
    version, as releases/kpi/1.3.0/ or, after a cd into releases, kpi/1.3.0/, and for a version folder on its own,
    1.3.0/, as after a cd into releases/kpi. A version IRI, such as .../modules/kpi/1.3.0, is a name and does not
    move."""
    from html.parser import HTMLParser

    from doc_snippets_parts.links import link_path

    sys.path.insert(0, str(ROOT / O / "release"))
    from newest import VERSION_PATTERN
    page = f"{O}/epm-walkthrough.html"

    class Part1(HTMLParser):
        """Part 1's text as a reader and the document test see it: entities decoded, tags such as <wbr> gone.
        Attribute values, such as a link's address, are read apart from it. Reading stops at Part 2's section."""
        def __init__(self):
            super().__init__()
            self.text, self.attributes, self.part_2_starts = [], [], 0

        BLOCK = {"address", "article", "aside", "blockquote", "br", "caption", "dd", "details", "div", "dl", "dt",
                 "figcaption", "figure", "footer", "h1", "h2", "h3", "h4", "h5", "h6", "header", "hr", "li", "main",
                 "nav", "ol", "p", "pre", "section", "summary", "table", "tbody", "td", "text", "tfoot", "th", "thead",
                 "title", "tr", "ul"}

        def handle_starttag(self, tag, attrs):
            if tag == "section" and dict(attrs).get("id") == "build":
                self.part_2_starts += 1
            elif not self.part_2_starts:
                # A link's address is read as the path it names: ./, .. and %2E spellings resolved.
                self.attributes += [(link_path(page, v) or v) if k in ("href", "src") else v for k, v in attrs if v]
                self.handle_endtag(tag)

        handle_startendtag = handle_starttag

        def handle_endtag(self, tag):
            if not self.part_2_starts and tag in self.BLOCK:
                self.text.append("\n")   # a paragraph or a cell ends a path; an inline tag, such as <wbr>, does not

        def handle_data(self, data):
            if not self.part_2_starts:
                self.text.append(data)

    part_1 = Part1()
    part_1.feed((ROOT / page).read_text(encoding="utf-8"))
    part_1.close()
    assert part_1.part_2_starts == 1, "the page must have one <section id=\"build\">, Part 2"
    text = re.sub(r"/(?:\.?/)*", "/", "\n".join(["".join(part_1.text), *part_1.attributes]).replace("\\", "/"))
    modules = "|".join(sorted(p.name for p in (ROOT / O / "releases").iterdir() if p.is_dir() and p.name != "previous"))
    # The version ends at a slash, a space, a quote or a full stop that ends a sentence, never inside a longer one.
    folder = rf"(?<![\w-])(?:([\w-]+)/)?(?:{modules})/{VERSION_PATTERN}(?![\w-]|\.\w)"
    found = [m.group(0) for m in re.finditer(folder, text) if m.group(1) not in ("previous", "modules")]
    found += re.findall(rf"(?<![\w./-])(?:\./)?{VERSION_PATTERN}/", text)
    assert found == []


def ontology_guide_command(needle):
    """The one run block of epm-ontology-guide.html whose text holds `needle`, as the document test reads it."""
    from doc_snippets_parts.pages import extract_html
    page = f"{O}/epm-ontology-guide.html"
    blocks, problems = extract_html(page, (ROOT / page).read_text(encoding="utf-8"))
    assert problems == []
    found = [b.body for b in blocks if b.tag == "run" and needle in b.body]
    assert len(found) == 1, f"{page} must have one run block that holds {needle!r}"
    return found[0]


@pytest.mark.parametrize("old_moved", [False, True], ids=["old-versions-beside", "old-versions-in-previous"])
@pytest.mark.parametrize("kpi_newest", ["1.10.0", "1.9.1-correction.1"])
def test_the_ontology_guide_reads_each_modules_newest_version_a_correction_included(tmp_path, kpi_newest, old_moved):
    """Each module's newest version, in release/newest.py's order, is the one the guide's crack-spreads script
    loads, and the manifest check reads every kpi version folder there is. A cut writes a correction version, such
    as 1.2.1-correction.10 after 1.2.1-correction.9, for some modules and leaves the others; a release writes a plain
    one, such as 1.10.0 after 1.9.0. Each pair is in the wrong order as text, so a sort of the names fails. Both then
    move the old version to releases/previous/ (kpi_store/cut.py). The small tree here holds a corrected module,
    kpi at kpi_newest, and a module no change touched, with the old versions beside the new ones or moved. A
    build that stopped part way leaves a version folder with no manifest, which is no package and is passed over.
    The tree is the copy the guide's "Copy the ontology" gives a teammate: releases/ and no scripts, so neither
    command may need release/newest.py."""
    pytest.importorskip("rdflib")
    import hashlib
    import json
    ontology = tmp_path / O
    versions = {"core": ["2.4.0"], "data-product": ["1.2.0", "1.2.1-correction.9", "1.2.1-correction.10"],
                "kpi": ["1.9.0", kpi_newest]}
    (ontology / "releases" / "previous").mkdir(parents=True)
    for module, (*old, newest) in versions.items():
        for version in (*old, newest):
            folder = ontology / "releases" / module / version
            folder.mkdir(parents=True)
            (folder / f"{module}.ttl").write_text(f'<urn:{module}> <urn:version> "{version}" .\n', encoding="utf-8")
            (folder / "CHANGELOG.md").write_text(f"# {module} {version}\n", encoding="utf-8")
            files = {name: hashlib.sha256((folder / name).read_bytes()).hexdigest()
                     for name in (f"{module}.ttl", "CHANGELOG.md")}
            (folder / "manifest.json").write_text(json.dumps({"files": files}), encoding="utf-8")
            if version != newest and old_moved:
                (ontology / "releases" / "previous" / module).mkdir(exist_ok=True)
                shutil.move(folder, ontology / "releases" / "previous" / module / version)
    (ontology / "releases" / "data-product" / "1.2.1-correction.11").mkdir()

    script = ontology_guide_command("crack.rq <<'EOF'")
    code = script.split("<<'EOF'\n", 1)[1].rsplit("EOF", 1)[0]
    (tmp_path / "crack.rq").write_text(
        "SELECT ?hop ?label WHERE { ?m <urn:version> ?label . BIND(STRAFTER(STR(?m), 'urn:') AS ?hop) } ORDER BY ?hop",
        encoding="utf-8")
    run = subprocess.run([sys.executable, "-", "crack.rq"], input=code, cwd=tmp_path, capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
    assert run.stdout.splitlines() == ["3 triples", "core | 2.4.0", "data-product | 1.2.1-correction.10",
                                       f"kpi | {kpi_newest}"]

    check = re.fullmatch(r'\(cd business_architecture/ontology && uv run -q --no-project python -c "(.*)"\)\n?',
                         ontology_guide_command("hashlib.sha256"), re.S)
    assert check, "the manifest check must run from business_architecture/ontology"
    run = subprocess.run([sys.executable, "-c", check.group(1)], cwd=ontology, capture_output=True, text=True)
    assert (run.returncode, run.stdout) == (0, "True\n"), run.stderr
    # One changed byte in one of the folder's two files makes the check say False.
    changed = ontology / "releases" / "kpi" / kpi_newest / "kpi.ttl"
    changed.write_bytes(changed.read_bytes().replace(b"<urn:kpi>", b"<urn:kpj>"))
    run = subprocess.run([sys.executable, "-c", check.group(1)], cwd=ontology, capture_output=True, text=True)
    assert (run.returncode, run.stdout) == (0, "False\n"), run.stderr
def test_the_walkthroughs_cut_plan_matches_a_folder_that_has_had_a_cut():
    """The walkthrough's cut example runs on this folder's newest versions. The plan it shows must hold in the release
    as shipped, after a cut of another change, whose versions are corrections already, and after a cut that renamed
    ChangeValue already, as the runbook's first cut on the sandbox does. The plans are written by the cut tool's
    describe. R002 is accepted, as the walkthrough's clearing block does (the next test checks that block); the other
    rows have no decision, and the cut's own _item gives their outcome without reading any tables. R002's two outcomes
    and the versions, from the release as shipped, are written here, so the test holds in a copy that has had cuts of
    its own, where the full check runs it too."""
    import json

    from doc_snippets_parts.match import output_matches
    from doc_snippets_parts.pages import extract_html
    from kpi_store import cut

    sys.path.insert(0, str(ROOT / O / "release"))
    from newest import correction_version

    page = f"{O}/epm-walkthrough.html"
    blocks, _ = extract_html(page, (ROOT / page).read_text(encoding="utf-8"))
    plan = next(i for i, b in enumerate(blocks) if b.tag == "run" and "cleared-report.json --plan" in b.body)
    expected = blocks[plan + 1].body
    report = json.loads((ROOT / "kpi_store" / "examples" / "cut" / "discovery-report.json").read_text(encoding="utf-8"))
    report["run"]["id"] = "20261212T120000Z-1a2b3c4d"
    r002 = next(r for r in report["rows"] if r["id"] == "R002")
    r002["decision"], r002["decided_by"] = "accept", "the ontology owner"
    # The other rows have no decision, so _item gives their outcome without reading the tables; R002's two outcomes are
    # written here, so the test holds whatever an earlier cut did to this tree's tables.
    at = next(i for i, row in enumerate(report["rows"]) if row is r002)
    items = [None if row is r002 else cut._item(row, None) for row in report["rows"]]
    applied = cut.Item(r002, "apply", f"column ChangeValue of {r002['object']} becomes Change_Value_Amount", True,
                       "Change_Value_Amount")
    held = cut.Item(r002, "already applied", "the ontology holds this change already")
    shipped = {"data-product": "1.2.0", "logical-model": "1.0.0", "technical-graph": "1.1.0", "value-stream": "1.2.0",
               "integration": "2.5.0"}
    first = {m: (v, correction_version(v)) for m, v in shipped.items()}
    second = {m: (new, correction_version(new)) for m, (_, new) in first.items()}
    for r002_item, versions in ((applied, first), (applied, second), (held, {})):
        lines = cut.describe(cut.Plan(report, items[:at] + [r002_item] + items[at + 1:], versions, None, intake=True))
        assert output_matches(expected, "\n".join(lines) + "\n"), lines
        assert all(f"  {m} {old} -> {new}" in lines for m, (old, new) in versions.items())


def test_the_walkthroughs_cut_example_gives_its_copy_this_folders_release_and_a_run_of_its_own(tmp_path):
    """The walkthrough's first cut block copies the made-up report and stamps it as a discovery run on this folder
    would: this folder's release, its newest version of each module, and a run of its own, so that a folder that has
    cut the made-up report before takes the copy as a new run. Its next block accepts R002 in that copy and saves it
    as the cleared report. The blocks run here as the document test runs them, from the top folder, with their
    output folder moved into the test's own; the setup runs twice, and each run is a new one."""
    import json
    import re

    from doc_snippets_parts.pages import extract_html
    from kpi_store import cut

    sys.path.insert(0, str(ROOT / O / "release"))
    from newest import newest_version

    page = f"{O}/epm-walkthrough.html"
    blocks, _ = extract_html(page, (ROOT / page).read_text(encoding="utf-8"))
    python = [b for b in blocks if b.tag == "run" and b.lang == "python" and "../made-up-report/" in b.body]
    setup = next(b for b in python if "../made-up-report/discovery-report.json\").write_text" in b.body)
    clear = next(b for b in python if "../made-up-report/cleared-report.json" in b.body)
    out = tmp_path / "made-up-report"
    def run(block):
        body = block.body.replace("../made-up-report", json.dumps(out.as_posix())[1:-1])
        assert body != block.body
        subprocess.run([sys.executable, "-c", body], cwd=ROOT, check=True)
    shipped = json.loads((ROOT / "kpi_store" / "examples" / "cut" / "discovery-report.json").read_text(encoding="utf-8"))
    runs = set()
    for _ in range(2):
        run(setup)
        made = json.loads((out / "discovery-report.json").read_text(encoding="utf-8"))
        assert made["release"] == json.loads((ROOT / "release.json").read_text(encoding="utf-8"))["release"]
        assert made["ontology"] == {module: newest_version(module) for module in shipped["ontology"]}
        assert made["rows"] == shipped["rows"]
        stamp = re.fullmatch(r"(\d{4})(\d\d)(\d\d)T(\d\d)(\d\d)(\d\d)Z-[0-9a-f]{8}", made["run"]["id"])
        assert stamp and cut.RUN_ID.fullmatch(made["run"]["id"])
        assert made["run"]["at"] == "{}-{}-{}T{}:{}:{}Z".format(*stamp.groups())
        runs.add(made["run"]["id"])
    assert len(runs) == 2 and shipped["run"]["id"] not in runs
    run(clear)
    cleared = json.loads((out / "cleared-report.json").read_text(encoding="utf-8"))
    assert cleared["run"] == made["run"] and cleared["ontology"] == made["ontology"]
    decided = {r["id"]: r["decision"] for r in cleared["rows"] if r["decision"]}
    assert decided == {"R002": "accept"}


# Runnable blocks of shipped documents that run a file the folder leaves out on purpose: the build team's viewer
# builders, the two browser checks and the build team's own questions. The folder's copies of these documents
# still show the commands.
RUNS_A_LEFT_OUT_TOOL = {
    (f"{O}/epm-ontology-guide.html", "kpi_store/questions/run.py"),
    (f"{O}/epm-walkthrough.html", "kpi_store/questions/run.py"),
    ("kpi-intake/README.md", "kpi_store/intake/browser_check.py"),
    ("viewer/README.md", f"{O}/viewer/build.py"),
    ("viewer/README.md", f"{O}/viewer/build_horoi.py"),
    ("viewer/README.md", f"{O}/viewer/browser_check.py"),
}
# A word of a block that can name a file: letters, digits and . _ - with / or \\ between them. A Python module that
# a command runs with -m, or that a block imports, such as kpi_store.cut, is read as its file, and so is a module
# that a block imports from a folder it names, as the walkthrough's cut example imports newest from the release
# scripts' folder.
WORD = re.compile(r"[\w.\\/-]+")
MODULE = re.compile(r"(?<!\S)-m\s*[\"']?([A-Za-z_][\w.]*)")
FROM_IMPORT = re.compile(r"\bfrom\s+([A-Za-z_][\w.]*)\s+import\s+\(?\s*([\w\s,]+)")
IMPORT = re.compile(r"\bimport\s+([A-Za-z_][\w.]*)")
CD = re.compile(r"(?:^|[;&|(]\s*)(?:cd|chdir|set-location|pushd)\s+[\"']?([^\s\"';&|)]+)", re.I)
COMMENT = {"bash": ("#",), "sh": ("#",), "powershell": ("#",), "python": ("#",), "cmd": ("REM ", "::")}
CONTINUED = {"bash": "\\", "sh": "\\", "powershell": "`", "cmd": "^"}


def without_comment(lang, line):
    """The line up to its comment. A # inside quotes is text. In a shell a # starts a comment only at the start of
    a word; in Python it starts one anywhere else."""
    if "#" not in COMMENT.get(lang, ()):
        return line
    quote, before = None, " "
    for i, char in enumerate(line):
        if quote:
            quote = None if char == quote else quote
        elif char in "\"'":
            quote = char
        elif char == "#" and (lang == "python" or before.isspace()):
            return line[:i]
        before = char
    return line


def logical_lines(lang, body):
    """The block's lines as they run: comment lines left out, comments cut off, and a command continued on the
    next line joined to it."""
    starts = COMMENT.get(lang, ())
    kept = []
    for line in body.splitlines():
        if line.strip().upper().startswith(starts) or line.strip().upper() == "REM":
            continue
        kept.append(without_comment(lang, line).rstrip())
    mark, lines = CONTINUED.get(lang), []
    for line in kept:
        if lines and mark and lines[-1].endswith(mark):
            lines[-1] = lines[-1][:-1] + " " + line.strip()
        else:
            lines.append(line)
    return lines


def under(folder, word):
    """The path from the release's top folder that a word names from `folder`, or None when it leaves the
    release."""
    path = posixpath.normpath(posixpath.join(folder, re.sub(r"\\+", "/", word)))
    return None if path == ".." or path.startswith("../") else path


def release_paths_in(lang, body, files, folders, cwd=""):
    """The files and folders of the release that a block's text names, read from the top folder, from `cwd` (where
    an earlier block moved to) and from each folder the block moves into with cd. A backslash, or a doubled one as in
    a Python string, counts as a slash; ./, // and .. are read as a path reads them; case does not count, as on
    Windows. A word without a slash names a file or folder at the top, such as release.json. Comments run nothing
    and are left out, as the document test leaves them out. A path built from parts is not found."""
    named = {path.lower(): path for path in files | folders}
    lines = logical_lines(lang, body)
    bases = {"", cwd}
    for line in lines:
        for target in CD.findall(line):
            bases |= {b for base in list(bases) if (b := under(base, target)) and b.lower() in named}
    found, modules = set(), set()
    for line in lines:
        words = WORD.findall(line)
        for module, names in FROM_IMPORT.findall(line):
            modules.add(module)
            modules |= {f"{module}.{name}" for name in re.split(r"[\s,]+", names) if name}
        modules |= set(IMPORT.findall(line)) | set(MODULE.findall(line))
        on_line = set()
        for word in words:
            for base in bases:
                path = under(base, word)
                if path and (path := named.get(path.rstrip("/.").lower())):
                    on_line.add(path)
        # Two commands read files the line does not name: pytest runs every test file of a folder it is given, and
        # the regression folder's ask.py reads the question a line names from its queries/ folder.
        if re.search(r"\bpytest\b", line):
            on_line |= {f for folder in on_line if folder in folders for f in files
                        if f.startswith(folder + "/") and re.fullmatch(r"test_\w*\.py|conftest\.py", f.rsplit("/", 1)[-1])}
        for ask in [f for f in on_line if f.endswith("/ask.py")]:
            on_line |= {named[q] for word in words
                        if (q := f"{ask[:-len('ask.py')]}queries/{word}.rq".lower()) in named}
        found |= on_line
    for module in modules:
        stem = module.replace(".", "/")
        for folder in {""} | {f for f in found if f in folders}:
            for end in (".py", "/__init__.py", "/__main__.py", ""):
                path = named.get(posixpath.join(folder, stem + end).lower())
                if path:
                    found.add(path)
    return found


def moved_to(lang, body, folders, cwd=""):
    """The folder a PowerShell or cmd block leaves the next block of its context in: the document test runs those
    lines one by one and keeps a cd for the next block. A bash block's cd ends with the block."""
    if lang not in ("powershell", "cmd"):
        return cwd
    lower = {f.lower() for f in folders}
    for line in logical_lines(lang, body):
        for target in CD.findall(line):
            path = under(cwd, target)
            cwd = path if path is not None and (path == "." or path.lower() in lower) else cwd
    return "" if cwd == "." else cwd


def test_release_paths_in_reads_each_spelling_and_leaves_out_comments():
    files = {"kpi_store/examples/cut/r.json", "kpi-intake/examples/a.json", "release.json", "kpi_store/cut.py",
             "kpi_store/tests/old.json", "kpi_store/questions/run.py", "tools/newest.py"}
    folders = {"kpi_store", "kpi_store/examples", "kpi_store/tests", "kpi_store/questions", "tools"}
    shell = ("python -m kpi_store.cut --report kpi_store\\examples\\cut\\r.json\n"
             "Get-Content ./kpi-intake/examples/a.json release.json\n"
             "cd kpi_store/./examples/\n"
             "# python old.py --report kpi_store/tests/old.json\n")
    assert release_paths_in("powershell", shell, files, folders) == {
        "kpi_store/cut.py", "kpi_store/examples/cut/r.json", "kpi-intake/examples/a.json",
        "release.json", "kpi_store/examples"}
    assert release_paths_in("powershell", 'python -m "kpi_store.questions.run" --help', files, folders) == {
        "kpi_store/questions/run.py"}
    assert release_paths_in("powershell", "python -m `\n  kpi_store.questions.run", files, folders) == {
        "kpi_store/questions/run.py"}
    assert release_paths_in("powershell", "Get-Content KPI_Store\\Examples\\Cut\\R.json", files, folders) == {
        "kpi_store/examples/cut/r.json"}
    cmd = "REM type kpi_store/tests/old.json\n:: type kpi_store\\tests\\old.json\ntype release.json\n"
    assert release_paths_in("cmd", cmd, files, folders) == {"release.json"}
    python = ('open("kpi_store\\\\tests\\\\old.json")  # a doubled backslash in a Python string\n'
              'print(1)  # kpi_store/cut.py\n'
              'sys.path.insert(0, "tools")\nfrom newest import newest_version\n')
    assert release_paths_in("python", python, files, folders) == {
        "kpi_store/tests/old.json", "tools", "tools/newest.py"}
    assert release_paths_in("python", 'print("row #", open("kpi_store/tests/old.json"))', files, folders) == {
        "kpi_store/tests/old.json"}
    assert release_paths_in("python", "print(1)# kpi_store/tests/old.json", files, folders) == set()
    assert release_paths_in("bash", "echo a # b \\\nls release.json", files, folders) == {"release.json"}
    assert release_paths_in("powershell", "python -mkpi_store.questions.run --help", files, folders) == {
        "kpi_store/questions/run.py"}
    assert release_paths_in("bash", "cat kpi_store//tests/../examples/cut/r.json", files, folders) == {
        "kpi_store/examples/cut/r.json"}
    assert release_paths_in("powershell", 'python -c "import kpi_store.cut; from kpi_store import questions"',
                            files, folders) == {"kpi_store", "kpi_store/cut.py", "kpi_store/questions"}
    assert release_paths_in("bash", "(cd kpi_store/questions && python run.py)", files, folders) == {
        "kpi_store/questions", "kpi_store/questions/run.py"}
    assert release_paths_in("powershell", "python run.py", files, folders, cwd="kpi_store/questions") == {
        "kpi_store/questions/run.py"}
    assert moved_to("powershell", "cd kpi_store\\questions", folders) == "kpi_store/questions"
    assert moved_to("bash", "cd kpi_store/questions", folders) == ""
    files |= {"kpi_store/tests/test_a.py", "kpi_store/tests/conftest.py", "reg/ask.py", "reg/queries/q1-x.rq"}
    folders |= {"reg", "reg/queries"}
    assert release_paths_in("bash", "python -m pytest -q kpi_store/tests/", files, folders) == {
        "kpi_store/tests", "kpi_store/tests/test_a.py", "kpi_store/tests/conftest.py"}
    assert release_paths_in("bash", "(cd reg && python ask.py q1-x)", files, folders) == {
        "reg", "reg/ask.py", "reg/queries/q1-x.rq"}


def test_every_file_a_shipped_documents_runnable_block_names_ships(shipped):
    """A colleague runs the shared folder's documents in the shared folder. A runnable block that names a file of
    the release, such as the made-up report the cut examples read, fails there when the bundle leaves that file
    out. The blocks are read as the document test reads them, from the Markdown documents and the pages written by
    hand. A folder that a block names ships when the bundle ships a file in it. A path built from parts is not
    found, so the test can miss one; what it names is a path of the release that the bundle leaves out."""
    from doc_snippets_parts.extract import documents, extract
    from doc_snippets_parts.pages import extract_html, html_documents, is_page

    files = set(tracked())
    folders = {"/".join(p.split("/")[:i]) for p in files for i in range(1, p.count("/") + 1)}
    has = holds(sorted(set(shipped) | msb.REWRITTEN))
    missing = set()
    for doc in documents(ROOT) + html_documents(ROOT):
        if doc not in shipped:
            continue
        reader = extract_html if is_page(doc) else extract
        blocks, _ = reader(doc, (ROOT / doc).read_text(encoding="utf-8"))
        where = {}                                  # the folder each context's last block left it in
        for block in blocks:
            if block.tag == "run":
                context = (block.scope, block.value)
                cwd = where.get(context, "")
                missing |= {f"{block.where}: {path}" for path in release_paths_in(block.lang, block.body, files, folders, cwd)
                            if not has(path) and (doc, path) not in RUNS_A_LEFT_OUT_TOOL}
                where[context] = moved_to(block.lang, block.body, folders, cwd)
    assert sorted(missing) == []


# Files that a shipped document's runnable block reads through a path it builds from parts, which the test above
# cannot see: (the document, the file, words of the block that build the path). The words keep the entry honest:
# when the block stops building that path, the test fails and this list must change with it.
READ_BY_A_BUILT_PATH = [
    ("HOW-TO-UPDATE.md", f"{O}/kpi/measure-details.csv", ['ontology / "kpi" / "measure-details.csv"']),
    ("HOW-TO-UPDATE.md", "kpi-intake/examples/rm-margin-per-barrel.json",
     ['Path("kpi-intake/examples")', '(examples / "rm-margin-per-barrel.json")']),
    ("HOW-TO-UPDATE.md", "kpi_store/upgrade-paths.txt", ['newer / "kpi_store" / "upgrade-paths.txt"']),
]


def test_each_file_a_block_reads_by_a_built_path_ships(shipped):
    has = holds(sorted(set(shipped) | msb.REWRITTEN))
    for doc, path, words in READ_BY_A_BUILT_PATH:
        text = (ROOT / doc).read_text(encoding="utf-8")
        assert doc in shipped and all(w in text for w in words), f"{doc} no longer builds the path {path}; update this list"
        assert has(path), f"{doc} reads {path}, which the bundle leaves out"


def test_each_modules_newest_package_ships_whole(shipped):
    """The guides read each module's newest package by a path they build from its version, as the walkthrough's
    SPARQL example and the ontology guide's hop query and manifest check do."""
    sys.path.insert(0, str(ROOT / O / "release"))
    from newest import newest_version
    modules = sorted(p.name for p in (ROOT / O / "releases").iterdir() if p.is_dir() and p.name != "previous")
    newest = [f"{O}/releases/{m}/{newest_version(m)}/" for m in modules]
    left_out = sorted(f for f in tracked() for folder in newest if f.startswith(folder) and f not in shipped)
    assert left_out == []


def test_the_module_table_lists_every_released_module():
    releases = ROOT / O / "releases"
    modules = sorted(p.name for p in releases.iterdir() if p.is_dir() and p.name != "previous")
    rows = re.findall(r"^\| `([\w-]+)` \|", WALKTHROUGH, re.M)
    assert sorted(rows) == modules


def test_the_walkthrough_names_only_commands_that_exist():
    for module in sorted(set(re.findall(r"python -m (kpi_store\.\w+)", WALKTHROUGH))):
        path = ROOT / Path(*module.split("."))
        assert path.with_suffix(".py").is_file() or (path / "__main__.py").is_file(), module


def test_the_bundle_holds_nothing_that_points_at_its_maker(built):
    found = msb.personal(built, msb.personal_marks(ROOT))
    assert not found, "files that point at a person or a machine:\n" + "\n".join(found)


def test_the_maker_marks_hold_this_copys_own_name_but_not_a_test_copys(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    def named(name):
        subprocess.run(["git", "-C", str(tmp_path), "config", "user.name", name], check=True)
        return msb.personal_marks(tmp_path)
    assert "Local Person" in named("Local  Person")
    for name in msb.TEST_COPY_NAMES:
        assert name not in named(name)


def test_a_name_in_a_workbook_cell_is_found(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    for where in ("cell", "comment"):
        book = openpyxl.Workbook()
        if where == "cell":
            book.active["B2"] = "Prepared by Local Person"
        else:
            book.active["A1"] = "a figure"
            book.active["A1"].comment = openpyxl.comments.Comment("checked", "Local Person")
        book.save(tmp_path / f"{where}.xlsx")
        assert msb.marks_in(msb.readable_text(tmp_path / f"{where}.xlsx"), ["Local Person"]) == ["Local Person"], where
    clean = openpyxl.Workbook()
    clean.active["A1"] = "Crack spread"
    clean.save(tmp_path / "clean.xlsx")
    assert msb.marks_in(msb.readable_text(tmp_path / "clean.xlsx"), ["Local Person"]) == []
