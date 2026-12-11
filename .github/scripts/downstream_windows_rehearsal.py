"""Run the downstream store runbook on a disposable Windows runner."""

from contextlib import ExitStack, contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from zipfile import ZipFile


STEPS = {
    "check_store_rehearsal_setup.py": 0,
    "run_indexed_projection.py": 0,
    "rehearse_neo4j.py": 0,
    "rehearse_fuseki.py": 0,
    "rehearse_databricks.py": 0,
    "sync_store_reports.py": 1,
}
PREVIEW_INDEX_SHA256 = "26f3a8b7775433447fb53f89ecaf5669fb7f9cab734de5afcc61eac9529a1b52"
ISSUED_INDEX_SHA256 = "76f5edd0fe4288f203c1d088e19534ab98b141180d9189066e638c442c4b7d76"
EXPECTED_QUADS = 35615
REQUIRED_REPORTS = (
    "projection/indexed-projection.json",
    "neo4j/rehearsal.json",
    "neo4j/neo4j-source-check.json",
    "neo4j/neo4j-copy-check.json",
    "neo4j/projection/projection-report.json",
    "neo4j/projection/explore-report.json",
    "neo4j/projection/explore-report-target.json",
    "neo4j/walks.json",
    "fuseki/first-load.json",
    "fuseki/repeat-load.json",
    "fuseki/check.json",
    "fuseki/reset.json",
)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def recorded_commands(runbook):
    commands = {}
    for usage, body in re.findall(r"^```sh usage=(\S+)\n(.*?)^```$", runbook.read_text(encoding="utf-8"), re.M | re.S):
        name = Path(usage).name
        if name in STEPS:
            if name in commands:
                raise ValueError(f"Duplicate store runbook step: {name}")
            if body.count(" --preview\n") != 1:
                raise ValueError(f"Expected a documented preview option on {name}.")
            commands[name] = body.replace(" --preview\n", "\n")
    if list(commands) != list(STEPS):
        raise ValueError("The runbook store commands no longer match the rehearsal steps.")
    return commands


