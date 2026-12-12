"""Build the offline 1.0 intake forms using a verified package index."""

from argparse import ArgumentParser
from pathlib import Path, PurePosixPath
from posixpath import normpath
import re
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
if __package__ != "ds_business_process.intake":
    sys.path.insert(0, str(HERE.parents[1]))

from ds_business_process.intake import (
    answers, build_picklists, catalogue, classification, example_column, guide,
    measure_examples, page, picklist_settings, workbook,
)

INPUTS = ("README.md", "catalogue.toml", "settings.toml", "answers.schema.json", "how-to-use-the-form.html")
HTML = "kpi-intake-form.html"
XLSX = "kpi-intake-form.xlsx"
EXAMPLES = (
    "examples/customer.domain-activation.json",
    "examples/sample-blend-planning.process-map-request.json",
    "examples/sample-equipment-terms.new-module.json",
    "examples/sample-pricing-coordinator.process-map-request.json",
    "examples/sample-products.new-module.json",
)
TRAINING_FILES = (
    "examples/onboarding/evidence.json",
    "examples/onboarding/vocabulary.json",
    "examples/onboarding/specialist/form.json",
    "examples/onboarding/specialist/review.json",
    "examples/onboarding/specialist/draft/examples.json",
    "examples/onboarding/specialist/draft/model.ttl",
    "examples/onboarding/specialist/draft/questions.json",
    "examples/onboarding/specialist/draft/shapes.ttl",
    "examples/onboarding/specialist/draft/summary.json",
    "examples/onboarding/suggestions/form.json",
    "examples/onboarding/suggestions/evidence.json",
    "examples/updates/README.md",
    "examples/updates/domain-shapes.ttl",
    "examples/updates/domains.csv",
    "examples/updates/domains.rq",
    "examples/updates/portfolio-shape.ttl",
)
FILES = {
    *INPUTS, *EXAMPLES, *TRAINING_FILES, measure_examples.SPEC, HTML, XLSX, picklist_settings.FILE,
    guide.EXPLAINER, guide.ARCHITECT,
}


def pack_readme(name, content):
    """Keep intake links and label references that require the source checkout."""
    folder = PurePosixPath(name).parent

    def source_reference(match):
        label, target = match.groups()
        location = normpath(str(folder / target))
        if not location.startswith("../"):
            return match.group()
        path = normpath(f"ds_business_process/intake/{location}")
        return f"{label} (`{path}`)"

    source = content.decode("utf-8")
    rendered = re.sub(r"\[([^\]\n]+)\]\((\.\./[^\s)]+)\)", source_reference, source)
    if rendered != source:
        heading, separator, body = rendered.partition("\n\n")
        rendered = (heading + separator + "Source file paths are relative to the 1.0 source checkout."
                    + "\n\n" + body)
    return rendered.encode("utf-8")


def load_selection(source, index, *, preview=False, deployment=None, settings_content=None, catalogue_content=None):
    """Load the questions and build their choices from the selected packages."""
    cat = classification.apply(catalogue.load(HERE, settings_content=settings_content,
                                             catalogue_content=catalogue_content))
    options = {"deployment": deployment} if deployment is not None else {}
    built = build_picklists.build(source, index, preview=preview, **options)
    picklist_settings.apply_settings(built, cat.pick_lists)
    return cat, built


def read_settings(source, pack, settings):
    """Read external operator settings or the checked-in reference defaults."""
    verifier = build_picklists.package_index()
    if settings is None:
        return verifier.read_regular(HERE / "settings.toml")
    path = Path(settings)
    if any(verifier.selector.path_uses_root(path, root) for root in (source, HERE.parents[1], pack)):
        raise ValueError("Keep intake settings outside the pack, reference bundle and source checkout.")
    if verifier.same_path(path, Path(pack) / "settings.toml"):
        raise ValueError("Use the operator's settings file instead of the pack copy.")
    if verifier.selector.path_uses_root(pack, source):
        raise ValueError("Keep a customized intake pack outside the reference bundle.")
    return verifier.read_operator_file(path)


