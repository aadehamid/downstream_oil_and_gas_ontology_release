"""Prepare a shared folder for requests created with a built intake pack."""

from argparse import ArgumentParser
from pathlib import Path
import stat
import sys
from tempfile import TemporaryDirectory

ROOT_NAME = "KPI-intake"
CHECKOUT = Path(__file__).resolve().parents[2]
BUNDLE_MARKERS = ("package-index.json", "preview-index.json", "releases/catalog.ttl")
FORM_FOLDER = "the-form"
REQUEST_FOLDERS = ("1-in-progress", "2-ready-for-check", "3-checked")
FORM_FILES = ("kpi-intake-form.html", "kpi-intake-form.xlsx", "how-to-use-the-form.html")
INSTRUCTIONS = """Measure and ontology intake

Open the browser form or workbook in the-form. Read how-to-use-the-form.html first.
Use one answers file for each request. Keep the name the form gives the file.

1-in-progress        Save requests here while you fill them in.
2-ready-for-check    Move complete requests here for the architect to check.
3-checked            Keep the checked request and its report together here.

Keep the original pack and package index for requests already in progress.
""".encode("utf-8")


def require_path(path, *, directory=False, optional=False):
    kind = "directory" if directory else "regular file"
    try:
        info = path.lstat()
    except FileNotFoundError:
        if optional:
            return
        raise ValueError(f"Expected a {kind}: {path}") from None
    attributes = getattr(info, "st_file_attributes", 0)
    if stat.S_ISLNK(info.st_mode) or attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError(f"Use a path without links or junctions here: {path}")
    valid = stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode)
    if not valid:
        raise ValueError(f"Expected a {kind}: {path}")


def replace_file(path, content):
    if path.is_file() and path.read_bytes() == content:
        return
    with TemporaryDirectory(dir=path.parent, prefix=".intake-") as folder:
        temporary = Path(folder) / path.name
        temporary.write_bytes(content)
        temporary.replace(path)


def create(place, pack):
    """Copy the forms and guide without modifying the team's requests."""
    place = Path(place)
    pack = Path(pack)
    require_path(place, directory=True)
    require_path(pack, directory=True)
    place = place.resolve(strict=True)
    pack = pack.resolve(strict=True)
    top = place / ROOT_NAME
    directories = [top, top / FORM_FOLDER, *(top / folder for folder in REQUEST_FOLDERS)]
    for directory in directories:
        require_path(directory, directory=True, optional=True)
    if (any(parent.samefile(CHECKOUT) for parent in (place, *place.parents))
            or (top.exists() and any(top.samefile(parent) for parent in (CHECKOUT, *CHECKOUT.parents)))):
        raise ValueError("Keep the shared folder outside the source checkout.")
    if any((parent / name).is_file() for parent in (*directories, place, *place.parents) for name in BUNDLE_MARKERS):
        raise ValueError("Keep the shared folder outside the reference bundle.")
    if any(pack.samefile(parent) for parent in (place, *place.parents)):
        raise ValueError("Keep the shared folder and the built pack in separate directories.")
    if top.exists() and any(top.samefile(parent) for parent in (pack, *pack.parents)):
        raise ValueError("Keep the shared folder and the built pack in separate directories.")

    files = {top / "READ-ME.txt": INSTRUCTIONS}
    for name in FORM_FILES:
        source = pack / name
        require_path(source)
        files[top / FORM_FOLDER / name] = source.read_bytes()
    for path in files:
        require_path(path, optional=True)

    for directory in directories:
        directory.mkdir(exist_ok=True)
    for path, content in files.items():
        replace_file(path, content)
    return top


def main(argv=None, *, prog=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = ArgumentParser(prog=prog, description=__doc__)
    parser.add_argument("place", type=Path, help="Existing directory for the shared folder.")
    parser.add_argument("--pack", required=True, type=Path, help="Directory of the built intake pack.")
    args = parser.parse_args(argv)
    try:
        print(create(args.place, args.pack))
    except (OSError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
