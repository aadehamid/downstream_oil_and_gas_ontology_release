# Release changelog

This page lists what each release of the downstream ontology contains. Each module package also carries its own changelog. In an issued bundle, it is the `CHANGELOG.md` file in the package's folder under `releases/`.

## 1.0.1 (2026-12-16)

A patch release that adds and updates documents and fixes the ontology. The packages carry the issue date 2026-12-16. The owner authorized publication once the release is validated, in DSBP-DEC-0432. The module packages are rebuilt with the ontology fixes merged into the release branch on 2026-12-15, as DSBP-DEC-0431 decided. The ZIP adds the guides and their HTML pages. The intake pack carries its updated README. The skills are staged from a newer commit of the skills repository, which removes personal data, and `migration/skills-source.json` records that commit. The ZIP is assembled from the new commit, so every file that records the source commit, the package index or the skills receipt is rebuilt for it. The owner decided the documents' scope in DSBP-DEC-0419 to 0425. The agent amended it in DSBP-DEC-0426 under the owner's delegation, and the owner can confirm or reverse that decision. [Gap report](GAP-REPORT.md)

- [patch] **Entry page.** The page states that 1.0.0 was issued. Its bundle table lists the package index, the release approval and the process-authority files. A new section names the two check scripts.
- [patch] **Release changelog.** This page.
- [patch] **Folder walkthrough.** A new page says what each folder holds, what it does, which command uses it and whether you edit it.
- [patch] **Predecessor trace.** A new page lists every section that maps a 1.2 document, program, setting or record to its place in 1.0, so a reader who starts from 1.2 finds them in one place.
- [patch] **Module pages.** All 13 module pages now share one shape, and core, integration and transport-mode gain a page, so a reader finds the same facts in the same place for every module.
- [patch] **Operator handout.** The handout is rewritten as numbered steps for assembling the preview, requesting a change, rehearsing a store load and refreshing the files people use, so an operator can follow each task in order.
- [patch] **Update guide.** The update guide gives numbered steps, a table of the words it uses and a test to run before you push, so a maintainer can take a change from request to check without guessing.
- [patch] **Heading links.** Each heading on a generated page also answers to the anchor GitHub gives it, and the guides link with that spelling, so a link to a section works both on GitHub and in the HTML pages.
- [patch] **Store runbook.** The runbook now says what each store rehearsal writes, what happens when a step fails and how to undo a rehearsal, so an operator can clean up after a test load.
- [patch] **Core identity.** The Core source takes the header IRI and creator of the Core package issued in 1.0.0, and carries no predecessor version values (DSBP-DEC-0428).
- [patch] **Company-neutral text.** The graphs no longer send work to the predecessor's internal tools and teams, and their examples quote filings without naming the company (DSBP-DEC-0427 item 1, DSBP-DEC-0429).
- [patch] **History out of the graphs.** The predecessor's working history leaves the published graphs (DSBP-DEC-0427 item 2).
- [patch] **No pointers to the migration map.** Seven module descriptions no longer point to the migration map, which does not ship (DSBP-DEC-0431 item 5). The 1.0.1 change notes, which become the changelogs inside the packages, name no file that does not ship. The module changelogs under `ontology/` stay in the repository and are not in the ZIP.
- [patch] **Folder indexes.** The registers and research folders each gain an index page that says what every file holds, and a new page describes the two offline viewers, so a reader can find a record or a note without opening each file.

## 1.0.0 (2026-12-10)

The first release. The packages carry the issue date 2026-12-10. The owner authorized publication in DSBP-DEC-0418, and the GitHub release was published on 2026-12-12. The GitHub release `downstream-ontology-1.0.0` holds the bundle, its checksum file and its validation receipt.

- [major] **Thirteen module packages, each at 1.0.0:** core, data-product, integration, kpi, lane, logical-model, market-data, organization, party, system, technical-graph, transport-mode and value-stream.
- [major] **The process authority files:** the process map, the office lanes and the two value-stream exports, as JSON.
- [major] **Two offline viewers**, `viewer/` and `horoi_viewer/`.
- [major] **The intake pack:** the browser form, the workbook and their guides.
- [major] **The staged skills** for building, validating, publishing and updating an ontology.

### Known gaps

- **Open items.** The [known open items](KNOWN-OPEN-ITEMS.md) list what stays open after 1.0.0 and the record that holds each item.
