"""Check the skip gate of ds_business_process/conftest.py on small synthetic test modules.

Each case copies conftest.py and migration_map.py into a temporary tree whose migration folder holds only the tracked
receipt (a copy without the map), writes one test module, and runs pytest on it in a subprocess. Only a failure with
evidence that it needed a map file may become a skip.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

DSBP = Path(__file__).resolve().parents[1]
MISSING = "ds_business_process/migration/core-process-map.csv"


def run(tmp_path, source, *, with_map=False, other=None):
    """Run pytest on one test module in a synthetic copy; return its exit code and its outcome counts."""
    root = tmp_path / "copy"
    (root / "ds_business_process/validation").mkdir(parents=True)
    shutil.copy(DSBP / "conftest.py", root / "ds_business_process/conftest.py")
    shutil.copy(DSBP / "validation/migration_map.py", root / "ds_business_process/validation/migration_map.py")
    shutil.copy(DSBP / "validation/migration-map-names.sha256",
                root / "ds_business_process/validation/migration-map-names.sha256")
    folder = root / "ds_business_process/migration"
    folder.mkdir()
    (folder / "skills-source.json").write_text("{}\n", encoding="utf-8")
    if with_map:
        (folder / "core-approved.txt").write_text("approved\n", encoding="utf-8")
    test = root / "ds_business_process/checks/test_case.py"
    test.parent.mkdir()
    test.write_text(textwrap.dedent(source), encoding="utf-8")
    if other is not None:
        (test.parent / "test_other.py").write_text(textwrap.dedent(other), encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "no:xdist", "-p", "no:randomly",
         "--rootdir", str(root), str(test.parent)], cwd=root, capture_output=True, text=True)
    counts = {kind: int(n) for n, kind in re.findall(r"(\d+) (passed|failed|skipped|errors?)\b", result.stdout)}
    return result.returncode, counts, result.stdout


def test_a_map_read_skips(tmp_path):
    code, counts, out = run(tmp_path, f"""
        def test_reads_the_map():
            open("{MISSING}").read()
    """)
    assert (code, counts) == (0, {"skipped": 1}), out
    assert "1 tests skipped because this copy lacks the migration map" in out


def test_a_map_read_fails_where_the_map_exists(tmp_path):
    code, counts, out = run(tmp_path, f"""
        def test_reads_the_map():
            open("{MISSING}").read()
    """, with_map=True)
    assert (code, counts) == (1, {"failed": 1}), out


def test_a_failure_without_the_map_still_fails(tmp_path):
    code, counts, out = run(tmp_path, """
        def test_other():
            assert 1 + 1 == 3
    """)
    assert (code, counts) == (1, {"failed": 1}), out


def test_a_failure_that_quotes_a_map_path_still_fails(tmp_path):
    code, counts, out = run(tmp_path, f"""
        import pytest

        def test_assertion_names_the_path():
            path = "{MISSING}"
            assert path == "elsewhere", f"wrong path {{path}}"

        def test_error_names_another_trees_map_path(tmp_path):
            raise ValueError(f"No such file: {{tmp_path}}/{MISSING}")

        def test_the_folder_alone_is_named():
            raise ValueError("see ds_business_process/migration/ for the map")
    """)
    assert (code, counts) == (1, {"failed": 3}), out


def test_a_receipt_read_or_a_listing_then_a_failure_still_fails(tmp_path):
    code, counts, out = run(tmp_path, """
        from pathlib import Path

        import migration_map

        def test_reads_the_receipt():
            Path("ds_business_process/migration/skills-source.json").read_text()
            assert False, "unrelated"

        def test_lists_the_folder():
            assert migration_map.files() == set()
            assert False, "unrelated"
    """)
    assert (code, counts) == (1, {"failed": 2}), out


def test_an_import_time_map_read_skips(tmp_path):
    code, counts, out = run(tmp_path, f"""
        TABLE = open("{MISSING}").read()

        def test_uses_the_table():
            assert TABLE
    """, other="""
        def test_runs():
            assert True
    """)
    assert (code, counts) == (0, {"passed": 1, "skipped": 1}), out
    assert "1 test modules skipped because this copy lacks the migration map" in out


def test_an_import_time_failure_without_a_map_read_is_still_an_error(tmp_path):
    code, counts, out = run(tmp_path, """
        TABLE = open("ds_business_process/other/table.csv").read()

        def test_uses_the_table():
            assert TABLE
    """)
    assert code == 2 and counts == {"error": 1}, out


def test_a_regressed_guard_message_still_fails(tmp_path):
    code, counts, out = run(tmp_path, f"""
        import pytest

        def test_guard_message():
            with pytest.raises(ValueError, match="neither the selected commit nor this checkout holds it"):
                raise ValueError("This source patch needs the map: {MISSING}")
    """)
    assert (code, counts) == (1, {"failed": 1}), out


def test_a_failed_command_that_lacked_a_map_file_skips(tmp_path):
    code, counts, out = run(tmp_path, f"""
        import subprocess
        import sys

        def test_builder():
            subprocess.run([sys.executable, "-c", "open('{MISSING}')"], check=True)

        def test_builder_captured():
            subprocess.run([sys.executable, "-c", "open('{MISSING}')"], check=True, capture_output=True)

        def test_builder_that_passes_but_prints_a_map_path():
            subprocess.run([sys.executable, "-c", "print('{MISSING}')"], check=True)
            assert False, "unrelated"
    """)
    assert (code, counts) == (1, {"failed": 1, "skipped": 2}), out


def test_printed_map_text_before_an_unrelated_failed_command_still_fails(tmp_path):
    code, counts, out = run(tmp_path, f"""
        import subprocess
        import sys

        def test_prints_then_fails_a_captured_command():
            print("{MISSING}")
            subprocess.run([sys.executable, "-c", "raise SystemExit(3)"], check=True, capture_output=True)

        def test_a_passing_command_prints_then_another_fails():
            subprocess.run([sys.executable, "-c", "print('{MISSING}')"], check=True)
            subprocess.run([sys.executable, "-c", "raise SystemExit(3)"], check=True, capture_output=True)
    """)
    assert (code, counts) == (1, {"failed": 2}), out


def test_only_a_missing_file_error_counts_by_its_text(tmp_path):
    code, counts, out = run(tmp_path, f"""
        def test_existence_check_then_missing_file_error():
            raise FileNotFoundError("approved list {MISSING} does not exist")

        def test_other_error_quotes_a_map_path():
            raise ValueError("bad row in {MISSING}")

        def test_another_os_error_quotes_a_map_path():
            raise PermissionError("cannot stat {MISSING}: unrelated disk problem")

        def test_a_dot_dot_path_is_not_a_map_file():
            raise FileNotFoundError("ds_business_process/migration/../missing-elsewhere.csv")

        def test_the_receipt_at_the_end_of_a_sentence_is_not_a_map_file():
            raise FileNotFoundError("cannot open ds_business_process/migration/skills-source.json.")

        def test_a_dot_file_is_not_a_map_file():
            raise FileNotFoundError("ds_business_process/migration/.DS_Store")

        def test_a_map_file_at_the_end_of_a_sentence_still_counts():
            raise FileNotFoundError("cannot open {MISSING}.")
    """)
    assert (code, counts) == (1, {"failed": 5, "skipped": 2}), out


def test_a_missing_file_phrase_and_a_map_path_in_different_streams_still_fail(tmp_path):
    code, counts, out = run(tmp_path, f"""
        import subprocess
        import sys

        def test_split_streams():
            subprocess.run([sys.executable, "-c",
                            "import sys; print('Error: key not found', end=''); "
                            "sys.stderr.write(' in {MISSING}'); sys.exit(1)"], check=True, capture_output=True)
    """)
    assert (code, counts) == (1, {"failed": 1}), out


def test_a_map_path_on_stderr_before_an_unrelated_uncaptured_failure_still_fails(tmp_path):
    code, counts, out = run(tmp_path, f"""
        import subprocess
        import sys

        def test_writes_the_path_then_fails_a_command():
            sys.stderr.write("{MISSING}\\n")
            subprocess.run([sys.executable, "-c", "raise SystemExit(3)"], check=True)

        def test_a_passing_child_writes_the_path_then_another_fails():
            subprocess.run([sys.executable, "-c", "import sys; sys.stderr.write('{MISSING}')"], check=True)
            subprocess.run([sys.executable, "-c", "raise SystemExit(3)"], check=True)
    """)
    assert (code, counts) == (1, {"failed": 2}), out


def test_missing_content_in_a_map_file_is_not_a_missing_map_file(tmp_path):
    code, counts, out = run(tmp_path, f"""
        import subprocess
        import sys

        def checker(message):
            subprocess.run([sys.executable, "-c", f"import sys; sys.stderr.write({{message!r}}); sys.exit(1)"],
                           check=True, capture_output=True)

        def test_content_not_found():
            checker("IRI not found in {MISSING}")

        def test_file_does_not_exist():
            checker("map {MISSING} does not exist")
    """)
    assert (code, counts) == (1, {"failed": 1, "skipped": 1}), out


def test_a_file_not_found_error_about_map_content_still_fails(tmp_path):
    code, counts, out = run(tmp_path, f"""
        def test_iri_not_found_in_the_map():
            raise FileNotFoundError("IRI not found in {MISSING}")

        def test_column_does_not_exist_in_the_map():
            raise FileNotFoundError("column IRI does not exist in {MISSING}")

        def test_cannot_open_the_map():
            raise FileNotFoundError("cannot open {MISSING}.")

        def test_approved_list_does_not_exist():
            raise FileNotFoundError("approved list {MISSING} does not exist")
    """)
    assert (code, counts) == (1, {"failed": 2, "skipped": 2}), out


def test_a_name_that_never_was_a_map_file_does_not_count(tmp_path):
    code, counts, out = run(tmp_path, """
        import subprocess
        import sys

        def test_misspelt_map_name_then_a_failed_command():
            sys.stderr.write("diagnostic: ds_business_process/migration/core-process-mapp.csv does not exist\\n")
            subprocess.run([sys.executable, "-c", "raise SystemExit(3)"], check=True)

        def test_misspelt_map_name_in_a_file_not_found_error():
            raise FileNotFoundError("ds_business_process/migration/core-process-mapp.csv")
    """)
    assert (code, counts) == (1, {"failed": 2}), out


def test_traceback_lines_and_opened_names_are_judged_like_the_error(tmp_path):
    code, counts, out = run(tmp_path, f"""
        import subprocess
        import sys

        def command(message):
            subprocess.run([sys.executable, "-c", f"raise FileNotFoundError({{message!r}})"],
                           check=True, capture_output=True)

        def test_traceback_about_map_content():
            command("IRI not found in {MISSING}")

        def test_traceback_about_a_missing_map_file():
            command("approved list {MISSING} does not exist")

        def test_opening_a_misspelt_map_name():
            open("ds_business_process/migration/core-process-mapp.csv")

        def test_error_with_a_misspelt_map_name_as_its_file():
            raise FileNotFoundError(2, "No such file", "ds_business_process/migration/core-process-mapp.csv")
    """)
    assert (code, counts) == (1, {"failed": 3, "skipped": 1}), out


def test_a_plain_path_that_looks_like_a_glob_is_not_a_pattern(tmp_path):
    code, counts, out = run(tmp_path, """
        def test_open_brackets():
            try:
                open("ds_business_process/migration/not-a-map[1].csv")
            except OSError:
                pass
            assert 1 + 1 == 3

        def test_open_star():
            try:
                open("ds_business_process/migration/not-a-map*.csv")
            except OSError:
                pass
            assert 1 + 1 == 3

        def test_error_with_a_bracketed_file():
            raise FileNotFoundError(2, "No such file or directory", "ds_business_process/migration/not-a-map[1].csv")
    """)
    assert (code, counts) == (1, {"failed": 3}), out


def test_a_guarded_import_time_map_read_does_not_skip_the_module(tmp_path):
    code, counts, out = run(tmp_path, f"""
        try:
            TABLE = open("{MISSING}").read()
        except OSError:
            TABLE = ""

        def test_unrelated():
            assert 1 + 1 == 3
    """)
    assert (code, counts) == (1, {"failed": 1}), out


def test_a_glob_or_listing_of_map_files_skips(tmp_path):
    code, counts, out = run(tmp_path, """
        import glob
        import os
        from pathlib import Path

        FOLDER = Path("ds_business_process/migration")

        def test_path_glob():
            assert list(FOLDER.glob("*-files.csv"))

        def test_glob_module():
            assert glob.glob("ds_business_process/migration/*.csv")

        def test_listing_the_folder_then_failing_still_fails():
            assert len(os.listdir(FOLDER)) == 5
    """)
    assert (code, counts) == (1, {"failed": 1, "skipped": 2}), out


def test_no_summary_line_when_nothing_was_skipped(tmp_path):
    code, counts, out = run(tmp_path, """
        def test_passes():
            pass
    """)
    assert (code, counts) == (0, {"passed": 1}), out
    assert "skipped because this copy lacks the migration map" not in out


def test_a_command_handed_a_map_file_skips_but_one_handed_the_receipt_fails(tmp_path):
    code, counts, out = run(tmp_path, f"""
        import subprocess
        import sys

        def run(path):
            return subprocess.run([sys.executable, "-c", "import sys; open(sys.argv[1])", path], capture_output=True)

        def test_checker_given_the_map():
            assert run("{MISSING}").returncode == 0

        def test_checker_given_the_receipt():
            assert run("ds_business_process/migration/skills-source.json").returncode == 1
    """)
    assert (code, counts) == (1, {"failed": 1, "skipped": 1}), out


def test_a_module_fixture_error_skips_each_of_its_tests(tmp_path):
    code, counts, out = run(tmp_path, f"""
        import pytest

        @pytest.fixture(scope="module")
        def table():
            return open("{MISSING}").read()

        @pytest.mark.parametrize("n", [1, 2, 3])
        def test_uses_the_table(table, n):
            assert table
    """)
    assert (code, counts) == (0, {"skipped": 3}), out


def test_the_run_exits_1_when_a_real_failure_is_among_skips(tmp_path):
    code, counts, out = run(tmp_path, f"""
        def test_reads_the_map():
            open("{MISSING}").read()

        def test_real_failure():
            assert 2 == 3
    """)
    assert (code, counts) == (1, {"failed": 1, "skipped": 1}), out


def test_a_command_given_as_one_string_is_split_as_windows_quotes_it(request):
    # The loaded gate, not a second copy: loading it again would add a second audit hook to this process. pytest keeps
    # it as a plugin; sys.modules may not, since another conftest.py can take the module name "conftest".
    gate_file = Path(__file__).resolve().parents[1] / "conftest.py"
    gate = next(plugin for plugin in request.config.pluginmanager.get_plugins()
                if getattr(plugin, "__file__", None) and Path(plugin.__file__).resolve() == gate_file)
    line = '"C:\\Program Files\\python.exe" check.py --map ds_business_process/migration/core-process-map.csv'
    assert gate._command_parts(line) == [
        "C:\\Program Files\\python.exe", "check.py", "--map", "ds_business_process/migration/core-process-map.csv"]
    assert gate._command_parts(["a", 1, b"b"]) == ["a", b"b"]
    assert gate._command_parts("x.exe ' --map p") == ["x.exe ' --map p"]  # a lone quote: kept whole, no error
