"""Recognize package versions and match selected candidate files to their pins."""

import os
import re
from pathlib import Path


NUMBER = r"(?:0|[1-9][0-9]*)"
SEMVER_CORE = rf"{NUMBER}\.{NUMBER}\.{NUMBER}"
SEMVER = re.compile(SEMVER_CORE)
CORRECTION = re.compile(rf"{SEMVER_CORE}-correction\.[1-9][0-9]*")
PRERELEASE = re.compile(rf"{SEMVER_CORE}-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)")
MODULE = re.compile(r"[a-z0-9][a-z0-9-]*")


def package_version(version, candidate=False):
    if not isinstance(version, str):
        return False
    if SEMVER.fullmatch(version) or CORRECTION.fullmatch(version):
        return True
    match = PRERELEASE.fullmatch(version) if candidate else None
    if match is None:
        return False
    identifiers = match.group(1).split(".")
    return identifiers[0] != "correction" and all(
        not part.isdecimal() or re.fullmatch(NUMBER, part) for part in identifiers
    )


def package_version_key(version):
    core, _, pre = version.partition("-")
    ids = tuple((0, int(part)) if part.isdigit() else (1, part) for part in pre.split(".")) if pre else ()
    release_order = 2 if CORRECTION.fullmatch(version) else int(not pre)
    return tuple(map(int, core.split("."))), release_order, ids


def check_package_pins(releases, packages, candidate=False):
    """Each pin must name its newest eligible folder in the selected package tree."""
    releases = Path(releases)
    try:
        root = resolve_path(releases)
        if touches_root_through_link(releases, root):
            return [("inputs", "Inputs: the releases folder is a symlink or reached through a package symlink")]
    except (OSError, ValueError) as exc:
        return [("inputs", str(exc))]
    releases = root
    fails, newest = [], {}
    invalid_modules = [module for module in packages if not isinstance(module, str) or not MODULE.fullmatch(module)]
    if invalid_modules:
        return [("inputs", f"Inputs: invalid pinned package module {module!r}") for module in invalid_modules]
    if candidate and not any(package_version(pin, candidate=True) and not package_version(pin)
                             for pin in packages.values()):
        fails.append(("inputs", "Inputs: candidate mode needs at least one pre-release package pin"))
    for module in sorted(os.listdir(releases)):
        folder = os.path.join(releases, module)
        if not os.path.isdir(folder):
            continue
        if os.path.islink(folder):
            fails.append(("inputs", f"Inputs: package module folder is a symlink: {module}"))
            continue
        versions = [v for v in os.listdir(folder) if package_version(v, candidate) and os.path.isdir(os.path.join(folder, v))]
        for version in versions:
            if os.path.islink(os.path.join(folder, version)):
                fails.append(("inputs", f"Inputs: package version folder is a symlink: {module}/{version}"))
        if versions:
            newest[module] = max(versions, key=package_version_key)
    for module, version in sorted(newest.items()):
        pin = packages.get(module)
        if pin is None:
            fails.append(("inputs", f"Inputs: {module} has a release ({version}) but no pin"))
        elif pin != version:
            if package_version(pin, candidate) and os.path.isdir(os.path.join(releases, module, pin)):
                fails.append(("inputs", f"Inputs: {module} is pinned at {pin} but its newest release is {version}"))
    for module, pin in sorted(packages.items()):
        if not package_version(pin, candidate):
            expected = "an eligible package version" if candidate else "a release (X.Y.Z)"
            fails.append(("inputs", f"Inputs: {module} is pinned at {pin}, which is not {expected}"))
        elif not os.path.isdir(os.path.join(releases, module, pin)):
            fails.append(("inputs", f"Inputs: {module} is pinned at {pin}, which has no release folder"))
    return fails


def path_is_within(path, root):
    """Check each spelled ancestor against an existing root by filesystem identity."""
    path, root = Path(path).absolute(), Path(root).absolute()
    for parent in (path, *path.parents):
        if parent == root:
            return True
        try:
            if parent.samefile(root):
                return True
        except (FileNotFoundError, NotADirectoryError):
            continue
    return False


