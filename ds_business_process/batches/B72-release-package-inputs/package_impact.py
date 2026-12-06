"""List the selected module and all dependent modules in package build order."""

from argparse import ArgumentParser

from assemble_preview import assembly_order, inputs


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


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("module")
    args = parser.parse_args()
    try:
        for name in affected_modules(inputs(), args.module):
            print(name)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
