"""Verify local prerequisites and package identity for the disposable store rehearsals."""

from argparse import ArgumentParser
from hashlib import file_digest, sha256
from importlib.metadata import PackageNotFoundError, version
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

PYTHON_PACKAGES = {
    "rdflib": "7.6.0",
    "pyshacl": "0.40.2",
    "pyoxigraph": "0.5.13",
    "neo4j": "6.4.1",
}


def python_package_versions():
    versions = {}
    for name, expected in PYTHON_PACKAGES.items():
        try:
            actual = version(name)
        except PackageNotFoundError:
            raise ValueError(f"Install {name}=={expected} for the store rehearsals.") from None
        if actual != expected:
            raise ValueError(f"Use {name}=={expected} for the store rehearsals. Found {actual}.")
        versions[name] = actual
    return versions


def jar_digest(path):
    with path.open("rb") as file:
        return file_digest(file, "sha256").hexdigest()


def tool_version(args):
    result = subprocess.run(args, capture_output=True, text=True, check=True, timeout=10)
    lines = result.stdout.splitlines() + result.stderr.splitlines()
    if not lines or not lines[0].strip():
        raise ValueError(f"{args[0]} did not report a version.")
    return lines[0].strip()


def verify_setup(bundle, index_path, robot, fuseki, plugins, *, preview):
    """Bind the setup to selected package bytes and the pinned local drivers."""
    if sys.version_info < (3, 11):
        raise ValueError("Use Python 3.11 or later.")
    packages = python_package_versions()

    import build_index
    import rehearse_fuseki
    import rehearse_neo4j
    import retain_projection_outputs
    import run_indexed_projection

    bundle = build_index.operator_directory(bundle)
    index_bytes = build_index.read_operator_file(index_path)
    skill = retain_projection_outputs.verify_selection(bundle, index_bytes, preview=preview)
    index = json.loads(index_bytes)
    _, tools, committed_skills = run_indexed_projection.committed_projection(index)
    if run_indexed_projection.operator_tools() != tools or skill != committed_skills:
        raise ValueError("The projection tools and skills must match the source commit selected by the index.")
    java = tool_version(["java", "-version"])
    java_version = re.search(r'\bversion "([0-9]+)(?=[."-])', java)
    if java_version is None or int(java_version.group(1)) < 21:
        raise ValueError("Use Java 21 or later for the store rehearsals.")
    versions = {
        "git": tool_version(["git", "--version"]),
        "uv": tool_version(["uv", "--version"]),
        "python": sys.version.split()[0],
        "java": java,
    }
    robot_hash = jar_digest(robot)
    retain_projection_outputs.verify_robot_pin(bundle, {"robotSha256": robot_hash}, skill)
    rehearse_fuseki.verify_jar(fuseki)
    plugins = build_index.operator_directory(plugins)
    with TemporaryDirectory(prefix="verify-neo4j-plugins-") as workspace:
        checked = Path(workspace) / "plugins"
        rehearse_neo4j.stage_plugins(plugins, checked)
        plugin_hashes = {path.name: jar_digest(path) for path in sorted(checked.iterdir())}
    versions_selected = [row["version"] for row in index["inputs"]]
    phase = "preview" if preview else "candidate" if build_index.candidate_phase(versions_selected) else "issued"
    return {
        "format": 1, "phase": phase,
        "sourceCommit": index["commit"], "indexSha256": sha256(index_bytes).hexdigest(),
        "versions": versions,
        "pythonPackages": packages,
        "artifacts": {"robot": robot_hash, "fuseki": rehearse_fuseki.JAR_SHA256, **plugin_hashes},
    }


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--release-tree", required=True, type=Path)
    parser.add_argument("--index", required=True, type=Path)
    parser.add_argument("--robot-jar", required=True, type=Path)
    parser.add_argument("--fuseki-jar", required=True, type=Path)
    parser.add_argument("--plugins", required=True, type=Path)
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = verify_setup(args.release_tree, args.index, args.robot_jar, args.fuseki_jar, args.plugins,
                              preview=args.preview)
    except subprocess.TimeoutExpired as error:
        parser.exit(1, f"Timed out while checking {error.cmd[0]}.\n")
    except subprocess.CalledProcessError as error:
        parser.exit(1, f"Command failed with exit {error.returncode}: {error.cmd[0]}.\n")
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
