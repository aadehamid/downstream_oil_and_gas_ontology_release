"""Check one filled 1.0 intake form against its selected packages."""

from argparse import ArgumentParser
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

HERE = Path(__file__).resolve().parent
if __package__ != "ds_business_process.intake":
    sys.path.insert(0, str(HERE.parents[1]))

from ds_business_process.intake import answers, build_picklists, catalogue, checker, picklist_settings, render_pack


def run(file, source, index, pack, *, form=None, preview=False, deployment=None, settings=None):
    """Read one JSON or workbook answer and return its completeness report."""
    verifier = build_picklists.package_index()
    settings_content = render_pack.read_settings(source, pack, settings)
    cat, data = render_pack.load_selection(source, index, preview=preview, deployment=deployment,
                                          settings_content=settings_content)
    pack = Path(pack)
    if pack.is_symlink():
        raise ValueError("Use the intake pack directory.")
    pack = verifier.operator_directory(pack)
    for name, expected in (
        ("catalogue.toml", verifier.read_regular(HERE / "catalogue.toml")),
        ("settings.toml", settings_content),
    ):
        if verifier.read_regular(pack / name) != expected:
            raise ValueError(f"Rebuild the intake pack. Its {name} differs from the checker input.")
    if verifier.read_regular(pack / picklist_settings.FILE) != picklist_settings.dumps(data).encode("utf-8"):
        raise ValueError("Rebuild the intake pack. Its pick lists differ from the selected packages and settings.")
    intake = answers.read(file, cat, data["lists"], form)
    return checker.check(cat, data, intake)


def report_path(file, form):
    if file.suffix.lower() == ".json":
        return file.with_suffix(".check.txt")
    form = form or "kpi-intake"
    name = file.stem if file.stem.endswith("." + form) else file.stem + "." + form
    return file.with_name(name + ".workbook.check.txt")


def save_report(args, content):
    verifier = build_picklists.package_index()
    destination = report_path(args.file, args.form)
    protected = [args.file, args.index, *[path for path in (args.settings, args.deployment) if path is not None]]
    for root in (args.source, args.pack, HERE.parents[1]):
        verifier.protect_output_paths([destination], protected, root)
    directory = verifier.operator_directory(destination.parent)
    destination = directory / destination.name
    if destination.exists() and not destination.is_file():
        raise ValueError(f"Expected a regular report file: {destination}")
    temporary = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n", dir=directory, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(content)
        temporary.replace(destination)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return destination


def main(argv=None, *, prog=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = ArgumentParser(prog=prog, description=__doc__)
    parser.add_argument("file", type=Path, help="A JSON answer file or a filled Excel workbook.")
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--index", required=True, type=Path)
    parser.add_argument("--pack", required=True, type=Path)
    parser.add_argument("--form", choices=catalogue.FORMS, help="Choose the workbook form. Default: kpi-intake.")
    parser.add_argument("--deployment", type=Path, help="Same deployment Turtle file used to build the pack.")
    parser.add_argument("--settings", type=Path, help="Same intake settings used to build the pack.")
    parser.add_argument("--report", action="store_true", help="Save the report beside the local answer file.")
    parser.add_argument("--preview", action="store_true", help="Use a marked preview index.")
    args = parser.parse_args(argv)
    try:
        report = run(args.file, args.source, args.index, args.pack, form=args.form, preview=args.preview,
                     deployment=args.deployment, settings=args.settings)
        content = report.text()
        saved = save_report(args, content) if args.report else None
        sys.stdout.write(content)
        if saved:
            print(f"Saved the report as {saved.name}.")
        sys.stdout.flush()
    except (OSError, ValueError, answers.AnswersError, catalogue.CatalogueError) as exc:
        parser.exit(2, f"{exc}\n")
    return 0 if report.complete else 1


if __name__ == "__main__":
    sys.exit(main())
