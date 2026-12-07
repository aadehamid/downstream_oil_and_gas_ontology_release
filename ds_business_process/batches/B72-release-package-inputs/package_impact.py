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


def upgrade_pins(planned, current, previous_dependencies, module, version):
    """Advance the changed module and its dependents from an exact preview selection."""
    if planned.keys() != current.keys() or planned.keys() != previous_dependencies.keys():
        raise ValueError("The working module set differs from the verified preview.")
    roots = {module} | {name for name, (_, _, dependencies) in planned.items()
                        if dependencies != previous_dependencies[name]}
    affected = sorted({name for root in roots for name in affected_modules(planned, root)})
    if not build_index.candidate_phase([version]):
        raise ValueError("The proposed version must be a candidate version.")
    order = build_index.selector.package_version_key
    stale = [name for name in affected if order(version) <= order(current[name])]
    if stale:
        raise ValueError(f"{version} does not advance the current preview pins for {', '.join(stale)}.")
    return dict(sorted({**current, **dict.fromkeys(affected, version)}.items()))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("module")
    parser.add_argument("--from-preview", type=Path, help="use the verified preview as the starting selection")
    parser.add_argument("--candidate", help="propose this candidate version for the affected modules")
    args = parser.parse_args()
    if bool(args.from_preview) != bool(args.candidate):
        parser.error("--from-preview and --candidate must be used together.")
    try:
        planned = inputs()
        if args.from_preview:
            index, _, packages = reviewed_bundle(args.from_preview, preview=True)
            current = {row["module"]: row["version"] for row in index["inputs"]}
            previous_dependencies = {name: set(dependencies)
                                     for name, (_, _, _, dependencies) in packages.items()}
            proposed = upgrade_pins(planned, current, previous_dependencies, args.module, args.candidate)
            print(f"# Previous preview Git commit {index['commit']}")
            for module, version in proposed.items():
                print(module, version)
        else:
            for name in affected_modules(planned, args.module):
                print(name)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
