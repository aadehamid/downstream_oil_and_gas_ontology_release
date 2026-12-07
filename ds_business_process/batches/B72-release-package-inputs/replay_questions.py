"""Inspect or verify registered competency queries against the selected package graphs."""

from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

from pyshacl import validate
from rdflib import Dataset, Graph, URIRef
from rdflib.exceptions import ParserError
from rdflib.namespace import OWL, RDF, RDFS, SKOS
from rdflib.plugins.parsers.notation3 import BadSyntax

import build_index

PROJECT = Path(__file__).resolve().parents[2]
REGRESSION = PROJECT / "regression"
sys.path.insert(0, str(PROJECT / "validation"))
from dsbp_checks import (  # noqa: E402
    competency_questions, fixture_defects, query_rows, question_graph, read_answer, valid_fixture_namespace,
)


def project_fixture(value):
    if not isinstance(value, str) or not value.strip() or Path(value).is_absolute():
        raise ValueError(f"Expected a project-relative fixture file: {value!r}")
    fixture = PROJECT / value
    if not fixture.is_file() or not fixture.resolve().is_relative_to(PROJECT):
        raise ValueError(f"Expected a project fixture file: {value}")
    return fixture


def fixture_namespace(case):
    if "local_fixture_namespace" not in case:
        return None
    namespace = case["local_fixture_namespace"]
    if not valid_fixture_namespace(namespace) or not case.get("fixtures"):
        raise ValueError("A local fixture needs a dedicated example namespace and fixture file.")
    return namespace


def validate_query_coverage(cases, regression):
    counts = Counter(query for case in cases.values() for query in case["queries"])
    queries = {path.stem for path in (regression / "queries").glob("*.rq")}
    answers = {path.stem for path in (regression / "answers").glob("*.csv")}
    controls = set()
    for name, case in cases.items():
        if set(case.get("default_graph_shapes", ())) - set(case.get("modules", ())):
            raise ValueError(f"{name}: shapes need their module in the default graph.")
        fixture_namespace(case)
        if "fixtures" in case and not isinstance(case["fixtures"], list):
            raise ValueError(f"{name}: fixtures must be a list of project paths.")
        for fixture in case.get("fixtures", ()):
            project_fixture(fixture)
        if "draft_negative_examples" in case:
            if not case.get("local_fixture_namespace") or len(case.get("fixtures", ())) != 1 or len(
                case.get("default_graph_shapes", ())
            ) != 1 or case.get("named_modules"):
                raise ValueError(f"{name}: a specialist draft case needs one local fixture and one module's shapes.")
            project_fixture(case["draft_negative_examples"])
            paths = {case["fixtures"][0], case["draft_negative_examples"]}
            paths.update(f"regression/{folder}/{question}.{extension}"
                         for folder, extension in (("queries", "rq"), ("answers", "csv"))
                         for question in case["queries"])
            digests = case.get("draft_replay_sha256")
            if not isinstance(digests, dict) or set(digests) != paths:
                raise ValueError(f"{name}: record one digest for every approved draft question, answer and fixture.")
        elif "draft_replay_sha256" in case:
            raise ValueError(f"{name}: specify the approved negative examples for the draft.")
        declared_controls = case.get("empty_result_controls", {})
        if not isinstance(declared_controls, dict):
            raise ValueError(f"{name}: empty_result_controls must map queries to fixture paths.")
        for query, fixture in declared_controls.items():
            if query not in case["queries"]:
                raise ValueError(f"{name}: invalid empty-result control for {query}.")
            project_fixture(fixture)
            controls.add(query)
    preparations = {path.stem for path in (regression / "preparations").glob("*.rq")}
    control_answers = {path.stem for path in (regression / "control-answers").glob("*.csv")}
    differences = {
        "unassigned queries": queries - counts.keys(),
        "unknown queries": counts.keys() - queries,
        "duplicate assignments": {name for name, count in counts.items() if count > 1},
        "missing answers": queries - answers,
        "answers without queries": answers - queries,
        "preparations without queries": preparations - queries,
        "missing control answers": controls - control_answers,
        "answers without controls": control_answers - controls,
    }
    problems = [f"{kind}: {', '.join(sorted(names))}" for kind, names in differences.items() if names]
    if not counts or problems:
        raise ValueError("\n".join(problems) or "The regression needs at least one query.")


def read_turtle(path):
    try:
        return Graph().parse(path, format="turtle")
    except (BadSyntax, ParserError) as error:
        raise ValueError(f"{path}: invalid Turtle ({error})") from error


