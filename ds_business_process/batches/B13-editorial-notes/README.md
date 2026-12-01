# Batch B13: the rewrite of 1.2's editorial notes, part 1

Status: applied, DSBP-DEC-0084 (decided, delegated under DSBP-DEC-0040). `build_candidate.py --out --map-out --approved-out` applies the batch on top of batch B12 and wrote the working core, `../../ontology/core/core.ttl`, with `../../migration/core-process-map.csv` and `../../migration/core-approved.txt`, until batch B14's script took over those files on top of this one's result (DSBP-DEC-0085). This batch's test took the byte comparison over from B12's (DSBP-DEC-0050) and handed it on to B14's.

## Why

BUILD-STATUS names a batch that rewrites 1.2's editorial notes, and names two of its notes: the earlier change that 1.2's intake note gives by its number, for which the stand-alone check lets the core keep an exception; and the implementation hold Develop Strategic Business Plan still carries. Batch B12's README names a third: the bare "no PTC" on DSBP-P-000596. Each is a small fix that needs no new source. The rest of the rewrite is large (see "Still open"), so this part takes these three and nothing else.

## What changes

`passages.csv` replaces 4 passages, one occurrence each, on 4 processes. Its old column is read with HTML entities decoded, so the number sign is written `&num;` and this batch's files name no reference number.

| Process | Field | Was | Now |
|---|---|---|---|
| Downstream Operations (DSBP-P-000676) and Enabling Functions (DSBP-P-000677), the two scheme roots | editorial note | "because the post-&num;31 gate requires them on newly approved rows": the gate as it stood after an earlier change of 1.2, given by its number | "because 1.2's approval gate, as it stood after an earlier change of 1.2, requires them on newly approved rows" |
| DSBP-P-000596 | provenance | "(logged, no PTC)": no parked tree change was raised | "(logged, with no parked tree change raised)" |
| Develop Strategic Business Plan (DSBP-P-000144) | provenance | ended "Parent Commercial Development tombstoned (owl:deprecated) pending that decision.", the enterprise strategy-ownership decision | keeps that sentence and adds: "The owner's decision DSBP-DEC-0026 settled it: this process went under the new Strategy & Business Development area, and Commercial Development stays retired, so batch B13 lifts the hold (DSBP-DEC-0084)." |

`holds.csv` lifts 1 hold. Develop Strategic Business Plan loses its hold status (the implementation hold) and its hold reason, which repeated its provenance. 1.2 held it until someone decided who owns enterprise strategy. The owner decided in round 2 (DSBP-DEC-0026). Batch B3 then moved the process under the new Strategy & Business Development area (DSBP-DEC-0050), and batch B5 defined it (DSBP-DEC-0053). B5's README said this batch would lift the hold. No other process carries a hold status. The hold-status code list keeps all five of its values.

The stand-alone check (`scripts/check_standalone.py`) no longer finds a reference number in the core. So `scripts/standalone-exceptions.txt` loses its line for the core, the check's test no longer allows the core among the files that may hold an exception, and the pinned count of exceptions falls from 45 to 44 (`scripts/test_check_standalone.py`, `scripts/pinned-tests.txt`). After the release cut removes the memory skill's line, the count will be 43.

Each process a list changes gets the change note "Revised by batch B13 under DSBP-DEC-0084."

No IRI, concept or migration-map row changes, and every date stays. 4 processes change. 3 join the approved list for check V3; DSBP-P-000144 was on it already. The core still has 556 processes, and 19 still cite nothing.

## Result

Check V5 does not change: 1,031 failures before and after. None of these marks is a pattern V5 looks for. The core's text has no number sign before a number, and no "PTC".

## Still open

The rest of the rewrite of 1.2's editorial notes. These are the marks of 1.2's working method that its notes keep, counted on this batch's core:
- 1,091 batch numbers ("Batch 42") on 482 concepts;
- 239 review shorthands such as "b26 precedent" on 113;
- 123 step names ("Step 3d") on 121;
- 29 option letters ("Option A") on 25;
- the old process codes ("CM-1-1-4"), in scope notes and input flows as well as notes.

The old process codes also name the predecessor's tree, so the part that takes them needs the migration map's IRIs. Develop Strategic Business Plan's provenance keeps such marks too ("Option A", "Step 3d tree pass") until that part.

B6's 12 source comments call the predecessor "1.2", and the core does not introduce it yet; the same is true of B11's and B12's new passages and of this batch's. They wait for the slice that rewrites the core's title and description, which names 1.2 there once. (Note of 2026-12-01: B17, DSBP-DEC-0088, introduces 1.2 in the core's description; the title stays the owner's. Note of 2026-12-01: B19 applies the title the owner chose, DSBP-DEC-0090.)

## Tests

`test_b13_editorial_notes.py` was written before the release files were rebuilt, and failed on them until they were:
- `passages.csv` is the 4 rows above, on 4 processes. Two of them read a number sign from its entity, and the file holds none. `holds.csv` is the 1 row above.
- A passage row is refused for any of these: an ID that is not a neutral process ID, an unknown field, an empty or unchanged new passage, a count that is not a whole number of 1 or more, or no reason. So is a row whose new passage still carries a reference number, "PTC", a working trace or a company term, or that drops, changes or adds a date, or that repeats another row.
- A hold row is refused for any of these: an ID that is not a neutral process ID, a value that is not a hold, no decision ID, or no reason.
- Each passage is replaced. No literal of the core names a change by a number sign and digits, or says "PTC". The exceptions file has no line for DS_Business_Process, and the core file has no line the stand-alone check would report.
- DSBP-P-000144 carries no hold status and no hold reason, no process carries a hold status, and the code list keeps the implementation hold.
- V5 is the same 1,031 failures before and after.
- No IRI, process or map row changes. Only the passages' fields, the lifted hold and the processes' change notes differ from B12's core.
- 4 processes change, 3 join the approved list, and 19 processes still cite nothing.
- A row that does not match B12's core is refused: an unknown process, a passage not found as often as stated, or a hold the process does not carry.
- The release checks pass, and the taxonomy gate holds.
- The release files equal a fresh build, byte for byte, and B3's old approved list is gone (both taken over from B12's test, and handed on to B14's test, DSBP-DEC-0085, and from it to B15's, DSBP-DEC-0086, and to B16's, DSBP-DEC-0087, and to B17's, DSBP-DEC-0088, and to B19's, DSBP-DEC-0090).