def resolve_path(path):
    """Resolve links before parent steps. Allow new path components only at the end."""
    path = Path(path).absolute()
    if ".." in path.parts:
        pivot = path.parts.index("..")
        parent = resolve_path(Path(*path.parts[:pivot]))
        if not parent.is_dir():
            raise ValueError(f"Cannot traverse '..' from a missing directory: {path}")
        return resolve_path(parent.parent.joinpath(*path.parts[pivot + 1:]))
    suffix = []
    try:
        while True:
            try:
                return path.resolve(strict=True).joinpath(*reversed(suffix))
            except (FileNotFoundError, NotADirectoryError):
                if path.is_symlink():
                    return resolve_path(path.parent / path.readlink()).joinpath(*reversed(suffix))
                if path == path.parent:
                    raise
                suffix.append(path.name)
                path = path.parent
    except RuntimeError as exc:
        raise ValueError(f"Cannot resolve {path}: {exc}") from exc


def touches_root_through_link(path, root):
    """Detect links whose parent or target is inside the protected tree."""
    written = Path(path).absolute()
    for entry in (written, *written.parents):
        if entry.name == "..":
            continue
        if ".." in entry.parent.parts:
            entry = resolve_path(entry.parent) / entry.name
        if entry.is_symlink():
            parent = resolve_path(entry.parent)
            target = parent / entry.readlink()
            if (path_is_within(parent, root) or path_is_within(os.path.abspath(target), root)
                    or path_is_within(resolve_path(target), root) or touches_root_through_link(target, root)):
                return True
    return False


def path_uses_root(path, root):
    """Check the written destination, physical destination and intervening links."""
    written = Path(path).absolute()
    return (path_is_within(os.path.abspath(written), root) or path_is_within(resolve_path(written), root)
            or touches_root_through_link(written, root))


def file_identity(path):
    info = os.stat(path)
    return info.st_dev, info.st_ino


def candidate_file(path, root):
    written = Path(path).absolute()
    leaf = resolve_path(written.parent) / written.name
    if not leaf.is_file() or leaf.is_symlink():
        raise ValueError("Inputs: candidate data and shapes must be regular files")
    resolved = resolve_path(leaf)
    if touches_root_through_link(written, root):
        raise ValueError(f"Inputs: candidate file escapes its package path: {path}")
    return resolved, file_identity(resolved)


def check_candidate_inputs(releases, packages, data, shapes):
    """The candidate must project exactly its pinned data and include all of its package shapes."""
    _, _, findings = candidate_inputs(releases, packages, data, shapes)
    return findings


def candidate_inputs(releases, packages, data, shapes):
    """Return checked physical paths so callers use the same files that were checked."""
    try:
        fails = check_package_pins(releases, packages, candidate=True)
        if fails:
            return [], [], fails
        root = resolve_path(releases)
        paths = [(root / module / version, module) for module, version in packages.items()]
        pinned_data = {candidate_file(folder / f"{module}.ttl", root)[0].as_posix() for folder, module in paths}
        pinned_shapes = {candidate_file(folder / "shapes.ttl", root)[0].as_posix() for folder, _ in paths}
        data_rows = [candidate_file(path, root) for path in data]
        shape_rows = [candidate_file(path, root) for path in shapes]
    except (OSError, ValueError) as exc:
        return [], [], [("inputs", str(exc))]
    data_ids = {identity for _, identity in data_rows}
    shape_ids = {identity for _, identity in shape_rows}
    selected_data = {path.as_posix() for path, _ in data_rows}
    package_shapes = {path.as_posix() for path, _ in shape_rows if path_is_within(path, root)}
    if data_ids & shape_ids:
        fails.append(("inputs", "Inputs: candidate data and shapes must be different files"))
    if package_shapes - pinned_shapes:
        fails.append(("inputs", "Inputs: use only the pinned package shapes inside releases"))
    if selected_data != pinned_data or len(data_ids) != len(data):
        fails.append(("inputs", "Inputs: candidate data must be exactly one file per package pin"))
    if not pinned_shapes <= package_shapes or len(shape_ids) != len(shapes):
        fails.append(("inputs", "Inputs: candidate shapes must include each pinned package's shapes once"))
    return [str(path) for path, _ in data_rows], [str(path) for path, _ in shape_rows], fails
