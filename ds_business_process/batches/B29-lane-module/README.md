# Batch B29: the lane module, the first module after the core

This batch brings 1.2's lane module across to the new namespace, through the ontology skill's `references/new-module.md`. It is the first of the 11 modules after the core, and the smallest, so it proves the path once: the module's map, namespace, manifest, shapes and checks, and its rows in the files map.

Status: applied as a candidate, DSBP-DEC-0102 (proposed, delegated under DSBP-DEC-0040, pending the independent review). There is no release: the module's 1.0.0 waits for the owner's approval (`new-module.md`, rule 4). `build_candidate.py` writes the module, its shapes and manifest under `../../ontology/lane/`, the module's map, its approved list and the files map under `../../migration/`, and competency question 9's queries and answers under `../../regression/`.

## The owner's choice

On the decision card of 2026-12-01 the owner chose "Same shape, new home" to the question "How should the lane module come across to the new namespace?". The other options were "Generic lane pattern now" and "Fold lanes into organization". The card gave the consequence: "Keep the office-lane property and its 4 lanes, re-point the 7 processes they place, and deprecate nothing."

## What changes

The baseline is 1.2's release `business_architecture/ontology/releases/lane/1.1.0/`, which check V1 guards. Its 7 terms move to `https://w3id.org/ds-bp/ontology/` with their local paths, the module segment dropped, as batch B20 moved the core's terms (DSBP-DEC-0091):

| Baseline term | New IRI | Kind |
|---|---|---|
| `lane:officeLane` | `dsbp:officeLane` | property |
| `lane:OfficeLane` | `dsbp:OfficeLane` | class |
| `lane:OfficeLanes` | `dsbp:OfficeLanes` | code list |
| `lane:lane/front-office` and the other 3 lanes | `dsbp:lane/front-office` and so on | code-list value |

The 7 placements move to the new IRIs the core's process map gives their processes:

| Baseline process | New process | Lane |
|---|---|---|
| CM 1.2.1 | DSBP-P-000230 | front office |
| CM 1.2.2 | DSBP-P-000263 | middle office |
| CM 1.2.3 | DSBP-P-000295 | operations |
| CM 1.2.4 | DSBP-P-000305 | back office |
| CM 1.2.5 | DSBP-P-000359 | operations |
| CM 1.2.6 | DSBP-P-000377 | operations |
| CM 1.2.7 | DSBP-P-000390 | operations |

The core keeps all 7 processes: 6 retained and 1 relabeled (DSBP-P-000295, DSBP-DEC-0081).

The company content leaves the module:

- The title "MPC Lane Module" becomes "Downstream Oil and Gas Business Process Ontology: Lane", the core's title with the module's name.
- The module's own IRI becomes `https://w3id.org/ds-bp/ontology/modules/lane`. The core's own IRI is still 1.2's and waits for the release; the release batch settles both.
- 1.2's internal list of the lanes, which each lane cited, leaves; the map excludes its record. Each lane now cites the CCRO white paper below.
- The three citations that named 1.2's working files name them in words, each date kept.

The module also states CC BY 4.0 in `dcterms:rights` (DSBP-DEC-0009). No label, definition, notation, lane or placement changes, and nothing is deprecated.

## The public source for each lane

Each lane cites one public source: the Committee of Chief Risk Officers' white paper "Governance and Controls" (Volume 2 of 6, 19 November 2002), as filed at the SEC. The CCRO is a sector body, so the count of independent companies per lane is 0. `quotes.csv` holds each lane's passage word for word:

| Lane | Section | Passage |
|---|---|---|
| Front Office | 3.1 | "The front office (the trading group and any other party that can commit the company to a transaction) executes the company’s risk taking and risk mitigation strategies." |
| Middle Office | 3.2 | "The middle office is responsible for maintaining the overall control environment and assessing compliance with the risk policy." |
| Back Office | 3.3 | "Back-office functions include processes in support of the front office such as accounting, invoicing, dispute resolution, check-outs, actualization, ..." |
| Operations | II, 1.1.6 | "The logistics process comprises of scheduling the movement of a physical commodity from point A to point B." |

Two points of the paper differ from 1.2's lanes, and both stay as 1.2 has them, since the owner chose to keep the 4 lanes: the paper gives scheduling and nominations to the front office and actualization to the back office, while 1.2's Operations lane holds scheduling and movement actualization. The paper names three offices; the fourth lane rests on its logistics section only.

The two refiners' 10-K passages that the module research names (each company's risk group monitoring its positions daily) were not re-opened: the fetch tool stops before Item 7A of each filing. They are not cited.

## What stays open

- **The pin to the core.** `new-module.md`, rule 5, asks for `dcterms:requires` with a version. The core has no release, so the manifest names the working core by path and the module states no `dcterms:requires`. The release batch adds both (skill gap SG-34).
- **The code-list shape.** `check_code_lists.py` reports that no shape pins `dsbp:officeLane`'s values to their list; 1.2's shape checks the class instead. Left for Step 9.
- **The notations.** The lanes keep 1.2's notations, such as "front_office", as the APQC values keep theirs (DSBP-DEC-0100); whether they take their local paths is open.
- **The files map.** `migration/files.csv` starts here, with the module's 23 rows: 10 migrated and 13 pending (the guide, the changelogs, the catalog and the JSON-LD wait for the release; 1.2's internal list and its earlier release wait for the owner's list of excluded rows).

## Tests

`test_b29_lane_module.py`, written before the module was built (DSBP-DEC-0011):

- L-1: no `w3id.org/mpc` IRI and no company term in the module, its shapes or its manifest. Fails on a copy with the old title.
- L-2: exactly 7 placements, each on a process of the working core, paired one to one with its baseline placement in the map. Fails on a copy with one placement dropped.
- L-3: each process keeps its lane (1 front, 1 middle, 1 back, 4 operations). Fails on a copy with two lanes swapped.
- L-4: no descendant of a placed process has a lane. Fails on a copy that gives a child of DSBP-P-000305 a lane.
- L-5: each lane has one label, one notation, one definition and a public source with a quotation, and cites no internal source. Fails on a copy without the CCRO source.
- L-6: the shapes conform on the module and the core together, and reject a process in two lanes.
- L-7: the queries for question 9 return the same lanes and counts as the baseline's. Fails on a copy with one lane deleted.
- The module passes checks V1 to V9 in module mode, V9 with question 9; the map has 15 rows; the module adds no failure to `check_taxonomy.py` beside the core's known 4.
- The README, the decision row and BUILD-STATUS state the figures, each computed from the data, and the written files are what the script writes, byte for byte.
