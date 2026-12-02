# Batch B41 (C6): new Human Resources and Information Technology processes

This batch adds 8 processes below two L1 areas that had none: 5 under Human Resources and 3 under Information Technology. It builds the ready rows of batch C6 from the balance sweep (`wave1/balance/COMBINED.md`, section 2, rows 11 to 18). The owner chose to add the ready rows on the additions card of 2026-12-02 02:19 UTC ("Add the 29 ready ones now").

Status: applied to the working core, DSBP-DEC-0116 (decided, delegated under DSBP-DEC-0040, after two independent review rounds and a quick check). `build_candidate.py --out --map-out --approved-out --term-map-out --source-map-out --fact-map-out --removals-out` applies the batch on top of batch B37 and writes the working core, `../../ontology/core/core.ttl`, with the migration map, the approved list, the term map, the source map, the fact map and the removals list under `../../migration/`. This batch's test takes the byte comparison of those files over from B37's (DSBP-DEC-0050). (Note of 2026-12-02: batch B43's test takes the release files over, DSBP-DEC-0118; this batch's script still builds the core B43 builds on.) (Note of 2026-12-02: the batch was built and reviewed on batch B28; on integration it was chained on B37, the last core batch before it in merge order, so the figures below are on B37's core of 580 processes.)

## Why

SEC rules make every refiner describe its human capital (Regulation S-K Item 101) and its cybersecurity risk management (Item 106), and the refiners' annual reports name the work. Yet Human Resources and Information Technology had no process below their L1. The sweep rated cybersecurity critical and the HR processes supporting, except labor relations, which it rated important because U.S. refining bargains with its union on an industry-wide pattern.

## What changes

| Key | New process | Level | Parent | Backed by |
|---|---|---|---|---|
| E-H1 | Recruit Employees | 2 | Human Resources (DSBP-P-000680) | Regulation S-K Item 101 and 5 refiners |
| E-H2 | Train and Develop Employees | 2 | Human Resources | Regulation S-K Item 101 and 6 refiners |
| E-H3 | Set Pay and Benefits | 2 | Human Resources | 5 refiners; the scope note's payroll boundary repeats Human Resources' own scope note |
| E-H4 | Manage Employee and Labor Relations | 2 | Human Resources | 5 refiners; the scope note's pattern rests on the union's pages and one refiner's filing (PBF Energy's) |
| E-H5 | Report on the Workforce | 2 | Human Resources | Regulation S-K Item 101; 1 refiner's headcount as an example |
| E-I1 | Manage Cybersecurity Risk | 2 | Information Technology (DSBP-P-000708) | Regulation S-K Item 106 and 5 refiners |
| E-I1a | Secure Operational Technology | 3 | Manage Cybersecurity Risk | TSA's directive SD Pipeline-2021-02G and 3 refiners |
| E-I1b | Respond to Cybersecurity Incidents | 3 | Manage Cybersecurity Risk | Item 106, TSA's directives 2021-02G and 2021-01G, and 4 refiners |

`expected-changes.csv` holds the rows in batch B3's columns, plus `scope_note` and `sources`. Each new process gets the next neutral ID of this batch's reserved range, DSBP-P-000780 to DSBP-P-000794, in the file's order, so that batches built in parallel never take the same number (the integrator's ID ranges, 2026-12-02 02:27 UTC). They are DSBP-P-000780 to DSBP-P-000787, whichever batch this one is chained on. Each process has a label, a definition, a scope note that draws its boundary with its neighbours, its parent's scheme, its level, its notation, its sources and a change note naming this batch.

The batch adds 5 sources to the core: Regulation S-K Item 106, TSA's two current pipeline security directives, and two pages of the United Steelworkers. The 10-Ks and Item 101 were already in the core. The core gains 8 processes, from 580 to 588. The migration, term, source and fact maps and the removals list are B37's: a new process has no 1.2 predecessor. The approved list gains the 8 IDs and the 5 sources.

`evidence.md` quotes every passage. The 10-K passages were read on sec.gov on 2026-12-02 and found word for word in the saved documents by script, as decision pack 7 (Part 19) asked before Secure Operational Technology could be built. TSA's 2021 press release, which the sweep read, is replaced by the directives in force: SD Pipeline-2021-02G (effective 2026-05-03) and SD Pipeline-2021-01G (effective 2026-01-16). ISO 30414 is not cited, since an ISO page supports no term.

## What stays out

- Rows 19 and 20, Manage Government and Regulatory Affairs and Maintain Corporate Governance and Records, under Legal & External Affairs, were Near on the card: each needs one more passage quoted. They are not built here.
- The two measures the sweep found for this area, employee count and the collective-bargaining share (operational, decision pack 7, E-Q3), belong to the measures stream; they touch no process here.

## Pointers for the integrator

- Train and Develop Employees leaves regulated operator training to Environment, Health & Safety and the pipeline processes. When C1 and C2 are in the core, the scope note can name their processes (C1's process safety training, C2's pipeline operator qualification). (Note of 2026-12-02: on integration, the scope note names Train Process Operators, under Manage Process Safety. C2 added no process for pipeline operator qualification, so the note still says "the pipeline processes" for it.)
- Secure Operational Technology leaves operating supervisory control and data acquisition systems to pipeline control room management, which is C2's Manage Pipeline Control Room. Its scope note names it in words and can name its ID once C2 is in. (Note of 2026-12-02: on integration, the scope note names Manage Pipeline Control Room by its label, as the core's notes name processes.)
- Respond to Cybersecurity Incidents leaves physical emergency response to Environment, Health & Safety (C1). (Note of 2026-12-02: on integration, the scope note names C1's Plan Process Emergency Response and Prevent and Respond to Spills and Releases.)
- Human Resources' own definition (DSBP-P-000680) lists recruiting, training, succession, pay and benefits and workforce reporting, but not labor relations, which its new child Manage Employee and Labor Relations covers. This batch changes no existing process, so a later wording batch can add it.

## Result

Checks V2 (with the term, source and fact maps) to V4 and V6 to V8 pass. V5 stays at 3. `check_taxonomy.py` still fails only where B28's `taxonomy-known.csv` says, 4 times, so this batch keeps B28's list.

## Tests

`test_b41_hr_it_additions.py`:
- The change list's rules hold, and a tampered row is refused: a change other than `new`, a missing or later parent, a level that is not the parent's plus one, a label another concept has, a row with no source, and a source the core holds but never read.
- Each new process has exactly one label, definition, scope note and notation (its ID), its parent and level, its parent's scheme, and at least one complete public source. Its IDs are the first of the reserved range, in order; an ID the core already holds, and more rows than the range holds, are refused.
- Each row cites a tier 1 source or 3 or more companies, and no ISO page. Each of its sources is quoted in `evidence.md`, under its own heading. No new process's text names a company its sources name.
- The core is B37's plus the new processes and sources, and nothing else; the maps and the removals list are B37's.
- V5 stays at 3; checks V2 to V4 and V6 to V8 pass; the taxonomy gate holds with B28's list.
- The README, the decision row and BUILD-STATUS state the figures, computed from the data.
- The release files are what `build_candidate.py` writes, byte for byte, and `scripts/check.sh` runs this test. (Note of 2026-12-02: batch B43's test compares the release files now, DSBP-DEC-0118.)
