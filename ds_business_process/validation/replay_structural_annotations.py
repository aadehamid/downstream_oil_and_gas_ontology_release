"""Replay approved structural annotation batches without overwriting the source tree."""

import argparse
import importlib.util
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


PROJECT = Path(__file__).resolve().parents[1]
BATCHES = PROJECT / "batches"
INPUTS = {
    "organization": ("B31-organization-module", "B186-organization-evidence", "B264-reference-class-definitions",
                     "B269-company-neutral-text", "B270-history-out-of-graph", "B271-no-map-pointers"),
    "value-stream": ("B58-commercial-hydrocarbon-lifecycle", "B177-value-stream-structure", "B189-core-definition-evidence",
                     "B194-value-stream-definition-evidence", "B225-party-role-definitions",
                     "B241-value-stream-measure-placements", "B244-measure-relationship-vocabulary",
                     "B269-company-neutral-text", "B270-history-out-of-graph", "B271-no-map-pointers"),
    "kpi": ("B51-kpi-waiting-links", "B178-kpi-property-evidence", "B181-safety-reporting",
            "B193-lane-kpi-evidence", "B203-refinery-qudt-units", "B204-refinery-throughput-rollup",
            "B205-ethanol-qudt-units", "B209-effluent-measures",
            "B213-water-stress-accounting", "B217-total-water-consumption", "B247-publisher-version-evidence",
            "B264-reference-class-definitions", "B265-base-oil-production-measure",
            "B266-ethylene-production-measure", "B269-company-neutral-text",
            "B270-history-out-of-graph", "B271-no-map-pointers"),
    "lane": ("B39-trading-additions", "B193-lane-kpi-evidence", "B195-lane-classification-scope",
             "B269-company-neutral-text", "B270-history-out-of-graph", "B271-no-map-pointers"),
    "system": ("B30-system-module", "B179-office-tool-evidence", "B242-system-application-kind",
               "B269-company-neutral-text", "B270-history-out-of-graph", "B271-no-map-pointers"),
    "party": ("B32-party-module", "B180-party-identity-details", "B185-party-transfer-roles",
              "B187-party-context-evidence", "B188-party-end-dates",
              "B189-core-definition-evidence", "B190-party-classification-evidence",
              "B191-core-party-reference-evidence", "B192-party-commercial-evidence",
              "B210-party-code-citations", "B211-party-address-citations",
              "B214-party-transaction-definitions", "B215-commercial-deal-context",
              "B216-party-agreement-definitions", "B225-party-role-definitions",
              "B231-party-tax-identifier", "B232-party-industry-code", "B234-party-offboarding",
              "B237-party-lifecycle", "B238-party-identifier-split", "B239-party-relationship-scope",
              "B243-party-legacy-identifier", "B247-publisher-version-evidence",
              "B250-parent-comparison-reference", "B264-reference-class-definitions",
              "B269-company-neutral-text", "B270-history-out-of-graph", "B271-no-map-pointers"),
}
EDITED_KEYS = ("approved", "manifest", "map", "module")


def replay(module, outputs, paths, *, through=None):
    """Apply the reviewed batches in order to the predecessor's generated files."""
    batches = INPUTS[module][1:]
    if through is not None:
        batches = batches[:batches.index(through) + 1]
    replay_shapes = module in ("party", "system") or (module == "value-stream" and "shapes" in outputs)
    edited_keys = (*EDITED_KEYS, "shapes") if replay_shapes else EDITED_KEYS
    files = {paths[key].relative_to(PROJECT): outputs[key].encode("utf-8") for key in edited_keys}
    with TemporaryDirectory(prefix=f"{module}-replay-") as directory:
        staging = Path(directory)
        for relative, data in files.items():
            target = staging / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        for batch in batches:
            directory = BATCHES / batch
            shared_patch = directory / f"{module}-reviewed-edits.patch"
            patch = shared_patch if shared_patch.is_file() else directory / "reviewed-edits.patch"
            subprocess.run(
                ["git", "-c", "core.autocrlf=false", "apply", "--whitespace=error-all", str(patch)],
                cwd=staging, check=True,
            )
        staged = {path.relative_to(staging) for path in staging.rglob("*") if path.is_file()}
        if staged != files.keys():
            raise ValueError("The structural patch changed the expected file list.")
        return {relative: (staging / relative).read_bytes() for relative in files}


def predecessor_outputs(module):
    script = "build_lane.py" if module == "lane" else "build_candidate.py"
    entry = BATCHES / INPUTS[module][0] / script
    spec = importlib.util.spec_from_file_location(f"{module}_predecessor", entry)
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    if module == "lane":
        core = builder.b29.d.load(builder.b29.d.WORKING_CORE)
        return {**builder.b29.build(), **builder.build(core)}, builder.b29.OUT
    if module == "kpi":
        from rdflib import Graph

        core = Graph().parse(PROJECT / "ontology/core/core.ttl")
        inputs, graph = builder.b35.build_with_graph(core)
        return builder.build(inputs, core, graph), builder.b35.OUT
    if module == "value-stream":
        original = builder.b57.b34
        return (
            {**builder.build(), "shapes": original.build_shapes().serialize(format="turtle")},
            {**builder.OUT, "shapes": original.OUT["shapes"]},
        )
    return builder.build(), builder.OUT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("module", choices=INPUTS)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="Compare the replay against the working files.")
    mode.add_argument("--out-dir", type=Path, help="Write the replay beneath a new output directory.")
    args = parser.parse_args()
    if args.out_dir is not None and args.out_dir.exists():
        parser.error(f"The output directory already exists: {args.out_dir}.")
    try:
        files = replay(args.module, *predecessor_outputs(args.module))
    except subprocess.CalledProcessError:
        parser.exit(1, "The reviewed patch does not match the predecessor output.\n")
    if args.check:
        for relative, data in files.items():
            if (PROJECT / relative).read_bytes() != data:
                parser.exit(1, f"The structural replay differs from {relative}.\n")
        print(f"{args.module}: {len(files)} reviewed files reproduced byte for byte.")
        return
    try:
        args.out_dir.mkdir(parents=True)
    except FileExistsError:
        parser.error(f"The output directory already exists: {args.out_dir}.")
    for relative, data in files.items():
        path = args.out_dir / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


if __name__ == "__main__":
    main()
