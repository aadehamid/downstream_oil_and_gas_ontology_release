# Bibliography ownership verification

SG-73 records the optional shared ontology check for profiles that cite RDF bibliographic records through `dcterms:source`. The check reads one version of every module in the assembled release and verifies the exact selected versions. Use the ordinary package check on an archive that contains several editions of a module.

The proposed change is in `personal-agent-skills` at `23d5481cb0b1e67808b176edeed188f67414b6f8`. The package builder suite passed 36 tests. The full local `scripts/check.sh` completed with `All checks passed.` The independent review returned `READY` after testing a missing module, a stale version still on disk, and the ordinary check on an archive with multiple versions. The reviewer recorded one unrelated guard test failure followed by a passing full run. Approval and merge of the shared change remain open.

The shared check also ran against the exact 13-module downstream preview at `db2d5786888b93609e19b6bc47e748a79e2a0d4a`. The pin list came from the module and version folders in that assembled release.

```text
13 release packages are intact and conform over their closures
13 selected packages have verified bibliography ownership and direct pins
```

To reproduce the downstream check, assemble the exact preview. Supply a pin file containing one module and version per line from the selected packages. From the shared skills checkout at the recorded commit, run the following command with the release directory and pins defined.

```sh
uv run --no-project --with rdflib --with pyshacl python skills/data/ontology/scripts/check_packages.py \
  --releases "$release_packages" --expect "$pins" --bibliography-selection "$pins"
```

| Original record | SHA-256 |
| --- | --- |
| Independent review report for 23d5481 | `efc1ae4f25d6b562df0ee233a90aefc06aa07c0e58cfe73b143c0867487b73e0` |
| Full local check for 23d5481 | `1cb4cbc9f94ea0415796661fe59ef5d9fa290d9edd1fabb6500cc23d31da9d93` |
| Downstream package output for db2d5786 | `b095834972512f64c8d3e9b30a73f5520e734b464f6c119ca2da8fced07fdf48` |
