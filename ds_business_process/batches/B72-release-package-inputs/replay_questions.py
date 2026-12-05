"""Run every registered competency query against the reviewed package graphs."""

from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys

from rdflib import Dataset, Graph, URIRef

import build_index

PROJECT = Path(__file__).resolve().parents[2]
REGRESSION = PROJECT / "regression"
sys.path.insert(0, str(PROJECT / "validation"))
from dsbp_checks import competency_questions  # noqa: E402


def validate_query_coverage(cases, regression):
    counts = Counter(query for case in cases.values() for query in case["queries"])
    queries = {path.stem for path in (regression / "queries").glob("*.rq")}
    answers = {path.stem for path in (regression / "answers").glob("*.csv")}
    differences = {
        "unassigned queries": queries - counts.keys(),
        "unknown queries": counts.keys() - queries,
        "duplicate assignments": {name for name, count in counts.items() if count > 1},
        "missing answers": queries - answers,
        "answers without queries": answers - queries,
    }
    problems = [f"{kind}: {', '.join(sorted(names))}" for kind, names in differences.items() if names]
    if not counts or problems:
        raise ValueError("\n".join(problems) or "The regression needs at least one query.")


def scoped_graph(case, modules):
    named = case.get("named_modules", [])
    graph = Dataset() if named else Graph()
    data = graph.default_graph if named else graph
    for module in case["modules"]:
        data += modules[module]
    for module in named:
        context = graph.graph(URIRef(build_index.MODULE_NAMESPACE + module))
        context += modules[module]
    for path in case.get("fixtures", []):
        fixture = PROJECT / path
        if not fixture.resolve().is_relative_to(PROJECT) or not fixture.is_file():
            raise ValueError(f"Expected a project fixture: {path}")
        data.parse(fixture, format="turtle")
    return graph


def run(release, index_path, *, preview=False):
    selection = build_index.verify_reviewed_index(release, index_path, allow_preview=preview)
    if set(selection["modules"]) != build_index.MODULES:
        raise ValueError("Competency replay needs the complete module selection.")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=PROJECT, text=True).strip()
    if selection["commit"] != commit:
        raise ValueError("The package index must identify this source commit and its regression cases.")
    dirty = subprocess.check_output(
        ["git", "status", "--porcelain", "--untracked-files=all", "--", "ds_business_process", "skills"],
        cwd=PROJECT.parent, text=True,
    )
    if dirty:
        raise ValueError("Commit the regression cases and project files before replay.")
    modules = {
        row["module"]: Graph().parse(release / row["path"], format="turtle")
        for row in selection["inputs"]
    }
    cases = json.loads((REGRESSION / "cases.json").read_bytes())
    validate_query_coverage(cases, REGRESSION)
    failures = []
    count = 0
    for name, case in cases.items():
        questions = case["queries"]
        problems = competency_questions(
            scoped_graph(case, modules), REGRESSION / "queries", REGRESSION / "answers", questions
        )
        count += len(questions)
        failures.extend(problems)
        if problems:
            print(f"{name}: " + "\n".join(problems), file=sys.stderr)
        else:
            print(f"{name}: {len(questions)} passed", flush=True)
    if failures:
        raise ValueError(f"{len(failures)} competency replay findings.")
    print(f"{count} competency queries passed on {commit}.")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--release-tree", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--preview", action="store_true")
    options = parser.parse_args()
    try:
        run(options.release_tree, options.index, preview=options.preview)
    except (KeyError, OSError, ValueError) as error:
        raise SystemExit(str(error)) from error
