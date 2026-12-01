# Batch B9: four process-map moves the owner chose

Status: applied. Part 1, the moves, is DSBP-DEC-0077; part 2, the follow-ups the moves left (`followups.csv`), is DSBP-DEC-0079 (proposed, delegated under DSBP-DEC-0040, pending the independent review). The moves are decided by the owner, from the decision card of 2026-12-01 (option "All four moves"). Where the card's fourth move left Refined Product Demand Management without a home, its new parent, Supply & Trading, is Claude's provisional choice, delegated under DSBP-DEC-0040, which the owner can redirect. `build_candidate.py --out --map-out --approved-out` applies the batch on top of batch B8 and writes the working core, `../../ontology/core/core.ttl`, with `../../migration/core-process-map.csv` and `../../migration/core-approved.txt`. This batch's test takes the byte comparison over from B8's (DSBP-DEC-0050).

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
| Refined Product Demand Management (DSBP-P-000382) | Refined Product Supply Chain Management (DSBP-P-000377) | Supply & Trading (DSBP-P-000229), beside Refined Product Supply Chain Management, provisionally | 4, 3 | 3 |

The proposal named no home for Refined Product Demand Management. It sits provisionally under Supply & Trading, beside the grouping it leaves, the parent that claims least: its own definition puts its demand picture "on the supply side", for supply operations, replenishment and trading coordination, and its child Manage Refined Product Exchanges (DSBP-P-000384) plans the use of product exchanges, work that Supply & Trading's sourced definition names ("Buy, sell, exchange and trade"). Two other homes were weighed and not taken. Marketing & Sales Operations Planning (DSBP-P-000522) names forecasting only as something its go-to-market detail enables, and would then fail the parent test (the independent review's round 1, finding 1). Demand Forecasting, under Planning, Scheduling & Optimization, is a planning stage whose own sources are still sought, and Refined Product Demand Management's notes keep its operational demand picture apart from the published forecast that planning makes. The owner can redirect it.

For each row the script:
- replaces the process's one parent link with one to the new parent;
- sets the taxonomy level of the process and of every process below it, so that each stays one level below its parent (check V4);
- adds the move to the process's migration-map row, after its note, as "moved from (old parent) to (new parent) (DSBP-DEC-0077)". The IRI and the status `retained` do not change: the concept lives on under the same IRI.

