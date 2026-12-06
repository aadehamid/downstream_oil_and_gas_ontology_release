"""Rehearse the release against a fresh, in-memory Fuseki instance."""

import argparse
import csv
from hashlib import file_digest
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from build_index import MODULE_NAMESPACE
from load_fuseki import PROJECT, local_store, operate, release_dataset

JAR_SHA256 = "2c92c598e65ab69d99820052e05f4277ed1d77980a8845f87545ad35b71a76ee"


def query(url, sparql, **params):
    body = urlencode(dict(params, query=sparql)).encode()
    headers = {"Accept": "application/sparql-results+json",
               "Content-Type": "application/x-www-form-urlencoded"}
    with urlopen(Request(url, data=body, headers=headers), timeout=10) as response:
        return json.load(response)


def wait_until_ready(server, url):
    for _ in range(60):
        if server.poll() is not None:
            raise ValueError(f"Fuseki stopped during startup with exit {server.returncode}.")
        try:
            if query(url, "ASK {}")["boolean"]:
                return
        except (URLError, TimeoutError):
            time.sleep(0.5)
    raise ValueError("The throwaway Fuseki dataset did not answer.")


def check_core_taxonomy(url, expected):
    query_path = PROJECT / "regression/queries/q01a-children.rq"
    with (PROJECT / "regression/answers/q01a-children.csv").open(newline="", encoding="utf-8") as stream:
        expected_rows = list(csv.DictReader(stream))
    graphs = {quad.graph_name.value for quad in expected}
    prefix = MODULE_NAMESPACE + "core/"
    [core_graph] = [name for name in graphs if name.startswith(prefix) and "/" not in name[len(prefix):]]
    result = query(url, query_path.read_text(encoding="utf-8"), **{"default-graph-uri": core_graph})
    fields = result["head"]["vars"]
    rows = [{key: item[key]["value"] if key in item else "" for key in fields}
            for item in result["results"]["bindings"]]
    key = lambda row: tuple(row[name] for name in fields)
    if sorted(rows, key=key) != sorted(expected_rows, key=key):
        raise ValueError("The live Core taxonomy question differs from its saved answer.")
    return len(rows)


def rehearse(args):
    if args.bundle.resolve() in args.work.resolve().parents or PROJECT.parent in args.work.resolve().parents:
        raise ValueError("Use a new rehearsal directory outside the source checkout and package tree.")
    with args.jar.open("rb") as file:
        if file_digest(file, "sha256").hexdigest() != JAR_SHA256:
            raise ValueError("The Fuseki jar hash differs from the pinned Jena Fuseki 6.2.0 download.")
    expected, commit, rdfstore = release_dataset(args.bundle, args.index, preview=args.preview)
    args.work.mkdir()
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    name = "dsbp-test-" + secrets.token_hex(8)
    store = local_store(f"http://127.0.0.1:{port}/{name}", rdfstore)
    command = ["java", "-jar", str(args.jar.resolve()), "--mem", "--update", "--localhost",
               "--port", str(port), f"/{name}"]
    print(json.dumps({"commit": commit, "preview": args.preview, "jar_sha256": JAR_SHA256,
                      "dataset": name, "port": port}), flush=True)
    log_path = args.work / "fuseki.log"
    environment = dict(os.environ, FUSEKI_BASE=str(args.work.resolve() / "runtime"))
    with log_path.open("xb") as log:
        server = subprocess.Popen(command, cwd=args.work, env=environment, stdout=log, stderr=subprocess.STDOUT)
        try:
            wait_until_ready(server, store.query_url)
            for action in ("load", "check", "load"):
                passed, report = operate(store, expected, action, rdfstore)
                (args.work / f"{action}-{int(report.get('published', False))}.json").write_text(
                    json.dumps(report, indent=2) + "\n", encoding="utf-8")
                print(json.dumps({"action": action, "passed": passed,
                                  "actual_quads": report.get("actual_quads"),
                                  "published": report.get("published")}), flush=True)
                if not passed:
                    raise ValueError(f"Fuseki {action} failed. Read its JSON comparison.")
            rows = check_core_taxonomy(store.query_url, expected)
            print(json.dumps({"question": "q01a-children", "matched_rows": rows}), flush=True)
            passed, report = operate(store, expected, "reset", rdfstore)
            (args.work / "reset.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
            found_any = query(store.query_url, "ASK { { ?s ?p ?o } UNION { GRAPH ?g { ?s ?p ?o } } }")["boolean"]
            if not passed or found_any:
                raise ValueError("The independent SPARQL query found data after reset.")
            print(json.dumps({"action": "reset", "actual_quads": 0, "passed": True}), flush=True)
        finally:
            server.terminate()
            server.wait(timeout=15)
            print(json.dumps({"stopped_pid": server.pid}), flush=True)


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
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
