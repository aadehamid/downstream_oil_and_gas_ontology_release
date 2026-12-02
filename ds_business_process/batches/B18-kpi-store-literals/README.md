# Batch B18: the literals that say "KPI Store"

Status: applied, DSBP-DEC-0089 (decided, delegated under DSBP-DEC-0040). The batch changes no text of the core: batch B17's script still writes the release files, and B17's test still compares them byte for byte. (Note of 2026-12-01: batch B19's script took the release files and their byte comparison over, DSBP-DEC-0090, and batch B20's took them over from B19's, DSBP-DEC-0091.) `classify.py` writes `kpi-store-literals.csv` from the core, and this batch's test checks the file against a fresh run.

## Why

Batch B17's description introduces the predecessor once, as "KPI Store 1.2", called "1.2". Its review found that 46 other literals of the core say "KPI Store" in another sense, and B17 listed them as open (DSBP-DEC-0088).

## What the 46 literals mean

Each uses "KPI Store" for the product's own KPI governance: the route that 1.2's business-process architecture playbook states as its measurement/KPI rule (rule 12). Process metrics are evidence-layer, and candidate KPIs become enterprise KPIs only through the KPI Store (Enterprise Measurement Catalog, then Candidate KPI Register, then Enterprise KPI Catalog); no process approves or publishes KPIs. The literals apply that rule in three ways: scope notes that route candidate KPIs through the KPI Store or leave its governance out of scope, key input flows that read "KPI Store classification rules" and output flows that are "KPI Store-routed", and notes and provenances that cite the rule.

The task asked for three kinds:

| Kind | Literals | What the batch does |
|---|---|---|
| (a) a mention of the predecessor as a past model, which can now say "1.2" | 0 | nothing to do: in each literal the KPI Store governs KPIs now, so "1.2" would make a process route its KPIs through the predecessor |
| (b) one company's own KPI governance practice | 0 | none is marked: the rule is the product's design, which GOAL.md's done line 5 migrates ("the KPI Store and intake pack"), not a practice a company's records define |
| (c) generic wording with a neutral term already in the core or GOAL.md | 0 | nothing to do: the core does hold "enterprise KPI governance (KPI Store workstream)" and "enterprise KPI governance (KPI Store)" on DSBP-P-000545, and "KPI workstream" 36 times, but those name the governance or the workstream that owns it, while "KPI Store" names the thing KPIs route through, so swapping either in would change the claims |

So all 46 wait, unchanged, for the batch that migrates the KPI Store and settles what the release calls it.

## The record

`kpi-store-literals.csv` has one row per literal (process ID, field, and how many times it says "KPI Store"). It leaves out the core's description, which names KPI Store 1.2.

| Field | Literals |
|---|---|
| scopeNote | 27 |
| keyInputFlow | 6 |
| primaryOutputFlow | 6 |
| editorialNote | 4 |
| provenance | 3 |
| all | 46 |

The 46 literals are on 28 processes and say "KPI Store" 79 times.

## Still open

- The 46 literals on 28 processes, 79 occurrences, wait for the batch that migrates the KPI Store (GOAL.md, done line 5) and names what the release calls it; the title of the core waits for the owner's answer, DSBP-Q-B17-1 (note of 2026-12-01: B19 applies the title the owner chose, DSBP-DEC-0090, which closes it).
- "KPI Store" is not in the terms register; that batch adds it, in the sense it settles.
- The record finds the string "KPI Store", not every reference to the governance: 13 literals on 11 processes say "KPI workstream" without "KPI Store" and are not in `kpi-store-literals.csv`. That batch reads them too.

## Tests

`test_b18_kpi_store_literals.py` was written first:
- `kpi-store-literals.csv` equals a fresh run of `classify.py` on the release core, byte for byte, and its rows are exactly the literals of the core that say "KPI Store", leaving out the description.
- The README's counts (the table, 46, 28 and 79, wherever the README states them, and the 13 "KPI workstream" literals on 11 processes) are read from its own lines and match the file and the core.
- The release core is still B17's build: the batch changed no text (B17's test makes the byte comparison). (Note of 2026-12-01: batch B19, DSBP-DEC-0090, changes the core's title on top of B17's build, which adds no "KPI Store" literal, and its test now makes the byte comparison.)
- No literal replaced "KPI Store" with "1.2": no literal of the core outside the description says "KPI Store 1.2", and the description is B17's.

(Note of 2026-12-02: batch B45, DSBP-DEC-0120, lifts Marketing steps into their parents' scope notes word for word, so some of these literals now sit on the parents, with the same 79 occurrences. This record's test now reads the core as batch B17 builds it, the core the record describes; B45's test checks that the release core still says "KPI Store" 79 times outside the description.)
