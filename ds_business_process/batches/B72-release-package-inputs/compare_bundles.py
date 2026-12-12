"""Compare two verified reference package selections without writing to either bundle."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path

import build_index


def reviewed_bundle(root, *, preview):
    root = build_index.operator_directory(root)
    name = "preview-index.json" if preview else "package-index.json"
    raw = build_index.read_operator_file(root / name)
    index = build_index.verify_index_bytes(root, raw, allow_preview=preview)
    if bool(index.get("preview")) != preview or set(index["modules"]) != build_index.MODULES:
        raise ValueError("Supply two complete bundle indexes of the selected phase.")
    if not preview and build_index.candidate_phase([row["version"] for row in index["inputs"]]):
        raise ValueError("The default comparison requires issued package versions. Use --preview for marked previews.")

    packages = {}
    for row in index["inputs"]:
        module = row["module"]
        record = index["packageRecords"][module]["manifest"]
        content = build_index.read_package_file(root, record["path"])
        if sha256(content).hexdigest() != record["sha256"]:
            raise ValueError(f"{module}: package manifest changed during comparison.")
        manifest = json.loads(content)
        packages[module] = (row["version"], record["sha256"], manifest["files"], manifest["depends_on"])
    return index, sha256(raw).hexdigest(), packages


def compare(previous, proposed, *, preview=False, upgrade=False):
    before, before_hash, old_packages = reviewed_bundle(previous, preview=preview)
    after, after_hash, new_packages = reviewed_bundle(proposed, preview=preview)

    modules = {}
    for name, (old_version, old_manifest, old_files, _) in old_packages.items():
        new_version, new_manifest, new_files, _ = new_packages[name]
        if old_manifest == new_manifest:
            continue
        if not preview and old_version == new_version:
            raise ValueError(f"{name}: issued package {old_version} changed. A changed package needs a new version.")
        if upgrade and build_index.selector.package_version_key(new_version) <= (
            build_index.selector.package_version_key(old_version)
        ):
            raise ValueError(f"{name}: changed package {new_version} must advance beyond {old_version} for an upgrade.")
        modules[name] = {
            "previousVersion": old_version,
            "proposedVersion": new_version,
            "changedFiles": [
                path for path in sorted(old_files.keys() | new_files.keys())
                if old_files.get(path) != new_files.get(path)
            ],
        }

    old_files = before.get("bundleFiles", {})
    new_files = after.get("bundleFiles", {})
    return {
        "previousCommit": before["commit"],
        "proposedCommit": after["commit"],
        "previousIndexSha256": before_hash,
        "proposedIndexSha256": after_hash,
        "changedModules": modules,
        "changedBundleFiles": [
            path for path in sorted(old_files.keys() | new_files.keys())
            if old_files.get(path) != new_files.get(path)
        ],
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--previous", type=Path, required=True)
    parser.add_argument("--proposed", type=Path, required=True)
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--upgrade", action="store_true", help="require changed packages to advance in version")
    args = parser.parse_args()
    try:
        print(json.dumps(compare(args.previous, args.proposed, preview=args.preview, upgrade=args.upgrade), indent=2))
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
