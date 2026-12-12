"""Build intake packs, check forms and module drafts, or compare approved changes."""

from argparse import ArgumentParser
from importlib import import_module
import sys

COMMANDS = {"build": "render_pack", "check": "check_answers", "check-module-draft": "check_module_draft",
            "resolve-kpi-links": "linked_kpi", "compare-term-changes": "compare_terms",
            "compare-domain-settings": "domain_activation", "compare-reference-items": "compare_reference_items",
            "compare-new-measures": "compare_new_measures", "compare-core-process-map": "compare_core_process_map",
            "compare-process-responsibility": "compare_process_responsibility", "normalize-kgcl": "kgcl",
            "audit-suggestions": "suggestion_evidence", "manual-suggestions": "manual_suggestions",
            "request-specialist-draft": "request_specialist_draft", "folders": "folders"}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    parser = ArgumentParser(prog="python -m ds_business_process.intake", description=__doc__,
                            epilog="Pass --help after a command for its options.")
    parser.add_argument("command", choices=COMMANDS)
    command = parser.parse_args(argv[:1]).command
    module = import_module(f".{COMMANDS[command]}", package=__package__)
    return module.main(argv[1:], prog=f"{parser.prog} {command}")


if __name__ == "__main__":
    sys.exit(main())
