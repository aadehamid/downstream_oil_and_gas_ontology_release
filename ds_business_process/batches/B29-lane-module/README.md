# Batch B29: the lane module, the first module after the core

This batch brings 1.2's lane module across to the new namespace, through the ontology skill's `references/new-module.md`. It is the first of the 11 modules after the core, and the smallest, so it proves the path once: the module's map, namespace, manifest, shapes and checks, and its rows of the files map.

Status: applied as a candidate, DSBP-DEC-0102 (decided, delegated under DSBP-DEC-0040). There is no release: the module's 1.0.0 waits for the owner's approval (`new-module.md`, rule 4). (Note of 2026-12-03: batch B52 adds a scope note on actualization to the operations lane, DSBP-DEC-0132; the placement of DSBP-P-000295 stays in operations.) `build_candidate.py` writes the module, its shapes and manifest under `../../ontology/lane/`, the module's map, its approved list and its files map under `../../migration/`, and competency question 9's queries and answers under `../../regression/`.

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
- The module's own IRI becomes `https://w3id.org/ds-bp/ontology/modules/lane`, for now. It is provisional: the core's own IRI is still 1.2's and waits for the release, and the release batch settles both.
- 1.2's internal list of the lanes, which each lane cited, leaves; the map excludes its record. Each lane now cites the CCRO white paper below.
- The three citations that named 1.2's working files name them in words, each date kept.

The module records its pre-release status in `dcterms:rights`. CC BY 4.0 applies on release (DSBP-DEC-0009, decision pack 2, H-4). No label, definition, notation, lane or placement changes, and nothing is deprecated. The class, the code list and the operations lane gain a note on what the paper supports, below.

## The supporting source for each lane

Each lane rests on one supporting paper, below the evidence rule, and is kept by the owner's "Same shape, new home" choice. The paper is the Committee of Chief Risk Officers' white paper "Governance and Controls" (Volume 2 of 6, 19 November 2002), as filed at the SEC. The CCRO is an industry body, and 1.2's pricing, market data and risk evidence gives this paper tier 4 (DP-10), so it supports a lane and does not establish one. `sources.csv` gives it tier 4, and so does the source register. No tier 1 source and no company's filing has been cited for any lane, and the count of independent companies per lane is 0. The thin lane evidence, the three differences from the paper below and the DSBP-P-000295 placement went to the owner in the project thread on 2026-12-01.

`quotes.csv` holds each lane's passage word for word:

| Lane | Section | Passage |
|---|---|---|
| Front Office | 3.1 | "The front office (the trading group and any other party that can commit the company to a transaction) executes the company’s risk taking and risk mitigation strategies." |
| Middle Office | 3.2 | "The middle office is responsible for maintaining the overall control environment and assessing compliance with the risk policy." |
| Back Office | 3.3 | "Back-office functions include processes in support of the front office such as accounting, invoicing, dispute resolution, check-outs, actualization, ..." |
| Operations | II, 1.1.6 | "The logistics process comprises of scheduling the movement of a physical commodity from point A to point B." |

### What the paper does not support

The paper differs from 1.2's lanes in three ways. The module keeps the lanes as 1.2 has them, by the owner's choice, and a note on the class, the code list and the operations lane says so:

1. **It names three offices.** Front, middle and back office; there is no operations office. The fourth lane rests on the paper's logistics section, which describes a process, not an office.
2. **Logistics sits in the front office.** The paper gives scheduling and nominations to the front office, while 1.2's Operations lane holds scheduling and transportation.
3. **Actualization is back office.** The paper lists actualization among the back office's functions, so by the paper DSBP-P-000295, which records actual quantities on trades, would sit in the back office. It sits in operations, as in 1.2.

### Each definition term against the paper

`definition-terms.csv` checks each term of each lane's definition against the paper. Of the 26 terms in the lanes' definitions, the paper names 16 for the lane, 4 for another office, and 6 not at all:

