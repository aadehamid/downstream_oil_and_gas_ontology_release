"""Compare a Neo4j projection with the verified load report for an indexed package."""

from argparse import ArgumentParser
from contextlib import contextmanager
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

import build_index as indexer
from neo4j_model_lifecycle import TECHNICAL, expectation
from neo4j_observation import observe
from project_logical_model import plan
from rehearse_neo4j import checked_file, snapshot_inputs, snapshot_skill, verified_inputs

MANIFEST = "projection/projection-manifest.json"
LOGIN_KEYS = {"NEO4J_URI", "NEO4J_USERNAME", "NEO4J_PASSWORD", "NEO4J_DATABASE"}

def login_values(raw):
    values = {}
    for line in raw.decode("utf-8").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, sep, value = line.partition("=")
        if (not sep or key not in LOGIN_KEYS or key in values or not value or value != value.strip()
                or any(ord(char) < 32 for char in value)):
            raise ValueError("Use one nonempty value for each Neo4j login key.")
        values[key] = value
    if set(values) != LOGIN_KEYS or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", values["NEO4J_DATABASE"]):
        raise ValueError("Name the Neo4j database and provide all four login keys.")

    if values["NEO4J_DATABASE"].lower() == "system":
        raise ValueError("Choose a Neo4j data database.")

    try:
        address = urlsplit(values["NEO4J_URI"])
        port = address.port
        valid = (address.hostname and port != 0 and address.username is None and address.password is None
                 and not (address.path or address.query or address.fragment))
    except ValueError:
        valid = False
    if not valid or (address.scheme not in {"bolt+s", "neo4j+s"}
                     and not (address.scheme == "bolt" and address.hostname in {"localhost", "127.0.0.1", "::1"})):
        raise ValueError("Use a verified TLS Neo4j URI or a loopback Bolt URI without credentials or parameters.")
    return values


@contextmanager
def verified_selection(bundle, index, run, report_path, *, preview, stage_tags=False):
    bundle, run = map(indexer.operator_directory, (bundle, run))
    commit, config, outputs, skill, records = verified_inputs(bundle, index, run, preview=preview)
    manifest = checked_file(run, MANIFEST, outputs[MANIFEST])
    report = indexer.read_operator_file(report_path)
    with TemporaryDirectory(prefix="verified-neo4j-check-") as folder:
        scratch = Path(folder)
        snapshot_skill(bundle, scratch, skill, preview=preview)
        if stage_tags:
            snapshot_inputs(run, scratch, config, records)
            inferred = "projection/inferred.nt"
            inputs = {"files": config["files"], "config": config["projection_config"], "separator": config["separator"]}
            (scratch / "tag-inputs.json").write_text(json.dumps(inputs), encoding="utf-8")
            (scratch / "inferred.nt").write_bytes(checked_file(run, inferred, outputs[inferred]))
        yield scratch, manifest, report, commit, config["separator"], outputs


def read_login(path, bundle, run=None):
    protected = [bundle.resolve(), Path(__file__).resolve().parents[3]]
    if run is not None:
        protected.append(run.resolve())
    if any(indexer.selector.path_uses_root(path, root) for root in protected):
        raise ValueError("Keep Neo4j login settings outside the release, projection and source checkout.")
    return login_values(indexer.read_operator_file(path))


def check(bundle, index, run, report_path, *, preview=False, login_path=None,
          model_dataset=None, model_sha256=None, technical_dataset=None, technical_sha256=None):
    if preview and login_path is not None:
        raise ValueError("Use a marked preview only for a file-only plan.")
    if (model_dataset is None) != (model_sha256 is None):
        raise ValueError("Supply the model dataset and its reviewed SHA-256 together.")
    if (technical_dataset is None) != (technical_sha256 is None):
        raise ValueError("Supply the Technical Graph dataset and its reviewed SHA-256 together.")
    with verified_selection(bundle, index, run, report_path, preview=preview) as selected:
        scratch, manifest, report, commit, separator, outputs = selected
        model_expected = None
        if model_dataset is not None:
            model_plan = plan(bundle, index, model_dataset, model_sha256, preview=preview)
            if model_plan["source_commit"] != commit:
                raise ValueError("The RDF model and Neo4j projection use different source commits.")
            model_expected = expectation(model_plan)
        technical_expected = None
        if technical_dataset is not None:
            from project_technical_graph import verified_plans

            resolved_bundle, resolved_run = map(indexer.operator_directory, (bundle, run))
            technical, = verified_plans(resolved_bundle, index, resolved_run, commit, outputs,
                                        [(technical_dataset, technical_sha256)], preview=preview)
            technical_expected = expectation(technical, overlay=TECHNICAL)
        login = read_login(login_path, bundle, run) if login_path is not None else None
        return observe(scratch, manifest, report, commit=commit, separator=separator,
                       login=login, model_expected=model_expected, technical_expected=technical_expected)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--release-tree", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--projection", type=Path, required=True)
    parser.add_argument("--load-report", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--plan", action="store_true")
    mode.add_argument("--login", type=Path)
    parser.add_argument("--model-dataset", type=Path)
    parser.add_argument("--model-sha256")
    parser.add_argument("--technical-dataset", type=Path)
    parser.add_argument("--technical-sha256")
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    if args.preview and not args.plan:
        parser.error("Use --preview only for a file-only plan.")
    try:
        result = check(args.release_tree, args.index, args.projection, args.load_report,
                       preview=args.preview, login_path=args.login, model_dataset=args.model_dataset,
                       model_sha256=args.model_sha256, technical_dataset=args.technical_dataset,
                       technical_sha256=args.technical_sha256)
    except (ImportError, OSError, KeyError, TypeError, ValueError, SyntaxError) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(result, indent=2))
    overlays_match = all(
        dataset is None or result.get(key, {}).get("matches") is True
        for dataset, key in ((args.model_dataset, "modelOverlay"), (args.technical_dataset, "technicalOverlay"))
    )
    return 0 if result["planned"] or (result["matches"] and overlays_match) else 1


if __name__ == "__main__":
    raise SystemExit(main())