Nothing else changes. 47 processes change: 46 change level (the whole subtrees of Regulatory & Compliance, 11, Terminal Operations Management, 4, Operational Accounting, 27, and Refined Product Demand Management, 4), and Supply Network Participation Analysis changes parent only. 46 of them join the approved list for check V3; the 47th, Terminal Operations Management (1.2's CM-1-2-7-2), was on it already.

## Result

- The core still holds 556 processes, and 22 still cite nothing (note of 2026-12-01: 19 since B7's part 13, DSBP-DEC-0078, sourced the three groupings these moves unblocked).
- Checks V2 to V4 and V6 to V8 pass on the core this batch builds, with the approved list it writes. Check V5 does not change.
- `check_taxonomy.py` fails only where B7's `taxonomy-known.csv` says.
- The groupings left behind can now be sourced: Settlements & Accounting, Products Distribution Management and Refined Product Supply Chain Management (note of 2026-12-01: B7's part 13, DSBP-DEC-0078, sources all three). Marketing still fails the parent test on New Product & Service Development (DSBP-P-000492), which no move here touches.

## What this does not do, and the follow-ups

Part 1 moves processes and nothing else. What follows still described the old positions, or had not been tested against the new ones, and was left for the parts that source or rewrite it (note of 2026-12-01: part 2 of this batch and B7's part 14, both DSBP-DEC-0079, close what the notes below say; the definition review's part 14 notes, `../B7-sources/definition-review.md`, record each parent test).

The groupings that received a process must pass the parent test again (DSBP-DEC-0065), or the moves only shift the failure:
- Finance (DSBP-P-000679) has a sourced definition, tested before Operational Accounting joined it. It names planning and budgeting, internal control and filings, cash and debt, and employment and income taxes; invoicing, receivables and collections are not among them (note of 2026-12-01: B7's part 14 adds invoicing the customers and accounting for the revenue, what they owe and pay, and what is not expected to be collected; the test passes with judgement calls and fails for the two indirect tax processes, which stay open).
- Terminal Services (DSBP-P-000694) has a sourced definition, the terminal's service to its customers, tested before Terminal Operations Management joined it (note of 2026-12-01: it passes, with the fleet as a judgement call, and B7's part 14 rewrites its scope note).
- Supply & Trading (DSBP-P-000229) has a sourced definition, tested before Regulatory & Compliance and Refined Product Demand Management joined it (note of 2026-12-01: it passes with both as judgement calls, and its definition is unchanged).
- Market Analysis & Insight (DSBP-P-000400) still has 1.2's unsourced definition, and waits with the other Marketing processes (note of 2026-12-01: it still waits; no three companies, standard or regulator describing market analysis as work have been found).

Texts on the moved processes and their neighbours that still describe the old positions:
- Terminal Operations Management's first scope note says the capability sits in the Supply & Trading taxonomy because it supports marketing and distribution supply operations. Its second scope note, Terminal Services' scope note and Terminal Loading's (DSBP-P-000427) set Terminal Services and Terminal Operations Management apart, as the service to customers and the running of the site; Terminal Operations Management is now part of Terminal Services (note of 2026-12-01: part 2 rewrites both of its notes and Terminal Loading's, and B7's part 14 Terminal Services'; the 1.2 codes in its first note stay for the batch that rewrites 1.2's notes).
- Products Distribution Management's definition still names terminal operations, and Refined Product Supply Chain Management's still names generating the demand forecast. Both definitions are 1.2's and wait for their sources; the parts that source them write them without the moved work (note of 2026-12-01: B7's part 13, DSBP-DEC-0078, rewrites both without it).
- Supply & Trading's scope note lists its children and names neither trading compliance nor refined-product demand management, which are now among them (note of 2026-12-01: part 2 adds both to the list, and states that the published demand forecast stays with Planning, Scheduling & Optimization).
- Finance's scope note says a business area's own transaction accounting, such as Supply & Trading's settlements and accounting, stays with that area's processes. Operational Accounting, the commercial side's invoicing, receivables and collections, now sits under Finance. The part that sources Operational Accounting should say how the two fit (note of 2026-12-01: B7's part 14 rewrites that sentence: Operational Accounting is part of Finance, and Settlements & Accounting keeps Supply & Trading's settlement and accounting).
- Operational Accounting's subtree treats Finance as an outside approver, for example "under Finance-approved policy" and "Finance-approved methodologies" on Manage Cash Application, A/R & Revenue Accounting (DSBP-P-000639), Perform Revenue Accounting (DSBP-P-000645), Manage Accounting, Regulatory Reporting and Compliance (DSBP-P-000651) and Analyze and Calculate Accruals (DSBP-P-000654). The processes are now Finance's own (note of 2026-12-01: Finance's scope note, from B7's part 14, reads the Finance they name as the rest of Finance, so those texts are left as they are).
- Supply Network Participation Analysis's notes call its work "supply-economics" analysis and exclude the commercial segmentation, pricing and customer strategy of "the Marketing processes"; it now sits under Marketing (note of 2026-12-01: part 2 makes them "the other Marketing processes"; supply-economics analysis is still what it does).
- Manage Refined Product Exchanges (DSBP-P-000384), under Refined Product Demand Management, stays in Supply & Trading under the provisional placement; if the owner redirects Refined Product Demand Management elsewhere, its exchange work would leave the area whose sources name exchange, a process-map question for the owner (still open).

The tags:
- The responsible-domain tags: Terminal Operations Management and the three processes under it still name Commercial & Marketing, now under Midstream & Logistics; 26 of the 27 processes in Operational Accounting's subtree name Commercial & Marketing (23) or Cross-functional (3), and the root carries no tag itself.
- The `businessDomain` tags: the 4 processes of Terminal Operations Management's subtree carry `commercial` under Midstream & Logistics, and in Operational Accounting's subtree 23 carry `marketing` and 3 `cross-functional` under Finance.
- Whether a moved process changes its tags is a question for the batch that reviews them (note of 2026-12-01: part 2 decides it, below).

## Part 2: the follow-ups (DSBP-DEC-0079)

`followups.csv` lists what the moves left, one row per change, and the script applies it after the moves. Each row has its reason.
- `text` rows replace one passage of a scope note, a passage that must occur exactly once in that process's notes: Supply & Trading's list of its children gains the operational demand picture for refined products and trading compliance, and its boundary with Planning, Scheduling & Optimization names the published demand forecast; Terminal Operations Management's first note places it in Terminal Services, under Midstream & Logistics, and its second calls it part of Terminal Services, beside Terminal Loading; Terminal Loading's note says Terminal Operations Management is also part of Terminal Services; Supply Network Participation Analysis's note leaves commercial segmentation, pricing and customer strategy to "the other Marketing processes". The changes add no claim, so they cite no source.
- `tag` rows set a domain tag on a process and every process below it that carries the old value. A moved process takes the business domain its new siblings carry, where they carry one, a judgement call recorded in B7's definition review: the 23 processes under Operational Accounting tagged `marketing` become `finance`, with the deprecated literal "Finance", as on Finance's own processes, and the 3 tagged `cross-functional` keep that tag; the 4 processes of Supply Network Participation Analysis's subtree become `marketing`, as Market Analysis & Insight's other processes are. Terminal Operations Management's subtree keeps `commercial`: the domain list has no value for Midstream & Logistics, and the core's other processes there carry none or keep their 1.2 tag, as Terminal Loading does.
- Each process a row changes gets a change note naming DSBP-DEC-0079. 30 processes change: Supply & Trading, Terminal Operations Management, Terminal Loading, the 23 under Operational Accounting, and Supply Network Participation Analysis with the 3 below it. Those 3 join the approved list; the other 27 were on it.

Finance's and Terminal Services' own texts are B7's rows, so B7's part 14 changes them; Finance's scope note, which now reads the Finance that Operational Accounting's processes name as an approver as the rest of Finance, leaves those processes' texts as they are.

## The tests, written first

`test_b9_process_moves.py` was written before the release files were rebuilt, and failed on them until they were:
- `moves.csv` is the owner's four moves, five processes, with the one provisional parent that is Claude's, and each row matches B8's core: the label, the one parent, a new parent that is a process and is not below the moved process or inside another row's moved subtree.
- On the core this batch builds, each moved process has its new parent as its one parent, every process in a moved subtree sits one level below its parent, and each moved subtree keeps every process it had.
- Nothing else differs from B8's core: only the five parent links and the levels in the moved subtrees change, and the core keeps the same subjects.
- Each moved process's map row gains the neutral note of its move and keeps its status `retained`; no other map row changes.
- The count of processes that cite nothing stays at 22 (19 since B7's part 13); 47 processes change, and the approved list gains exactly the 46 of them that were not on it.
- Checks V2 to V4 and V6 to V8 pass, and the taxonomy gate holds with B7's list of known failures.
- The list is refused when a row has a code that is not a neutral ID, moves a process twice, gives the old parent as the new one, has no reason or other columns, does not match B8's core, or gives a new parent inside another row's moved subtree.
- DSBP-DEC-0077 is recorded as the owner's decision, citing the card, with the provisional parent as delegated, and is recorded as decided only with the independent reviewer's words quoted.
- Part 2 (written before the release files were rebuilt): `followups.csv` is the six text rows and three tag rows listed; each text row's passage occurs once before and not after, and its new words once after; only scope notes, the two tags and change notes change from the moved core, on 30 processes (5 scope notes, 27 business-domain tags, 23 responsible-domain literals); the moved subtrees carry the tags above; the approved list gains exactly the 3 new processes; 19 still cite nothing. The list is refused when a row has a code that is not a neutral ID, an unknown change or field, no new or an unchanged value, no reason, or repeats another row's value, and applying it is refused when a label differs, a passage does not occur exactly once, a tag value is not in the business domain list, or no process carries the old tag.
- The release files equal a fresh build, byte for byte, and B3's old approved list is gone (both taken over from B8's test).
