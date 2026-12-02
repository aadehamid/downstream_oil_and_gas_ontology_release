# Batch B51: the kpi module's waiting links

Status: decided (DSBP-DEC-0131), after two review rounds and a quick check. The owner approved the scope and its five calls on a decision card of 2026-12-02. Nothing in the module changes on this branch: the integrator runs the step after B35 in the chain, once B35 sits on the integrated core.

## Why

Batch B35 built the kpi module while the core lacked some processes. Each measure link to one of them went to the nearest existing process instead. The measure got a "Waiting link" note and a row in B35's `pending-repoint.csv`, and the release fails while a row remains (DSBP-DEC-0110). Batches B36 and B37 have since added most of those processes. This batch moves the links to them.

## What each waiting link gets

| Table | Rows | What happens |
|---|---|---|
| `repoints.csv` | 80 | The link moves to `new_process`, and its waiting note goes. 78 name a process the core at b047fd9 holds under exactly the name the link waits for. 2 (DSBP-M-000128, DSBP-M-000129) go to Manage Legal and Regulatory Proceedings, DSBP-P-000738, which the owner chose for "Manage Litigation and Regulatory Proceedings". |
| `held.csv` | 6 | The process is in a batch not merged yet: B39 (DSBP-P-000760), B40 (000773), B41 (000783, 000784) and B42 (000797, 000801). The row keeps waiting. |
| `declined.csv` | 4 | The core has no such process, and the owner kept the link where it is. The waiting note becomes a note saying the link is intended, and the row leaves `pending-repoint.csv`. |

By link type, 74 of the 90 are a measure's one `isMeasureOf` link and 16 are `informsProcess` links. Two of the 16, on DSBP-M-000085, are new links rather than moves: B35 noted that the measure "will also inform" Audit Process Safety Compliance and Investigate Process Safety Incidents.

## How it runs

- `apply(module, pending, links, core)` re-points a row only when its new process is a process of the core it is given. Otherwise the row stays waiting. It changes only the measure-to-process links and their notes. A secondary link that ends up on the measure's own process folds into the primary link, as B35 folds them; none does today. A secondary link still waiting with no current process gets its note rewritten when the primary moves, so the note names the process the measure now points at.
- `build(outputs, core)` takes B35's `build()` outputs. It returns them with the module, pending rows, links table, manifest, change log and the answers of queries q33b and q33c brought up to date. The q33b answer is computed from the links table, not the module, so check V9 still compares the module with its inputs.
- `python build_candidate.py` runs the step on this branch's working core and prints what it would do. It writes nothing. On B35's branch the core predates the processes, so only the 4 declined rows would change there.

## Tests (`test_b51_kpi_waiting_links.py`, written before the step was run)

The tests run against B35's working core plus the 16 target processes as the core at b047fd9 holds them (`fixtures/core-targets-b047fd9.ttl`, written by `make_fixture.py` and checked against that commit when it is in the clone). They check:

- every waiting link has exactly one decision;
- each new process carries the name the link waits for, apart from the owner's two;
- the counts are 80 re-pointed, 4 declined and 6 waiting;
- the links and notes that change are exactly the tables' rows, and nothing else in the module changes;
- each changed row of the links table gives the reason for its new process, since the research's reason was written against the stand-in;
- a note still waiting names the measure's current primary, not a stand-in it has left;
- a secondary link that lands on the primary's process folds into it;
- B35's own rule K-5 holds afterwards;
- no informs link repeats the primary link;
- no waiting note names a process the core holds;
- the release gate lists only the held rows;
- the new notes pass B35's text rule;
- no file of this batch puts a count directly before the word "held", which the consistency graph would read as a count of held questions;
- broken tables fail (a link with no decision, a link in two tables, a wrong current process), and a re-point to a process the core lacks stays waiting;
- on B35's own core, only the rows that core can take are re-pointed;
- a second run changes nothing;
- `build()` updates every output.

## For the integrator

Run `build()` on B35's outputs once B35 sits on the integrated core. When B39 to B42 merge, move their rows from `held.csv` to `repoints.csv` (basis "exact name"). `test_w2_new_processes_carry_the_names_waited_for` fails until they are moved.
