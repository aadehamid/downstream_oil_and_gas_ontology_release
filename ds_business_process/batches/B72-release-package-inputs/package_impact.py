"""List the selected module and all dependent modules in package build order."""

from argparse import ArgumentParser
from pathlib import Path

from assemble_preview import assembly_order, inputs
import build_index
from compare_bundles import reviewed_bundle


def affected_modules(planned, module):
    """Follow the working dependency pins in the same order as the assembler."""
    if module not in planned:
        raise ValueError(f"Unknown module: {module}. Expected one of: {', '.join(sorted(planned))}.")
    affected = []
    reached = set()
    for name in assembly_order(planned):
        dependencies = planned[name][2]
        if name == module or reached & dependencies:
            reached.add(name)
            affected.append(name)
    return affected


def affected_selection(planned, current, previous_dependencies, module, selection):
    if planned.keys() != current.keys() or planned.keys() != previous_dependencies.keys():
        raise ValueError(f"The working module set differs from the verified {selection}.")
    roots = {module} | {name for name, (_, _, dependencies) in planned.items()
                        if dependencies != previous_dependencies[name]}
    return sorted({name for root in roots for name in affected_modules(planned, root)})


def upgrade_pins(planned, current, previous_dependencies, module, version):
    """Advance the changed module and its dependents from an exact preview selection."""
    affected = affected_selection(planned, current, previous_dependencies, module, "preview")
    if not build_index.candidate_phase([version]):
        raise ValueError("The proposed version must be a candidate version.")
    order = build_index.selector.package_version_key
    stale = [name for name in affected if order(version) <= order(current[name])]
    if stale:
        raise ValueError(f"{version} does not advance the current preview pins for {', '.join(stale)}.")
    return dict(sorted({**current, **dict.fromkeys(affected, version)}.items()))


def next_patch(version):
    """Advance the patch component of a verified issued version."""
    base, _, _ = version.partition("-correction.")
    prefix, patch = base.rsplit(".", 1)
    return f"{prefix}.{int(patch) + 1}"


def next_correction(version):
    """Apply the correction numbering rule to a verified issued version."""
    base, _, correction = version.partition("-correction.")
    if correction:
        return f"{base}-correction.{int(correction) + 1}"
    return f"{next_patch(base)}-correction.1"


def issued_pins(planned, current, previous_dependencies, module, version=None):
    """Propose pins for a release change from the verified issued selection."""
    affected = affected_selection(planned, current, previous_dependencies, module, "issued selection")
    if build_index.candidate_phase(current.values()):
        raise ValueError("An issued plan requires issued package versions.")
    if version is None:
        changed = {name: next_correction(current[name]) for name in affected}
    else:
        if "-" in version or not build_index.selector.package_version(version):
            raise ValueError("The proposed version must be a plain issued version.")
        order = build_index.selector.package_version_key
        if order(version) <= order(current[module]):
            raise ValueError(f"{module}: {version} must advance beyond {current[module]}.")
        changed = {name: next_patch(current[name]) for name in affected}
        changed[module] = version
    return dict(sorted({**current, **changed}.items()))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("module")
    sources = parser.add_mutually_exclusive_group()
    sources.add_argument("--from-preview", type=Path, help="use the verified preview as the starting selection")
    sources.add_argument("--from-issued", type=Path, help="plan from the verified issued index")
    parser.add_argument("--issued-version", help="plan an ordinary release at this version for the selected module")
    parser.add_argument("--candidate", help="propose this candidate version for the affected modules")
    args = parser.parse_args()
    if bool(args.from_preview) != bool(args.candidate):
        parser.error("--from-preview and --candidate must be used together.")
    if args.issued_version is not None and args.from_issued is None:
        parser.error("--issued-version requires --from-issued.")
    try:
        planned = inputs()
        source = args.from_preview or args.from_issued
        if source:
            phase = "preview" if args.from_preview else "issued"
            index, _, packages = reviewed_bundle(source, preview=bool(args.from_preview))
            current = {row["module"]: row["version"] for row in index["inputs"]}
            previous_dependencies = {name: set(dependencies)
                                     for name, (_, _, _, dependencies) in packages.items()}
            if args.from_preview:
                proposed = upgrade_pins(planned, current, previous_dependencies, args.module, args.candidate)
            else:
                proposed = issued_pins(planned, current, previous_dependencies, args.module, args.issued_version)
            print(f"# Previous {phase} Git commit {index['commit']}")
            for module, version in proposed.items():
                print(module, version)
        else:
            for name in affected_modules(planned, args.module):
                print(name)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