| Lane | Term | Named by the paper | Where |
|---|---|---|---|
| Front Office | trading and deal execution | yes | Section I, 3.1 Front Office |
| Front Office | forecasting | no | only demand reforecasting, under logistics (Section II, 1.1.6) |
| Front Office | pre-trade analysis | no | - |
| Front Office | bidding strategy | no | - |
| Front Office | customer/counterparty engagement | yes | Section II, 1.1.2 (front office) |
| Middle Office | monitors market risk | yes | Section II, 1.3.3 Risk Control and Analysis |
| Middle Office | monitors credit risk | yes | Section I, 3.2 Middle Office, in some organizations; otherwise corporate risk management (Section I, 2.4.2) |
| Middle Office | monitors exposure | yes | Section I, 3.2 Middle Office |
| Middle Office | validates captured trades | yes | Section I, 3.2 Middle Office |
| Middle Office | calculates P&L | yes | Section II, 1.3.3 Risk Control and Analysis |
| Middle Office | manages confirmations | yes | Section II, 1.2.2 Confirmation |
| Middle Office | scenario modelling | yes | Section I, 3.2 Middle Office (stress testing); Section II, 1.3.3 (simulations under stress) |
| Middle Office | enforces risk limits, controls, and compliance | yes | Section I, 3.2 Middle Office |
| Back Office | settlements | yes | Section II, 1.4.2 Settlements |
| Back Office | invoicing | yes | Section I, 3.3 Back Office |
| Back Office | netting | yes | Section II, 1.4.1 Actualization |
| Back Office | accounting | yes | Section I, 3.3 Back Office |
| Back Office | sub-ledger management | yes | Section II, 1.4.3 Reconciliation |
| Back Office | regulatory reporting | no | only tax and financial reporting, Section I, 3.3; Section II, 1.4.4 asks for disclosures defined by regulators, not regulatory reporting |
| Back Office | dispute resolution | yes | Section I, 3.3 Back Office |
| Back Office | record-keeping | another office | Section I, 3.2: records are kept by the middle office |
| Operations | scheduling | another office | Section I, 3.1: the front office |
| Operations | movement actualization | another office | Section II, 1.4.1: the back office |
| Operations | feedstock and product inventory management | no | - |
| Operations | transportation | another office | Section II, 1.1.6 Logistics: the front office |
| Operations | terminal operations | no | - |

The definitions are unchanged, as the owner's choice keeps them; the terms marked "no" or "another office" are owed evidence (below).

### The paper's licence

The CCRO licenses the paper for internal, non-commercial and educational reproduction only, reserves all other rights and requires attribution. The quotations are the CCRO's text, quoted for citation with attribution, not under the module's CC BY 4.0. `quotes.csv` stays in this batch folder and out of the released package; the manifest lists only `lane.ttl` and `lane-shapes.ttl` and says so.

The two refiners' 10-K passages that the module research names (each company's risk group monitoring its positions daily) were not re-opened: the fetch tool stops before Item 7A of each filing. They are not cited.

## What stays open

