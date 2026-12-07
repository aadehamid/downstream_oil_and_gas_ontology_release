"""Build or verify intake packs, check filled forms, or refresh a shared intake folder."""

from argparse import ArgumentParser, REMAINDER
import sys

from ds_business_process.intake import check_answers, folders, render_pack


def main(argv=None):
    parser = ArgumentParser(prog="python -m ds_business_process.intake", description=__doc__)
    commands = {"build": render_pack.main, "check": check_answers.main, "folders": folders.main}
    parser.add_argument("command", choices=commands)
    parser.add_argument("options", nargs=REMAINDER, help="Pass --help after a command for its options.")
    args = parser.parse_args(argv)
    return commands[args.command](args.options)


if __name__ == "__main__":
    sys.exit(main())
