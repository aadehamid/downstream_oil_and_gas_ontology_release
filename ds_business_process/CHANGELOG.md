# Release changelog

This page lists what each release of the downstream ontology contains. Each module package also carries its own changelog. In an issued bundle, it is the `CHANGELOG.md` file in the package's folder under `releases/`.

## 1.0.1 (not yet released)

A patch release that adds and updates documents. The ontology and the module packages do not change. The bundle restages the skills and rebuilds the package index for the new commit. The owner decided its scope in DSBP-DEC-0419 to 0425. DSBP-DEC-0426 amends that scope where frozen tests forbid a step. [Gap report](GAP-REPORT.md)

- [patch] **Entry page.** The page states that 1.0.0 was issued. Its bundle table lists the package index, the release approval and the process-authority files. A new section names the two check scripts.
- [patch] **Release changelog.** This page.

## 1.0.0 (2026-12-10)

The first release. The packages carry the issue date 2026-12-10. The owner authorized publication in DSBP-DEC-0418, and the GitHub release was published on 2026-12-12. The GitHub release `downstream-ontology-1.0.0` holds the bundle, its checksum file and its validation receipt.

- [major] **Thirteen module packages, each at 1.0.0:** core, data-product, integration, kpi, lane, logical-model, market-data, organization, party, system, technical-graph, transport-mode and value-stream.
- [major] **The process authority files:** the process map, the office lanes and the two value-stream exports, as JSON.
- [major] **Two offline viewers**, `viewer/` and `horoi_viewer/`.
- [major] **The intake pack:** the browser form, the workbook and their guides.
- [major] **The staged skills** for building, validating, publishing and updating an ontology.

### Known gaps

- **Open items.** The [known open items](KNOWN-OPEN-ITEMS.md) list what stays open after 1.0.0 and the record that holds each item.
