# Batch B12: the predecessor's parked-tree-change codes leave the core's texts

Status: applied, DSBP-DEC-0083 (decided, delegated under DSBP-DEC-0040). `build_candidate.py --out --map-out --approved-out` applies the batch on top of batch B11 and wrote the working core, `../../ontology/core/core.ttl`, with `../../migration/core-process-map.csv` and `../../migration/core-approved.txt`, until batch B13's script took over those files on top of this one's result (DSBP-DEC-0084). This batch's test took the byte comparison over from B11's (DSBP-DEC-0050) and handed it on to B13's.

## Why

After batch B11, check V5 (company neutrality) fails on 1,051 places in the core: 1,019 IRIs in the predecessor's namespace, which is the owner's to settle (note of 2026-12-01: the owner approved moving them to the new namespace on the decision card of 2026-12-01, in batches; batch B20, DSBP-DEC-0091, moves the module's 104 terms, its properties, classes and code lists, so 915 such IRIs remained; batch B21, DSBP-DEC-0092, moves the 256 source records, so 659 remained; batch B22, DSBP-DEC-0093, excludes the 639 canonical facts and the 17 scoped sequences on their evidence, so 3 remain), and 32 literals. B11 left one slice of the literals by name: the predecessor's parked-tree-change codes. A "parked tree change" was the predecessor's name for a change to the process tree that it recorded and put off, and each had a code, PTC-001, PTC-001-B or PTC-002. A reader outside the predecessor cannot look the codes up, and the same passages also cite the predecessor's working files by name. Fixing them needs no new source and changes no claim: each passage names the change in words, keeps every date it gave, and KPI Store 1.2 keeps the code and the file name.

## What changes

`passages.csv` replaces 41 passages, 47 occurrences in all, on 13 processes:

| Code or file | What it was | New wording |
|---|---|---|
| PTC-001 | the change, accepted 2026-09-18, that moved nodes out of Refinery Planning: the budget node to Finance, the site-risk node to Refining, and a strategy node that still waits for a home | 1.2's change that moved nodes out of Refinery Planning; "that change" once it is named in the same passage |
| PTC-001-B | the open decision on who owns enterprise strategy | the enterprise strategy-ownership decision |
| PTC-002 | the decision of 2026-09-18 that Refinery Planning decides the crude slate and run rate and Supply & Trading only advises | the slate and run-rate decision; in DSBP-P-000369's scope note, whose exclusion already names that decision, "1.2's ruling on it" |
| the predecessor's log of parked tree changes | the file each PTC was raised in | dropped, since "Parked by 1.2's change ..." and "Raised as a parked tree change in 1.2" already say where |
| the predecessor's process-map file | what the PTC-001 node was checked against | 1.2's process map |
| the PTC-001 tree proposal | the file that approved the new Finance node's placement | 1.2's tree proposal for that change; "that tree proposal" the second time |

The processes are DSBP-P-000004, 000144 (provenance and hold reason), 000145, 000146, 000149, 000360, 000363, 000364, 000366, 000367, 000368, 000369 and 000687.

B11's rows each replaced one occurrence. A row here states a `count`, since a short passage such as "(CM-1-1-4, PTC-002)" recurs in one scope note: the passage must occur exactly that many times, all in one value of the field, and each is replaced. A sentence that began with the code now begins with a capital ("The slate and run-rate decision is honored: ...").

For each process a row changes, the batch adds the change note "Revised by batch B12 under DSBP-DEC-0083."

No IRI, concept or migration-map row changes. Each changed process's map row already carries its 1.2 IRI, and 1.2's own text keeps the codes and file names, so the trace back holds without a map note.

13 processes change. 9 join the approved list for check V3; the other 4 (DSBP-P-000144, 000146, 000149 and 000360) were on it already. The core still has 556 processes, and 19 still cite nothing.

## Result

V5 falls by 20, from 1,051 to 1,031. Each of the 20 was a working-trace failure on a PTC code; V5 reports one trace per text, so the file names behind the codes go with them. No text of the core carries a working trace any more. DSBP-P-000360's scope note loses its code but still fails, on a company passage that waits for a public source.

## What stays

The 12 literal failures left need a new source, a rewording of what the text claims, or the owner:
- the scope notes that describe one company's practice or cite its 10-K (seven processes, DSBP-P-000114, 000347, 000359, 000360, 000365, 000473 and 000657; note of 2026-12-01: batch B23, DSBP-DEC-0094, takes those passages out of the scope notes, keeping 3 as quotations of the companies' filings in `skos:example` and recording the other 4 in its `removed-passages.csv`);
- the core's title and description (note of 2026-12-01: B17, DSBP-DEC-0088, rewrites the description; the title waits for the owner, open question DSBP-Q-B17-1; note of 2026-12-01: B19 applies the title the owner chose, DSBP-DEC-0090, which closes it);
- the definition of the reference-model assumption;
- and, beside them, the 1,019 IRIs in the predecessor's namespace, since namespace hosting is reserved to the owner (DSBP-DEC-0040). (Note of 2026-12-01: the owner approved moving them to the new namespace on the decision card of 2026-12-01, in batches; batch B20, DSBP-DEC-0091, moves the module's 104 terms, its properties, classes and code lists, so 915 such IRIs remained; batch B21, DSBP-DEC-0092, moves the 256 source records, so 659 remained; batch B22, DSBP-DEC-0093, excludes the 639 canonical facts and the 17 scoped sequences on their evidence, so 3 remain.)

