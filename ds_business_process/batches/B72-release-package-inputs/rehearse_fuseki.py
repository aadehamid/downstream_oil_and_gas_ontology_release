"""Rehearse the release against a fresh, in-memory Fuseki instance."""

import argparse
from contextlib import contextmanager
import csv
import io
from hashlib import file_digest
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from build_index import MODULE_NAMESPACE, operator_directory, protect_output_paths
from load_fuseki import PROJECT, STORE_ERRORS, committed_files, local_store, operate, release_dataset

JAR_SHA256 = "2c92c598e65ab69d99820052e05f4277ed1d77980a8845f87545ad35b71a76ee"


def query(url, sparql, *, timeout=10, **params):
    body = urlencode(dict(params, query=sparql)).encode()
    headers = {"Accept": "application/sparql-results+json",
               "Content-Type": "application/x-www-form-urlencoded"}
    with urlopen(Request(url, data=body, headers=headers), timeout=timeout) as response:
        return json.load(response)


def wait_until_ready(server, url):
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        if server.poll() is not None:
            raise ValueError(f"Fuseki stopped during startup with exit {server.returncode}.")
        try:
            if query(url, "ASK {}", timeout=1)["boolean"] is True:
                return
        except STORE_ERRORS:
            pass
        time.sleep(0.5)
    raise ValueError("The throwaway Fuseki dataset did not answer.")


def stop_server(server):
    if server.poll() is None:
        server.terminate()
        try:
            server.wait(timeout=15)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait()
    print(json.dumps({"stopped_pid": server.pid}), flush=True)


def save_report(work, name, report, *, commit, preview, action):
    identity = {"commit": commit, "preview": preview, "action": action}
    for key, expected in identity.items():
        if key in report and (type(report[key]) is not type(expected) or report[key] != expected):
            raise ValueError(f"Fuseki {name} report conflicts with the observed {key}.")
    with (work / f"{name}.json").open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(report | identity, stream, indent=2)
        stream.write("\n")


def check_core_taxonomy(url, expected, commit):
    question = "ds_business_process/regression/queries/q01a-children.rq"
    answer = "ds_business_process/regression/answers/q01a-children.csv"
    files = committed_files(commit, (question, answer))
    expected_rows = list(csv.DictReader(io.StringIO(files[answer].decode("utf-8"))))
    graphs = {quad.graph_name.value for quad in expected}
    prefix = MODULE_NAMESPACE + "core/"
    [core_graph] = [name for name in graphs if name.startswith(prefix) and "/" not in name[len(prefix):]]
    result = query(url, files[question].decode("utf-8"), **{"default-graph-uri": core_graph})
    fields = result["head"]["vars"]
    rows = [{key: item[key]["value"] if key in item else "" for key in fields}
            for item in result["results"]["bindings"]]
    key = lambda row: tuple(row[name] for name in fields)
    if sorted(rows, key=key) != sorted(expected_rows, key=key):
        raise ValueError("The live Core taxonomy question differs from its saved answer.")
    return len(rows)


def verify_jar(jar):
    with jar.open("rb") as file:
        if file_digest(file, "sha256").hexdigest() != JAR_SHA256:
            raise ValueError("The Fuseki jar hash differs from the pinned Jena Fuseki 6.2.0 download.")


@contextmanager
def disposable_server(jar, work):
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    name = "dsbp-test-" + secrets.token_hex(8)
    url = f"http://127.0.0.1:{port}/{name}"
    command = ["java", "-jar", str(jar.resolve()), "--mem", "--update", "--localhost",
               "--port", str(port), f"/{name}"]
    print(json.dumps({"jar_sha256": JAR_SHA256, "dataset": name, "port": port}), flush=True)
    log_path = work / "fuseki.log"
    environment = dict(os.environ, FUSEKI_BASE=str(work / "runtime"))
    with log_path.open("xb") as log:
        server = subprocess.Popen(command, cwd=work, env=environment, stdout=log, stderr=subprocess.STDOUT)
        try:
            wait_until_ready(server, url + "/query")
            yield url
        finally:
            failing = sys.exc_info()[0] is not None
            try:
                stop_server(server)
            except (OSError, subprocess.SubprocessError) as error:
                if not failing:
                    raise
                print(f"Fuseki shutdown also failed: {error}", file=sys.stderr)


def rehearse(args):
    protected = [args.index, args.jar]
    protect_output_paths([args.work], protected, args.bundle)
    protect_output_paths([args.work], protected, PROJECT.parent)
    work = operator_directory(args.work.parent) / args.work.name
    verify_jar(args.jar)
    expected, commit, rdfstore = release_dataset(args.bundle, args.index, preview=args.preview)
    work.mkdir()
    print(json.dumps({"commit": commit, "preview": args.preview}), flush=True)
    with disposable_server(args.jar, work) as url:
        store = local_store(url, rdfstore)
        try:
            for name, action, published in (("first-load", "load", True), ("check", "check", None),
                                            ("repeat-load", "load", False)):
                passed, report = operate(store, expected, action, rdfstore)
                save_report(work, name, report, commit=commit, preview=args.preview, action=action)
                print(json.dumps({"step": name, "passed": passed, "actual_quads": report.get("actual_quads"),
                                  "published": report.get("published")}), flush=True)
                if not passed or report.get("published") is not published:
                    raise ValueError(f"Fuseki {name} failed. Read {name}.json.")
            rows = check_core_taxonomy(store.query_url, expected, commit)
            print(json.dumps({"question": "q01a-children", "matched_rows": rows}), flush=True)
            passed, report = operate(store, expected, "reset", rdfstore)
            save_report(work, "reset", report, commit=commit, preview=args.preview, action="reset")
            found_any = query(store.query_url, "ASK { { ?s ?p ?o } UNION { GRAPH ?g { ?s ?p ?o } } "
                                              "UNION { GRAPH <urn:x-arq:DefaultGraph> { ?s ?p ?o } } }")["boolean"]
            if not passed or report.get("changed") is not True or found_any is not False:
                raise ValueError("Reset did not prove that it emptied the loaded dataset. Read reset.json.")
            print(json.dumps({"action": "reset", "actual_quads": 0, "passed": True}), flush=True)
        except rdfstore.BadInput as error:
            raise ValueError(str(error)) from error


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release-tree", dest="bundle", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--jar", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    try:
        rehearse(args)
    except (*STORE_ERRORS, subprocess.SubprocessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