- **Evidence owed for each lane.** Each lane needs a source that meets the evidence rule: a standard or regulator (tier 1), or three or more independent companies, checked term by term (DSBP-DEC-0040; DSBP-DEC-0002 makes MPC one peer among several). One company's filing is not enough. Two leads: the CFTC's risk management program rule for swap dealers (`ecfr-17-23-600`, tier 1, already in the register), which asks for a risk unit independent of the trading unit, close to the middle office; and the refiners' Item 7A passages on their risk groups. The terms the paper does not name for their lane, in the table above, are owed too. The operations lane, and DSBP-P-000295 in it, need it most.
- **The module IRI.** `https://w3id.org/ds-bp/ontology/modules/lane` is provisional, and the manifest says so; the release batch settles it with the core's own IRI.
- **The pin to the core.** `new-module.md`, rule 5, asks for `dcterms:requires` with a version. The core has no release, so the manifest names the working core by path and the module states no `dcterms:requires`. The release batch adds both (skill gap SG-34).
- **The code-list shape.** `check_code_lists.py` reports that no shape pins `dsbp:officeLane`'s values to their list; 1.2's shape checks the class instead. Left for Step 9.
- **The notations.** The lanes keep 1.2's notations, such as "front_office", as the APQC values keep theirs (DSBP-DEC-0100); whether they take their local paths is open.
- **The files map.** `migration/lane-files.csv` holds the module's 23 rows: 10 migrate-generalized, 12 superseded and 1 migrate-as-is, in the columns, disposition values and kinds of the full files map's draft (wave 1), with no row pending. Each superseded row has kind "excluded", as in the draft, and the 5 with a successor name it in `target_path`. 10 rows name what this batch built, 3 wait for the module's first release, 1 migrates as it is with the process authority, and 7 are 1.2's release history: the lane change log and the 6 files of release 1.0.0, superseded with no successor, which stay in the protected predecessor under owner card HC-3. The row that migrates as it is, 1.2's `office_lanes.json`, keeps the draft's values, since three migrating files read it: `business_process/test_business_process.py`, `HOW-TO-UPDATE.md` and `kpi-intake/pick-lists.json`. The count columns (`company_terms`, `env_names`, `old_ns_iris`, `credential_like`) belong to the builder of the full files map and are empty here. That builder, which GOAL.md's done line 5 asks for, takes these rows.

### Where the targets differ from the draft

| File | The draft's target | B29's target |
|---|---|---|
| `lane/shapes.ttl` and release 1.1.0's `shapes.ttl` | ontology/lane/source/shapes.ttl and ontology/lane/shapes.ttl | `ontology/lane/lane-shapes.ttl`, the name `new-module.md` gives |
| the two question 9 queries | `validation/regression/queries/` | `regression/queries/`, beside the core's queries and answers |
| `lane/lanes.ttl`, `vocabulary.ttl`, `build_lanes.py`, `test_lanes.py` | migrated under `ontology/lane/source/` | superseded: their statements are in `lane.ttl`, and the batch script and test build and check them |
| `lane/README.md` and `README.html` | `ontology/lane/source/README.*` | `ontology/lane/README.*`, rendered by the documentation builder |
| the lane change log and release 1.0.0 | basis HC-2 | basis "Owner release-history card HC-3 (2026-12-02)" |

## Tests

`test_b29_lane_module.py`, written before the module was built (DSBP-DEC-0011):

- L-1: no `w3id.org/mpc` IRI and no company term in the module, its shapes or its manifest. Fails on a copy with the old title.
- L-2: exactly 7 placements, each on a process of the working core, paired one to one with its baseline placement in the map. Fails on a copy with one placement dropped.
- L-3: each process keeps its lane (1 front, 1 middle, 1 back, 4 operations). Fails on a copy with two lanes swapped.
- L-4: no descendant of a placed process has a lane. Fails on a copy that gives a child of DSBP-P-000305 a lane.
- L-5: each lane has one label, one notation, one definition and a public source with a quotation, and cites no internal source. Fails on a copy without the CCRO source. L-5 checks that a source is cited, not that it meets the evidence rule; the gap is recorded above, in the notes and in the manifest, and a test pins the paper at tier 4.
- L-6: the shapes conform on the module and the core together, and reject a process in two lanes.
- L-7: the queries for question 9 return the same lanes and counts as the baseline's. Fails on a copy with one lane deleted.
- The module passes checks V1 to V9 in module mode, V9 with the questions its manifest lists; the map has 15 rows; check V2 fails a retained term whose label, definition, notation or scheme differs from the baseline; the module adds no failure to `check_taxonomy.py` beside the core's known 4.
- The notes sit on the class, the code list and the operations lane, and every definition term is in `definition-terms.csv`.
- The README, the decision row and BUILD-STATUS state the figures, each computed from the data, and the written files are what the script writes, byte for byte. (Note of 2026-12-03: batch B52's test compares the module and the manifest now, DSBP-DEC-0132. B52's build runs this script's build and adds one scope note to the operations lane, so `lane.ttl` and `manifest.json` are B52's output; the other written files are still this script's.)