def scoped_graph(case, modules, *, extra_fixtures=()):
    named = case.get("named_modules", [])
    graph = Dataset() if named else Graph()
    data = graph.default_graph if named else graph
    for module in case["modules"]:
        data += modules[module]
    for module in named:
        context = graph.graph(URIRef(build_index.MODULE_NAMESPACE + module))
        context += modules[module]
    fixtures = Graph()
    namespace = fixture_namespace(case)
    reference = data
    if namespace is not None and set(named) - set(case["modules"]):
        reference = Graph() + data
        for module in set(named) - set(case["modules"]):
            reference += modules[module]
    for path in (*case.get("fixtures", ()), *extra_fixtures):
        source = read_turtle(project_fixture(path))
        if namespace is not None:
            if problems := fixture_defects(source, reference, namespace):
                raise ValueError(f"{path}: " + "\n".join(problems))
        fixtures += source
    data += fixtures
    return graph


def checked_graph(case, modules, shapes):
    graph = scoped_graph(case, modules)
    data = graph.default_graph if isinstance(graph, Dataset) else graph
    for module in case.get("default_graph_shapes", ()):
        if shapes is None or module not in shapes:
            raise ValueError(f"Missing packaged shapes for {module}.")
        shape_graph = shapes[module]
        if "draft_negative_examples" in case:
            shape_graph = Graph() + shape_graph
        conforms, _, report = validate(data, shacl_graph=shape_graph, inference="none", advanced=True)
        if not conforms:
            raise ValueError(f"{module}: competency graph violates the packaged shapes.\n{report}")
    return graph


def check_draft_controls(case, modules, shapes):
    """Recheck the approved negative examples against the registered package."""
    if str(PROJECT.parent) not in sys.path:
        sys.path.insert(0, str(PROJECT.parent))
    from ds_business_process.intake import approval, check_module_draft

    module, = case["default_graph_shapes"]
    if shapes is None or module not in shapes:
        raise ValueError(f"Missing packaged shapes for {module}.")
    if module not in case["modules"] or module not in modules:
        raise ValueError(f"Missing module graph for {module}.")
    namespace = case["local_fixture_namespace"]
    base = Graph()
    for key in case["modules"]:
        base += modules[key]
    model = modules[module]
    shape_graph = Graph() + shapes[module]
    properties = {prop for kind in (OWL.ObjectProperty, OWL.DatatypeProperty) for prop in model.subjects(RDF.type, kind)}
    reachable = check_module_draft.validate_shape_scope(
        shape_graph, build_index.MODULE_NAMESPACE + module + "/",
        set(model.subjects()) - {URIRef(build_index.MODULE_NAMESPACE + module)}, properties
    )
    fixture_path, = case["fixtures"]
    negative_path = case["draft_negative_examples"]
    contents = {}
    for path, digest in case["draft_replay_sha256"].items():
        contents[path] = project_fixture(path).read_bytes()
        if sha256(contents[path]).hexdigest() != digest:
            raise ValueError(f"{path}: the replay file differs from the registered draft.")
    fixture = check_module_draft.turtle(contents[fixture_path], fixture_path)
    controls = json.loads(contents[negative_path], object_pairs_hook=approval.unique_fields)
    if not isinstance(controls, list) or not controls:
        raise ValueError("A specialist draft case needs at least one negative example.")
    check_module_draft.check_examples(base, fixture, shape_graph, controls, namespace, reachable)
    for question in case["queries"]:
        check_module_draft.local_query(contents[f"regression/queries/{question}.rq"].decode("utf-8"))


def case_findings(case, modules, regression, *, shapes=None):
    queries = regression / "queries"
    answers = regression / "answers"
    control_answers = regression / "control-answers"
    if "draft_negative_examples" in case:
        check_draft_controls(case, modules, shapes)
    graph = checked_graph(case, modules, shapes)
    findings = []
    controlled = set()
    for question, fixture in case.get("empty_result_controls", {}).items():
        head, rows = read_answer(answers / f"{question}.csv")
        _, violations = read_answer(control_answers / f"{question}.csv")
        if not head or rows or not violations:
            findings.append(f"{question}: expected a header-only release answer and a nonempty control answer.")
            continue
        control = scoped_graph(case, modules, extra_fixtures=(fixture,))
        problems = competency_questions(control, queries, control_answers, [question])
        if problems:
            findings.extend(f"Control for {question}: {problem}" for problem in problems)
        else:
            controlled.add(question)
    return findings + competency_questions(graph, queries, answers, case["queries"],
                                           control_checked=frozenset(controlled))