def render(source, index, output, *, preview=False, verify=False, deployment=None, settings=None):
    source = Path(source).resolve()
    output = Path(output).absolute()
    deployment = Path(deployment) if deployment is not None else None
    verifier = build_picklists.package_index()
    protected = [Path(index).resolve()] + ([deployment] if deployment is not None else [])
    settings_path = Path(settings) if settings is not None else HERE / "settings.toml"
    protected.append(settings_path)
    protected_tree = source if deployment is not None or settings is not None else source / "releases"
    verifier.protect_output_paths([output], protected, protected_tree)
    verifier.protect_output_paths([output], [], HERE.parents[1])
    output = verifier.operator_directory(output.parent) / output.name
    if output.is_symlink() or verify != output.is_dir() or (not verify and output.exists()):
        raise ValueError("Use a new output directory to build, or a regular pack directory with --verify.")
    settings_content = read_settings(source, output, settings)
    cat, built = load_selection(source, index, preview=preview, deployment=deployment,
                                settings_content=settings_content)

    outputs = {name: verifier.read_regular(HERE / name) for name in (*INPUTS, *EXAMPLES, *TRAINING_FILES) if name != "settings.toml"}
    for name in ("README.md", "examples/updates/README.md"):
        outputs[name] = pack_readme(name, outputs[name])
    outputs["settings.toml"] = settings_content
    source_form_link = b'<a href="README.md">Build the intake pack</a>. Open the form from the pack in your browser'
    if outputs[page.GUIDE].count(source_form_link) != 1:
        raise ValueError("The intake guide must link to the form build instructions once.")
    pack_form_link = f'Open <a href="{HTML}">the intake form</a> beside this guide in your browser'
    outputs[page.GUIDE] = outputs[page.GUIDE].replace(source_form_link, pack_form_link.encode("utf-8"))
    outputs[measure_examples.SPEC] = verifier.read_regular(HERE / measure_examples.SPEC)
    filled = measure_examples.build(outputs[measure_examples.SPEC], cat, built,
                                    allow_inapplicable=settings is not None)
    column = example_column.example_column(cat, built["lists"], filled.values())
    for name, intake in filled.items():
        outputs[f"examples/{name}.json"] = answers.dumps(intake).encode("utf-8")
    outputs[picklist_settings.FILE] = picklist_settings.dumps(built).encode("utf-8")
    outputs[HTML] = page.render(cat, built, column).encode("utf-8")
    outputs[guide.EXPLAINER] = guide.explainer_text(cat).encode("utf-8")
    outputs[guide.ARCHITECT] = guide.architect_text(
        cat, built["lists"],
        introduction=[
            "This guide shows how answers from the six intake forms map to the ontology and to deployment records.",
            "The renderer uses the same catalogue and package choices as the browser form and workbook.",
            "",
            "Run the intake checker before drafting a change. Keep the signed answers and the checker report "
            "with the request. If the record needs a process, role or other reference item first, settle that "
            "request before proposing the dependent change.",
            "",
            "[How to use the form](how-to-use-the-form.html) covers the respondent's steps.",
            "",
        ],
        classification_note=(
            "Section 4 records the nature of the measure and each role it serves. Its questions ask "
            "for evidence of each role you select."
        ),
        gaps_note="The form keeps answers about local deployment in the signed record.",
    ).encode("utf-8")
    workbooks = {XLSX: workbook.build(cat, built["lists"], column)}
    for name, intake in filled.items():
        workbooks[f"examples/{name}.xlsx"] = workbook.build(cat, built["lists"], column, intake)
    files = outputs.keys() | workbooks.keys()
    folders = {parent.as_posix() for name in files for parent in Path(name).parents if parent != Path(".")}
    if verify:
        for name in sorted(folders):
            directory = output / name
            if not directory.is_dir() or verifier.operator_directory(directory) != directory:
                raise ValueError("Use a regular examples directory for each training folder in the intake pack.")
        paths = {path.relative_to(output).as_posix() for path in output.rglob("*")}
        if paths != files | folders:
            raise ValueError("The intake pack inventory differs from the expected files.")
        for name, expected in outputs.items():
            if verifier.read_regular(output / name) != expected:
                raise ValueError(f"The intake pack is stale: {name}")
        for name, book in workbooks.items():
            verifier.read_regular(output / name)
            if not workbook.same_content(output / name, book):
                raise ValueError(f"The intake workbook differs from a fresh build: {name}")
    else:
        with TemporaryDirectory(prefix="intake-pack-", dir=output.parent) as folder:
            stage = Path(folder) / "intake"
            for name in sorted(folders):
                (stage / name).mkdir(parents=True, exist_ok=True)
            for name, content in outputs.items():
                (stage / name).write_bytes(content)
            for name, book in workbooks.items():
                workbook.save(book, stage / name)
            if output.exists() or output.is_symlink():
                raise ValueError("The intake pack destination already exists.")
            stage.rename(output)
    return built


def main(argv=None, *, prog=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = ArgumentParser(prog=prog, description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--index", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--deployment", type=Path, help="Turtle file of deployment intake choices.")
    parser.add_argument("--settings", type=Path, help="TOML file of deployment intake settings.")
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = render(args.source, args.index, args.out, preview=args.preview, verify=args.verify,
                        deployment=args.deployment, settings=args.settings)
    except (ValueError, OSError, catalogue.CatalogueError) as error:
        parser.exit(1, f"{error}\n")
    print(f"Intake pack checked against {result['commit']}.")


if __name__ == "__main__":
    main()
