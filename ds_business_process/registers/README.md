# Registers

This folder holds the build's standing records: the decisions and the owner's answers behind them, the sources the release cites, the coverage of the process areas, and the lists that the checks read. Most files are written by hand. `build_source_register.py` writes the four source files, and its test fails when they are stale. The [decision register](decision-register.md) says in its header when a decision counts: "A decision counts when it quotes the decision owner or an authorized stand-in acting under the recorded delegation. A merge alone decides nothing."

| File | What it holds | Who writes it |
| --- | --- | --- |
| [decision-register.md](decision-register.md) | One row per decision, with its ID, the question, the decision, the owner's words, and the date and place. A row can hold a proposal in place of the owner's words, as DSBP-DEC-0153 does. A second table lists questions a review raised, and the decision that closed each one. | Edited by hand. |
| [owner-answers/](owner-answers/) | The owner's words behind some decisions, one file per decision or range of decisions, such as [DSBP-DEC-0417-to-0418.md](owner-answers/DSBP-DEC-0417-to-0418.md). All but one file give a date. Some files also give the question the owner was asked. | Edited by hand. The decision register links to these files. `../GOAL.md` links to four of them. |
| [delegated-review-evidence.md](delegated-review-evidence.md) | Excerpts that preserve the delegated review verdicts behind some decisions, and the SHA-256 and steps to verify the archived review bundle. | Edited by hand. |
| [predecessor-decision-packets.md](predecessor-decision-packets.md) | A guide to the decision packets that the predecessor prepared on 14 October 2026, which stay in the sealed 1.2 tree. | Edited by hand. |
| [coverage.md](coverage.md) | The status of each of the 16 Level 1 process areas, what the model covers, and the evidence and boundary checks for each. The owner approved all 16 under DSBP-DEC-0405. | Edited by hand. |
| [skill-gaps.csv](skill-gaps.csv) | 71 rows, each a place where the shared ontology skill fell short: the need, what the build did instead, the proposed change to the skill and its status. | Edited by hand. `../validation/dsbp_graph.py` reads it. |
| [baseline-manifests.csv](baseline-manifests.csv) | The 25 predecessor 1.2 release manifests, each with its SHA-256. | Edited by hand. Check V1 in `../validation/dsbp_checks.py` reads it. |
| [company-terms.csv](company-terms.csv) | 32 company terms that check V5 scans for, each with its case rule, kind and reason. | Edited by hand. Check V5 in `../validation/dsbp_checks.py` reads it. |
| [company-terms-allowed.csv](company-terms-allowed.csv) | One phrase that contains a listed term but may appear, with the reason. | Edited by hand. Check V5 reads it with the terms list. |
| [build_source_register.py](build_source_register.py) | The builder of the source register. It reads the batches' source lists, the 1.2 source review, the Core source map, the survey register and the working ontology. | Edited by hand. |
| [sources.csv](sources.csv) | 978 rows: one per source, plus one per module for the standards-by-module table. Its columns are the address, title, publisher, version, access date, tier, status and what cites it. Not every row fills every column: the standards-by-module rows put the standards in the title and leave the address, publisher, version, access date and tier empty. | `build_source_register.py` |
| [sources.md](sources.md) | The counts of the source register and its flagged sources. | `build_source_register.py` |
| [source-log.csv](source-log.csv) | The records that the working release cites as a source, 852 rows, with their aliases, status and any flag. | `build_source_register.py` |
| [core-source-trace.csv](core-source-trace.csv) | 1,955 rows, one per source citation or comparison of a Core process. | `build_source_register.py` |
| [test_source_register.py](test_source_register.py) | The test of the source register. It fails when a written file differs from a fresh build, or when the release cites a source that no list holds. | Edited by hand. |
