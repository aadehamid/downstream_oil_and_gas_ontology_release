# Where each part of 1.2 went

Release 1.0 replaces the company-specific release 1.2, which this page calls the predecessor. Each guide of 1.0 that replaced a 1.2 document keeps a section that maps the old document to its place in 1.0. This page lists those sections, so you can find them in one place. The guides describe 1.0; read a trace section only when you start from a 1.2 document.

The trace sections stay in their guides. Frozen tests in `batches/B66-release-file-map/` read some of them where they are, in `README.md`, `HANDOUT.md`, `HOW-TO-UPDATE.md`, `KNOWN-OPEN-ITEMS.md`, `projection/README.md` and `regression/README.md`. The other guides keep their trace sections too, so readers find each one where it was before (decision DSBP-DEC-0426).

| You start from | Read |
| --- | --- |
| The 1.2 release overview | [Trace to the predecessor release overview](README.md#trace-to-the-predecessor-release-overview) in `README.md` |
| The 1.2 handout | [Trace to the predecessor handout](HANDOUT.md#trace-to-the-predecessor-handout) in `HANDOUT.md` |
| The 1.2 update guide | [Trace to the predecessor update guide](HOW-TO-UPDATE.md#trace-to-the-predecessor-update-guide) in `HOW-TO-UPDATE.md` |
| The 1.2 upgrade program, its tool path list and its tests | [Trace the predecessor upgrade program](HOW-TO-UPDATE.md#trace-the-predecessor-upgrade-program) in `HOW-TO-UPDATE.md` |
| The 1.2 operator guide, the root `KNOWN-OPEN-ITEMS.md` of 1.2 | [Trace to the predecessor operator guide](KNOWN-OPEN-ITEMS.md#trace-to-the-predecessor-operator-guide) in `KNOWN-OPEN-ITEMS.md` |
| The 1.2 ontology open-items guide | [Trace to the predecessor ontology guide](KNOWN-OPEN-ITEMS.md#trace-to-the-predecessor-ontology-guide) in `KNOWN-OPEN-ITEMS.md` |
| The 1.2 business closeout questions: its 18 points and three conditions for reopening work | [Earlier business closeout questions](KNOWN-OPEN-ITEMS.md#earlier-business-closeout-questions) in `KNOWN-OPEN-ITEMS.md` |
| Questions from the 1.2 module changelogs | [Earlier module changelog questions](KNOWN-OPEN-ITEMS.md#earlier-module-changelog-questions) in `KNOWN-OPEN-ITEMS.md` |
| Process and value-stream gaps carried from 1.2 | [Earlier process and stream gaps](KNOWN-OPEN-ITEMS.md#earlier-process-and-stream-gaps) in `KNOWN-OPEN-ITEMS.md` |
| The 1.2 Ontology folder README, Business Process Architecture Playbook, Ontology guide or End-to-end walkthrough | [Find the successor to a predecessor guide](ONTOLOGY-GUIDE.md#find-the-successor-to-a-predecessor-guide) in `ONTOLOGY-GUIDE.md` |
| The 1.2 store runbook, with its setup checker, local settings, store runner and local Neo4j loader | The section "Trace the 1.2 store runbook" in [`projection/ontology-stores-runbook.md`](projection/ontology-stores-runbook.md) |
| The 1.2 skill run | [Trace to the predecessor skill run](projection/README.md#trace-to-the-predecessor-skill-run) in `projection/README.md` |
| The 1.2 Fuseki loader | [Trace to the predecessor Fuseki loader](projection/README.md#trace-to-the-predecessor-fuseki-loader) in `projection/README.md` |
| The 1.2 Databricks loader and its tests | [Trace the predecessor Databricks loader](projection/README.md#trace-the-predecessor-databricks-loader) in `projection/README.md` |
| The 1.2 Databricks notebook, its tests and its TOML compatibility helper | [Trace the predecessor Databricks notebook](projection/README.md#trace-the-predecessor-databricks-notebook) in `projection/README.md` |
| The 1.2 Databricks environment settings, example and tests | [Trace the predecessor Databricks settings](projection/README.md#trace-the-predecessor-databricks-settings) in `projection/README.md` |
| The 1.2 discovery-runs guide and its cut records | [Trace the predecessor records](projection/discovery-records.md#trace-the-predecessor-records) in `projection/discovery-records.md` |
| The 1.2 deployment comparison program and its tests | [Trace the predecessor comparison](projection/discovery-records.md#trace-the-predecessor-comparison) in `projection/discovery-records.md` |
| The 1.2 cut program, its tests and fixtures | [Trace the predecessor cut and its fixtures](projection/discovery-records.md#trace-the-predecessor-cut-and-its-fixtures) in `projection/discovery-records.md` |
| The 1.2 propose and apply commands | [Trace the earlier propose and apply commands](intake/README.md#trace-the-earlier-propose-and-apply-commands) in `intake/README.md` |
| The optional AI stages of 1.2 intake | [Trace the earlier AI intake workflows](intake/README.md#trace-the-earlier-ai-intake-workflows) in `intake/README.md` |
| The 1.2 APQC crosscheck report and its scope decisions | [Predecessor APQC review](regression/README.md#predecessor-apqc-review) in `regression/README.md` |
| The 1.2 vendor guide | [Trace the earlier vendor guide](ontology/system/README.md#trace-the-earlier-vendor-guide) in `ontology/system/README.md` |
| The 1.2 workspace reader and its tests | [Trace the predecessor workspace discovery](ontology/technical-graph/README.md#trace-the-predecessor-workspace-discovery) in `ontology/technical-graph/README.md` |
| The 1.2 ontology view, its package reader and its tests | [Trace the predecessor ontology view](ontology/technical-graph/README.md#trace-the-predecessor-ontology-view) in `ontology/technical-graph/README.md` |
| The 1.2 workspace graph loader and its tests | [Trace the predecessor workspace graph loader](ontology/technical-graph/README.md#trace-the-predecessor-workspace-graph-loader) in `ontology/technical-graph/README.md` |

The store runbook row links the whole file. Its heading has a dot in "1.2", and GitHub and the HTML pages spell that anchor differently.

The file ledgers in `migration/` (the `*-files.csv` files) record where each group of 1.2 files went. The [file map builder](batches/B66-release-file-map/README.md) checks that the ledgers cover every file of the pinned 1.2 tree. A batch record under `batches/` traces a predecessor file only when that batch replaced one.