def query_description(text):
    comments = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#"):
            comments.append(line[1:].strip())
        elif comments or not line.upper().startswith(("PREFIX ", "BASE ")):
            break
    return " ".join(filter(None, comments))


def show_question(graph, path, limit):
    if limit < 0:
        raise ValueError("The row limit must be non-negative.")
    descriptions = list(graph.graphs()) if isinstance(graph, Dataset) else [graph]

    def display(value):
        if value is None:
            return "-"
        if isinstance(value, URIRef):
            for predicate in (SKOS.prefLabel, RDFS.label):
                labels = {str(label) for data in descriptions for label in data.objects(value, predicate)}
                if labels:
                    return next(iter(labels)) if len(labels) == 1 else str(value)
        return str(value)

    text = path.read_text(encoding="utf-8")
    try:
        columns, results = query_rows(question_graph(graph, path).query(text))
        rows = list(results)
    except Exception as error:  # The query engine can raise parser, algebra and evaluation errors.
        raise ValueError(f"{path.name}: {type(error).__name__}: {error}") from error
    print(query_description(text) or path.stem)
    print(f"{len(rows)} row(s)")
    print("  " + " | ".join(columns))
    for row in rows[:limit]:
        print("  " + " | ".join(display(value) for value in row))


def run(release, index_path, *, preview=False, question=None, limit=20):
    if question is not None and not question.strip():
        raise ValueError("Provide a nonempty query name.")
    if limit < 0:
        raise ValueError("The row limit must be non-negative.")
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
        row["module"]: read_turtle(release / row["path"])
        for row in selection["inputs"]
    }
    cases = json.loads((REGRESSION / "cases.json").read_bytes())
    validate_query_coverage(cases, REGRESSION)
    shape_modules = {
        module for case in cases.values() if question is None or question in case["queries"]
        for module in case.get("default_graph_shapes", ())
    }
    shapes = {
        module: read_turtle(release / selection["packageRecords"][module]["shapes"]["path"])
        for module in shape_modules
    }
    if question is not None:
        for case in cases.values():
            if question in case["queries"]:
                if "draft_negative_examples" in case:
                    check_draft_controls(case, modules, shapes)
                show_question(checked_graph(case, modules, shapes),
                              REGRESSION / "queries" / f"{question}.rq", limit)
                return
        raise ValueError(f"Unknown question {question!r}. Use --list to see registered questions.")
    failures = []
    count = 0
    for name, case in cases.items():
        questions = case["queries"]
        problems = case_findings(case, modules, REGRESSION, shapes=shapes)
        count += len(questions)
        failures.extend(problems)
        if problems:
            print(f"{name}: " + "\n".join(problems), file=sys.stderr)
        else:
            print(f"{name}: {len(questions)} passed", flush=True)
    if failures:
        raise ValueError(f"{len(failures)} competency replay findings.")
    print(f"{count} competency queries passed on {commit}.")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--release-tree", type=Path)
    parser.add_argument("--index", type=Path)
    parser.add_argument("--preview", action="store_true")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--list", action="store_true", help="list registered queries without opening a package")
    mode.add_argument("--question", help="show the answer to one registered query")
    parser.add_argument("--limit", type=int, help="maximum number of rows to display with --question (default 20)")
    options = parser.parse_args()
    if options.question is not None and not options.question.strip():
        parser.error("--question needs a nonempty query name.")
    if options.limit is not None and (options.question is None or options.limit < 0):
        parser.error("--limit needs --question and a non-negative integer.")
    if options.list:
        if options.release_tree or options.index or options.preview:
            parser.error("--list reads the checkout. Omit the package options.")
        cases = json.loads((REGRESSION / "cases.json").read_bytes())
        validate_query_coverage(cases, REGRESSION)
        for name in sorted(query for case in cases.values() for query in case["queries"]):
            description = query_description((REGRESSION / "queries" / f"{name}.rq").read_text(encoding="utf-8"))
            print(f"{name}  {description}" if description else name)
        return
    if not options.release_tree or not options.index:
        parser.error("Provide --release-tree and --index, or use --list.")
    run(options.release_tree, options.index, preview=options.preview, question=options.question,
        limit=20 if options.limit is None else options.limit)


if __name__ == "__main__":
    try:
        main()
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError) as error:
        raise SystemExit(str(error)) from error
