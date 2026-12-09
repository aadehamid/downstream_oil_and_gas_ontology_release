"""Check the reference wording and the unchanged process assignments."""
from collections import Counter
import csv
from pathlib import Path
import runpy
import subprocess
import sys

from rdflib import Graph, Literal
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import answer_rows, read_answer, require_public_bibliography


HERE = Path(__file__).resolve().parent
HISTORY = runpy.run_path(str(HERE.parent / "B233-enterprise-tax/test_enterprise_tax.py"))
RELEASE_FILES = HISTORY["B233_OUTPUTS"]
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
DS = BUILDER["DS"]
CONTINUOUS = BUILDER["CONTINUOUS"]


def b240_output(path):
    root = HERE.parents[2]
    commit = "7708bc66908764ad1e5eafbc90b487e499d72767"
    return subprocess.check_output(
        ["git", "--no-replace-objects", "show", f"{commit}:{path.relative_to(root)}"],
        cwd=root,
    )


def test_only_the_two_reviewed_terms_change():
    before = Graph().parse(data=HISTORY["b233_output"](RELEASE_FILES["--out"]), format="turtle")
    current = Graph().parse(data=b240_output(RELEASE_FILES["--out"]), format="turtle")
    rebuilt = Graph() + before
    approvals = BUILDER["apply_operating_mode"](rebuilt)
    assert isomorphic(current, rebuilt)
    assert set(before - current) == {
        (term, SKOS.definition, before.value(term, SKOS.definition, any=False))
        for term in BUILDER["DEFINITIONS"]
    }
    assert set(current.subject_objects(DS.operatingMode)) == set(before.subject_objects(DS.operatingMode))
    assert set(current.subject_objects(DS.cadence)) == set(before.subject_objects(DS.cadence))
    assert set(current.objects(DS.OperatingMode, SKOS.hasTopConcept)) == BUILDER["MODES"]
    assert len(set(current.subjects(DS.operatingMode, CONTINUOUS))) == 91
    for term in BUILDER["DEFINITIONS"]:
        for source in current.objects(term, DCTERMS.source):
            require_public_bibliography(current, source)
    old_approvals = set(HISTORY["b233_output"](RELEASE_FILES["--approved-out"]).decode().splitlines())
    assert set(b240_output(RELEASE_FILES["--approved-out"]).decode().splitlines()) == old_approvals | approvals


def test_question_reports_boundaries_and_excludes_provisional_assignments():
    regression = HERE.parents[1] / "regression"
    name = "q115-operating-mode-boundaries"
    query = (regression / "queries" / f"{name}.rq").read_text()
    columns, expected = read_answer(regression / "answers" / f"{name}.csv")
    graph = HISTORY["PREPARE_CORE"](Graph().parse(data=b240_output(RELEASE_FILES["--out"]), format="turtle"))
    got_columns, got = answer_rows(graph, query)
    assert columns == got_columns and len(expected) == 5 and Counter(expected) == Counter(got)

    with (HERE / "provisional-assignments.csv").open(newline="", encoding="utf-8") as stream:
        holds = {DS[f"process/{row['process_id']}"] for row in csv.DictReader(stream)}
    assert len(holds) == 17
    for process in holds:
        assert graph.value(process, DS.operatingMode, any=False) == CONTINUOUS

    graph.set((CONTINUOUS, SKOS.definition, Literal("Runs without stopping.", lang="en")))
    _, wrong = answer_rows(graph, query)
    assert len(wrong) == len(expected) and Counter(wrong) != Counter(expected)


def test_historical_core_outputs_reproduce_the_batch(tmp_path):
    outputs = {option: tmp_path / path.name for option, path in RELEASE_FILES.items()}
    args = [item for option, path in outputs.items() for item in (option, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    for option, output in outputs.items():
        assert output.read_bytes() == b240_output(RELEASE_FILES[option]), output.name