@contextmanager
def local_neo4j(archive, plugins, scratch, evidence, name, port):
    base = scratch / name
    with ZipFile(archive) as packaged:
        packaged.extractall(base)
    server = base / "neo4j-community-2025.06.2"
    address = f"127.0.0.1:{port}"
    config = [
        "server.default_listen_address=127.0.0.1",
        f"server.bolt.listen_address={address}",
        f"server.bolt.advertised_address={address}",
        "server.http.enabled=false",
        "server.https.enabled=false",
        "dbms.usage_report.enabled=false",
        "dbms.security.auth_enabled=true",
        "server.memory.heap.initial_size=256m",
        "server.memory.heap.max_size=512m",
        "server.memory.pagecache.size=128m",
    ]
    if plugins is not None:
        for name_in in ("apoc.jar", "neosemantics.jar"):
            shutil.copyfile(plugins / name_in, server / "plugins" / name_in)
        config.append("dbms.security.procedures.unrestricted=apoc.*,n10s.*")
    config_dir = server / "conf"
    (config_dir / "neo4j.conf").write_text("\n".join(config) + "\n", encoding="utf-8")
    child_env = dict(os.environ, NEO4J_HOME=str(server), NEO4J_CONF=str(config_dir))
    password = "T" + secrets.token_hex(24)
    subprocess.run(
        [str(server / "bin/neo4j-admin.bat"), "dbms", "set-initial-password", password],
        cwd=server, env=child_env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        check=True, timeout=120,
    )
    login = scratch / f"{name}.env"
    login.write_text(f"NEO4J_URI=bolt://{address}\nNEO4J_USERNAME=neo4j\n"
                     f"NEO4J_PASSWORD={password}\nNEO4J_DATABASE=neo4j\n", encoding="utf-8")
    console = evidence / f"{name}-console.log"
    with console.open("wb") as log:
        process = subprocess.Popen([str(server / "bin/neo4j.bat"), "console"], cwd=server, env=child_env,
                                   stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                   creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            deadline = time.monotonic() + 150
            while process.poll() is None:
                try:
                    socket.create_connection(("127.0.0.1", port), timeout=1).close()
                except OSError:
                    pass
                else:
                    if b"Started." in console.read_bytes():
                        break
                if time.monotonic() >= deadline:
                    raise RuntimeError(f"Neo4j {name} did not finish starting on its disposable Bolt port.")
                time.sleep(1)
            else:
                raise RuntimeError(f"Neo4j {name} exited during startup.")
            yield login
        finally:
            if process.poll() is None:
                subprocess.run(["taskkill.exe", "/PID", str(process.pid), "/T", "/F"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
            process.wait(timeout=30)
            login.unlink()


def main(root, commit):
    bundle, checkout, evidence = (root / name for name in ("bundle", "source", "evidence"))
    preview_index = root / "preview/preview-index.json"
    index = bundle / "package-index.json"
    if os.name != "nt":
        raise RuntimeError("Run the Windows rehearsal on a Windows runner.")
    git_bash = Path(os.environ["DSBP_GIT_BASH"]).resolve(strict=True)
    if git_bash.name.lower() != "bash.exe" or "git" not in {part.lower() for part in git_bash.parts}:
        raise ValueError("The job must supply its Git for Windows Bash executable.")
    if digest(preview_index) != PREVIEW_INDEX_SHA256:
        raise ValueError("The Windows preview differs from the selected release preview.")
    issued = json.loads(index.read_bytes())
    if digest(index) != ISSUED_INDEX_SHA256 or issued["commit"] != commit or issued.get("preview", False):
        raise ValueError("The Windows assembly differs from the selected issued release.")
    if issued["bundleFiles"]["release-approval.json"] != digest(bundle / "release-approval.json"):
        raise ValueError("The Windows assembly has the wrong cut approval record.")
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=checkout):
        raise RuntimeError("The Windows release checkout must be clean.")
    runbook = checkout / "ds_business_process/projection/ontology-stores-runbook.md"
    commands = recorded_commands(runbook)
    variables = {
        "bundle": bundle.as_posix(), "index": index.as_posix(), "plugins": (root / "plugins").as_posix(),
        "robot": (root / "robot.jar").as_posix(), "fuseki_jar": (root / "fuseki.jar").as_posix(),
        "output": (evidence / "projection").as_posix(), "neo4j_work": (evidence / "neo4j").as_posix(),
        "fuseki_work": (evidence / "fuseki").as_posix(),
        "load_report": (evidence / "neo4j/projection/projection-report.json").as_posix(),
        "authority": "https://example.org",
    }
    records = []

    def run(name):
        script = evidence / f"{len(records):02d}-{Path(name).stem}.sh"
        script.write_bytes(commands[name].encode("utf-8"))
        print(f"Runbook step {len(records)}: {name}", flush=True)
        with script.with_suffix(".stdout").open("wb") as stdout, script.with_suffix(".stderr").open("wb") as stderr:
            completed = subprocess.run([str(git_bash), script.as_posix()], cwd=checkout,
                                       env=dict(os.environ, **variables), stdout=stdout, stderr=stderr,
                                       timeout=1200)
        records.append({"command": name, "exit": completed.returncode, "expected": STEPS[name],
                        "commandSha256": digest(script)})
        (evidence / "steps.json").write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")
        if completed.returncode != STEPS[name]:
            raise RuntimeError(f"{name} exited {completed.returncode}; see its captured log.")

    run("check_store_rehearsal_setup.py")
    run("run_indexed_projection.py")
    with tempfile.TemporaryDirectory(dir=root) as temp, ExitStack() as stores:
        scratch = Path(temp)
        variables["source_env"] = stores.enter_context(
            local_neo4j(root / "neo4j.zip", root / "plugins", scratch, evidence, "source", 17687)
        ).as_posix()
        # The copy target receives the projection without the source plugins.
        variables["target_env"] = stores.enter_context(
            local_neo4j(root / "neo4j.zip", None, scratch, evidence, "copy", 17688)
        ).as_posix()
        run("rehearse_neo4j.py")
    run("rehearse_fuseki.py")
    run("rehearse_databricks.py")
    run("sync_store_reports.py")
    sync = json.loads((evidence / "05-sync_store_reports.stdout").read_text(encoding="utf-8"))
    expected = {"neo4j-source": "current", "neo4j-copy": "current", "fuseki": "current",
                "databricks": "missing-observation"}
    if {name: store["status"] for name, store in sync["stores"].items()} != expected:
        raise ValueError("The runbook did not report the expected disposable-store observations.")
    for name in REQUIRED_REPORTS:
        if not (evidence / name).is_file():
            raise ValueError(f"The Windows rehearsal evidence is missing: {name}")
    for name, published in (("first-load", True), ("repeat-load", False)):
        observation = json.loads((evidence / f"fuseki/{name}.json").read_bytes())
        if (observation["published"] is not published or observation["hashes_equal"] is not True
                or observation["actual_quads"] != EXPECTED_QUADS or observation["preview"] is not False):
            raise ValueError(f"Unexpected Fuseki {name} result.")
    delta = json.loads((evidence / "04-rehearse_databricks.stdout").read_bytes())
    if (delta["mode"] != "offline-delta-row-rehearsal" or delta["row_count"] != EXPECTED_QUADS
            or delta["comparison"]["hashes_equal"] is not True):
        raise ValueError("The offline Databricks conversion did not match the issued package.")
    neo4j = json.loads((evidence / "neo4j/rehearsal.json").read_bytes())
    fuseki = json.loads((evidence / "fuseki/reset.json").read_bytes())
    count = fuseki["actual_quads"]
    end = {"q01a_rows": 620, "after_reset_nodes": 0, "after_reset_constraints": 0, "after_reset_user_indexes": 0}
    if neo4j["source"] != end or neo4j["target"] != end or neo4j["walks"]["count"] != 13 or type(count) is not int or count != 0:
        raise ValueError("The Windows rehearsal did not confirm expected query and reset results.")
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=checkout):
        raise RuntimeError("The Windows rehearsal changed the release checkout.")
    (evidence / "receipt.json").write_text(json.dumps({
        "sourceCommit": commit, "previewIndexSha256": digest(preview_index),
        "indexSha256": digest(index), "runbookSha256": digest(runbook),
        "gitBash": str(git_bash), "sync": sync, "steps": records,
    }, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(), sys.argv[2])
