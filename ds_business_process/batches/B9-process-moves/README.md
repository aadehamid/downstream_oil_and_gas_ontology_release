# Batch B9: four process-map moves the owner chose

Status: applied, DSBP-DEC-0077. The moves are decided by the owner, from the decision card of 2026-12-01 (option "All four moves"). Where the card's fourth move left Refined Product Demand Management without a home, the new parent is Claude's choice, which the owner can redirect. `build_candidate.py --out --map-out --approved-out` applies the batch on top of batch B8 and writes the working core, `../../ontology/core/core.ttl`, with `../../migration/core-process-map.csv` and `../../migration/core-approved.txt`. This batch's test takes the byte comparison over from B8's (DSBP-DEC-0050).

## Why

A grouping's definition must fit every process under it: each narrower process must be a way of doing the grouping's work (the parent test, DSBP-DEC-0065). Several groupings already have enough public sources for a definition, and still fail that test because one child sits in the wrong place: its work belongs to another area. More sources cannot fix that; moving the child can. Moving a process is a change to the process map, which is the owner's to make, so the moves were put to the owner first (the proposal of 2026-12-01, kept in the project's files outside this repository).

## The moves

`moves.csv` lists each move: the process, its label, its parent in B8's core, its new parent and the reason.

| Process | From | To | Level before, after | Processes moved with it |
|---|---|---|---|---|
| Regulatory & Compliance (DSBP-P-000339) | Settlements & Accounting (DSBP-P-000305) | Supply & Trading (DSBP-P-000229), beside Settlements & Accounting | 4, 3 | 10 |
| Terminal Operations Management (DSBP-P-000395) | Products Distribution Management (DSBP-P-000390) | Terminal Services (DSBP-P-000694), under Midstream & Logistics | 4, 3 | 3 |
| Operational Accounting (DSBP-P-000632) | Marketing (DSBP-P-000399) | Finance (DSBP-P-000679) | 3, 2 | 26 |
| Supply Network Participation Analysis (DSBP-P-000378) | Refined Product Supply Chain Management (DSBP-P-000377) | Market Analysis & Insight (DSBP-P-000400) | 4, 4 | 3 |
| Refined Product Demand Management (DSBP-P-000382) | Refined Product Supply Chain Management (DSBP-P-000377) | Marketing & Sales Operations Planning (DSBP-P-000522) | 4, 4 | 3 |

The proposal named no home for Refined Product Demand Management. It joins Marketing & Sales Operations Planning, whose definition already covers forecasting; Demand Forecasting under Planning, Scheduling & Optimization was the other candidate, but it is a planning stage whose own sources are still sought, and Refined Product Demand Management's own notes keep its operational demand picture apart from the published forecast that planning makes. The owner can redirect it.

For each row the script:
- replaces the process's one parent link with one to the new parent;
- sets the taxonomy level of the process and of every process below it, so that each stays one level below its parent (check V4);
- adds the move to the process's migration-map row, after its note, as "moved from (old parent) to (new parent) (DSBP-DEC-0077)". The IRI and the status `retained` do not change: the concept lives on under the same IRI.

Nothing else changes. The 43 processes whose parent or level changes join the approved list for check V3.

## Result

- The core still holds 556 processes, and 22 still cite nothing.
- Checks V2 to V4 and V6 to V8 pass on the core this batch builds, with the approved list it writes. Check V5 does not change.
- `check_taxonomy.py` fails only where B7's `taxonomy-known.csv` says.
- The groupings left behind can now be sourced: Settlements & Accounting, Products Distribution Management and Refined Product Supply Chain Management. Marketing still fails the parent test on New Product & Service Development (DSBP-P-000492), which no move here touches.

## What this does not do, and the follow-ups

The batch moves processes and nothing else. These texts and tags still describe the old positions, and are left for the parts that source or rewrite them:
- Terminal Operations Management's scope note says the capability sits in the Supply & Trading taxonomy because it supports marketing and distribution supply operations. It now sits under Midstream & Logistics.
- Products Distribution Management's definition still names terminal operations, and Refined Product Supply Chain Management's still names generating the demand forecast. Both definitions are 1.2's and wait for their sources; the parts that source them write them without the moved work.
- Supply & Trading's scope note lists its children and does not name trading compliance, which is now one of them.
- Finance's scope note says a business area's own transaction accounting, such as Supply & Trading's settlements and accounting, stays with that area's processes. Operational Accounting, the commercial side's invoicing, receivables and collections, now sits under Finance. The part that sources Operational Accounting should say how the two fit.
- The processes keep their domain tags: Terminal Operations Management and the three processes under it still name Commercial & Marketing as their responsible domain, and 26 of the 27 under Operational Accounting name Commercial & Marketing or cross-functional. Whether a moved process changes its responsible domain is a question for the batch that reviews those tags.

## The tests, written first

`test_b9_process_moves.py` was written before the release files were rebuilt, and failed on them until they were:
- `moves.csv` is the owner's four moves, five processes, and each row matches B8's core: the label, the one parent, a new parent that is a process and is not below the moved process.
- On the core this batch builds, each moved process has its new parent as its one parent, every process in a moved subtree sits one level below its parent, and each moved subtree keeps every process it had.
- Nothing else differs from B8's core: only the five parent links and the levels in the moved subtrees change, and the core keeps the same subjects.
- Each moved process's map row gains the neutral note of its move and keeps its status `retained`; no other map row changes.
- The count of processes that cite nothing stays at 22, and the approved list gains exactly the processes that changed.
- Checks V2 to V4 and V6 to V8 pass, and the taxonomy gate holds with B7's list of known failures.
- The list is refused when a row has a code that is not a neutral ID, moves a process twice, gives the old parent as the new one, has no reason or other columns, or does not match B8's core.
- DSBP-DEC-0077 is recorded as the owner's decision, citing the card.
- The release files equal a fresh build, byte for byte, and B3's old approved list is gone (both taken over from B8's test).