## Still open

- The new passages call the predecessor "1.2", as B11's citations do, and the core does not introduce it yet. The slice that rewrites the core's title and description names it there once. (Note of 2026-12-01: B17, DSBP-DEC-0088, introduces 1.2 in the core's description; the title stays the owner's. Note of 2026-12-01: B19 applies the title the owner chose, DSBP-DEC-0090.)
- The same notes keep other marks of the predecessor's working method that V5 does not report: batch numbers ("Batch 18"), its step names ("Step 3d"), option letters ("Option A", "Option 1") and the old process codes (CM-1-1-4 and the like). They wait for the batch that rewrites 1.2's editorial notes, which BUILD-STATUS already names.
- DSBP-P-000596's provenance keeps "(logged, no PTC)": a bare mention that no parked tree change was raised, with no code, so V5 and this batch's test pattern do not catch it. It waits for the same batch. (Note of 2026-12-01: batch B13 spells it out, DSBP-DEC-0084.)

## Tests

`test_b12_parked_changes.py` was written before the release files were rebuilt, and failed on them until they were:
- `passages.csv` is the 41 rows above, 47 occurrences on 13 processes. A row with an ID that is not a neutral process ID, an unknown field, an empty or unchanged new passage, a count that is not a whole number of 1 or more, no reason, or other columns is refused. So is a row whose new passage still carries a trace or a company term, drops or changes a date, or repeats another row.
- Each passage is replaced, every stated occurrence. No code or working file name of the slice is left in any literal of the core.
- V5 falls from 1,051 to 1,031 and gains no new failure. The 20 failures gone are the PTC traces on exactly the 13 changed processes, no working-trace failure is left, and 12 literal failures are left, on the subjects listed above.
- No IRI, process or map row changes. Only the passages' fields and the processes' change notes differ from B11's core.
- 13 processes change, 9 join the approved list, and 19 processes still cite nothing.
- A row that does not match B11's core (an unknown process, a passage not found, or found a different number of times than stated) is refused.
- The release checks pass, and the taxonomy gate holds.
- The release files equal a fresh build, byte for byte, and B3's old approved list is gone (both taken over from B11's test, and handed on to B13's test, DSBP-DEC-0084, and from it to B14's, DSBP-DEC-0085, and to B15's, DSBP-DEC-0086, and to B16's, DSBP-DEC-0087, and to B17's, DSBP-DEC-0088, and to B19's, DSBP-DEC-0090).
