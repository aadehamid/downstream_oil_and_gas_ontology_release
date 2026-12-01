# Release checks

`dsbp_checks.py` holds the checks that every DS_Business_Process change must pass (decision DSBP-DEC-0011). Each check returns a list of failures; none means it passed.

| ID | What it proves | How the tests show it can fail |
|---|---|---|
| V1 | Every KPI Store 1.2 release manifest in `../registers/baseline-manifests.csv` is present with its recorded SHA-256, and every file it lists still matches its hash | One byte changed in a copy; a manifest deleted; a manifest edited |
| V2 | Each baseline process has exactly one row in the migration map, with a known status, and each living concept has its own neutral new ID of the form `DSBP-P-000123` (DSBP-DEC-0031), is in the candidate, and its old IRI is gone; a row is `deprecated` exactly when the concept is `owl:deprecated`; an excluded concept has no new IRI and is gone. Given `--term-map` (`../migration/core-term-map.csv`, DSBP-DEC-0091), each module term of the baseline (each subject with an `rdf:type` under the old module namespace: a property, class, code list or code-list value) has exactly one row there; a kept one moves to `https://w3id.org/ds-bp/ontology/` with its local path and its types, and its old IRI is gone; and no term is left or minted in the old module namespace. Given `--source-map` (`../migration/core-source-map.csv`, DSBP-DEC-0092), each source record the baseline holds under the old source namespace (each subject there typed `dcterms:BibliographicResource`) has exactly one row there; a kept one either moves to `https://w3id.org/ds-bp/ontology/source/` with its local path and its types, or moved to a public web address where the candidate holds a source record (batch B6, DSBP-DEC-0054); its old IRI is gone, no two sources share a new IRI, and no IRI is left or minted in the old source namespace | A dropped row, a duplicate row, an unknown status, an exclusion with no reason, an old code carried over, two concepts under one new ID, an old IRI left beside the new one, a deprecation the map does not record; a module term with no row or two, a row for something else, a term given another name or stripped of its type, an old term IRI used again, a term minted in the old module namespace; a source record with no row or two, a row for something else, a source given another name, moved to an address the candidate does not hold or stripped of its type, two sources moved to one IRI, an old source IRI used again, an IRI left in the old source namespace |
| V3 | Only concepts on the batch's approved list changed, were excluded or are new; any other named subject (a class, a property, the ontology header) whose statements changed is on the list too. The list may name old codes or new IDs. A move of a term or a source record to the new namespace, with its local path, is not a change. `--ignore` names predicates a batch changes everywhere by an approved rule, such as `skos:notation`. A blank node is compared by its content and how many times it occurs, so an edit inside one, or a second copy of one, is a change, and a new blank-node label is not. Blank nodes that nothing points at, such as an `owl:AllDisjointClasses` axiom, are compared together. A missing list file is an error, and a line that starts with `#`, indented or not, is a comment | A label changed outside the list; a class comment added; a note inside a blank node edited; a blank node doubled; an axiom added |
| V4 | No cycles; one parent below the top, and it is a process; one level, not negative, its parent's plus one; `skos:narrower`, where given, is the exact inverse of `skos:broader`; every level is an integer literal; every concept has one preferred label per language, none blank, and no other concept has the same label (one concept's label in two languages is not a clash); every live concept has one non-blank definition; SHACL shapes conform when given | A cycle, a second parent, a level jump, a level that is not an integer, a blank or doubled label, a duplicate label, a missing label, a deleted definition, a narrower link with no matching broader |
| V5 | No term from `../registers/company-terms.csv` appears in any literal of the candidate, on any subject and any property, the ontology header included, or in any IRI. An IRI is read in any letter case and split into words at marks and case changes, so `hasXpimsId` and `https://w3id.org/mpc/` are hits; a term of five letters or more is also found inside a run of letters, as in `marathonpetroleum.com`. Only a letter or digit joins a word, so `XPIMS_run` matches. `skos:example`, and a cited source's title, description, publisher, URL and IRI, may name a company, never a company-built system. The IRI is exempt only where it is cited (as the object of `dcterms:source`, the subject of any statement about the source, such as its record or its `rdf:type`, or a URL given as its identifier; the same IRI as the object of another statement is not exempt), and never when this project or its predecessor minted it, so a source named under `https://w3id.org/mpc`, with or without a path, still fails. An IRI the ontology models is never a cited source, even as the object of `dcterms:source`: one that is the subject of an OWL or SKOS statement or of a class or property axiom, or that has a type from OWL, SKOS or RDF Schema, such as a concept, class, property or ontology header. Nor is a subject that cites itself. No literal carries the predecessor's parked-tree-change codes, such as `PTC-001`, in any letter case, and none outside a cited source's record or an example carries a working file name ending in `.md`, `.xlsx`, `.xlsm`, `.csv`, `.json`, `.py`, `.ipynb`, `.docx` or `.pptx`. A web address is not read as a file name. A phrase in `../registers/company-terms-allowed.csv` (a generic meaning of the same letters, such as "days payable outstanding (DPO)") is not a hit. It reads one graph, so each migrated module is checked on its own | "XPIMS" put back into a label, an example, a class comment, the ontology header or an IRI, in any letter case; "PTC-001" or a working file name in a note |
| V6 | Every new or changed definition, on any subject, cites a public source with title, publisher, URL, version or issue date, and access date, none blank, and cites no internal source beside it (see "How a source is recorded" below). An IRI this project minted is not a URL. The internal workbook never counts, in any case or in the identifier; a `urn:` source IRI is internal, while a `urn:` identifier such as an ISBN is allowed | A missing access date; the workbook given as the source, alone or beside a public one; a new class with no source |
| V7 | The baseline's process-to-process statements (core properties and `skos:related`) still hold under the new IRIs, for approved concepts too. A statement may go only when one end is excluded or the batch lists it in `--removals` | One statement deleted |
| V8 | The HermiT reasoner finds the candidate consistent. `owl:imports` is left out, so the reasoner reads the candidate alone, and a file it cannot load is a failure, not a crash | Two disjoint classes sharing a member |
| V9 | The competency questions still return their expected answers | Not built yet; it comes with batch B1. Until then it counts as a failure unless `--skip V9` is given |

## Run them

From the repository root:

```bash skip reason="illustration: the angle brackets stand for your own files"
uv run --with rdflib --with pyshacl --with owlready2 python ds_business_process/validation/dsbp_checks.py \
    --candidate <candidate.ttl> --map <migration-map.csv> --approved <approved.txt> [--term-map <term-map.csv>] [--source-map <source-map.csv>] [--shapes <shapes.ttl>]
uv run --with rdflib --with pyshacl --with owlready2 --with pytest python -m pytest ds_business_process/validation
```

V8 needs Java for HermiT. Without a working Java, `scripts/check.sh` still runs every test, but the V8 tests that need the reasoner are skipped, and pytest's summary counts them as skipped. Install a Java runtime to run them.

## How a source is recorded

A definition cites its source with `dcterms:source`. The source is its own subject, with these statements:

| What | Property | Example |
|---|---|---|
| Title | `dcterms:title` | "Petroleum Supply Annual, Volume 1" |
| Publisher | `dcterms:publisher` | "U.S. Energy Information Administration" |
| URL | `dcterms:identifier`, a web address (or the source's own IRI, when that is one) | `https://www.eia.gov/petroleum/supply/annual/volume1/` |
| Version or issue date | `dcterms:hasVersion` or `dcterms:issued` | "2025" |
| Access date | `dsbp:accessDate` (`https://w3id.org/ds-bp/ontology/accessDate`), an `xsd:date` | "2026-11-27"^^xsd:date |

V6 accepts an access date written as a real calendar date, `YYYY-MM-DD`, typed as `xsd:date` or not; any other text, such as "last week" or 2026-02-31, is no access date.

Dublin Core has no term for the day a reader opened a source, so this project defines `dsbp:accessDate`. Batch B5, the first sourced batch, declares it as an `owl:AnnotationProperty`, as Dublin Core's own terms are in an OWL file, and its value is an `xsd:date`. It has no declared range: HermiT, the reasoner check V8 runs, accepts only the OWL 2 datatype map, which has no `xsd:date` (DSBP-DEC-0053). V6 reads it under that IRI only.

## What the baseline gives today

Renamed to the new IDs and otherwise unchanged (the tests' identity candidate), the baseline passes V1, V2, V3, V6, V7 and V8. It fails V4 on two live concepts with no definition (CM-1-1-3-5-3 and CM-1-1-4-6-1). It fails V5 1,458 times: 343 literals that name company terms, mostly XPIMS (163), DPO (88) and MPC (62); 49 literals that carry the predecessor's working trace, such as `PTC-001` and `step4-decisions.md`; and 1,066 IRIs that still sit under the predecessor's namespace `https://w3id.org/mpc/` (its module properties and classes, facts, sequences and sources), which must move to `https://w3id.org/ds-bp/` or leave before release. V5 reads every literal on every subject, examples included. V9 is not built, so the command fails until it is, unless it is skipped. Those are the failures the batches are there to remove.

## Limits

- V5 reads the RDF only. The check of every migrated text file (done line 5 of `../GOAL.md`) is still to be built.
- V5 finds only the terms in the register. A company reference written another way passes.
- V7 compares direct statements between processes, in the core namespace and `skos:related`.
- V3 compares a blank node through the named subject that points at it. Blank nodes that no named subject reaches are compared as a group, by content and count, a detached loop of them included; one whose every statement is on an ignored property is left out. A blank node that two statements share is compared as two copies of its content, so sharing one blank node and using two equal ones look the same.

## The consistency graph: do the documents agree?

V1 to V9 test the ontology. `dsbp_graph.py` tests the documents around it (DSBP-DEC-0051). It reads the decision register, the competency questions, B3's change file, the skill-gap register, every other text file of the build outside this folder, and the Step 4 facts, joins what they state into one graph, and reports where they disagree. It rebuilds the graph on every run, so it never drifts from the files. It started from the `consistency-graph` skill's template (personal-agent-skills, `skills/engineering/consistency-graph/`).

| What it checks | Kind of finding |
|---|---|
| Every decision a file cites, in full, short or range form, is a row of the register | Link to nothing |
| When a row says it amends, refines, confirms, supersedes or widens another, or is amended, refined, confirmed, superseded or widened by one, the other row names it back | Link stated on one side only |
| Every B3 change names its decision | Required link missing |
| The counts the documents promise match their sources: locked, held and moved questions, B3's changes by kind, skill-gap rows, Step 4 facts | Count that does not add up |
| Every repository path a file cites exists. A path a done line of `../GOAL.md` names, for a file a later step makes, is pending, not a finding. A path in `OUTSIDE_FILES`, the working research that stays in the project's working files (`../README.md`), is recorded as an outside file, not a finding | Link to nothing |
| A row or ID the parser cannot read is reported, never skipped | Unreadable source form |

Its commands: `check` prints the findings and exits 1 when there are any; `summary` counts nodes and links; `impact ID` lists what is linked to a decision, question, change or file within three hops, so run it before you change what the ID names; `query 'CYPHER'` runs read-only Cypher; `export` prints the graph as Cypher. `check`, `summary` and `export` need only Python. `impact` and `query` need `relate`.

`scripts/check.sh` runs its tests, then runs `check` as a gate: any finding fails the script. On 2026-11-28 `check` first found 13: 8 links between decisions stated on one side only, and 5 citations of files in `research/`, which is not in the repository. The 7 rows those 8 links point to now name them back, and the 3 cited research files are listed in `OUTSIDE_FILES`, since they stay outside the public repository on purpose. Batch B5 renamed the approved list to `migration/core-approved.txt` (DSBP-DEC-0053), and DSBP-DEC-0050's quoted review still names the old file, since a quote is not edited. `RENAMED_FILES` maps the old path to the new one, the decision that renamed it and the one decision row that may still cite it. On that row, and while the new file exists, the old path is recorded as a renamed path, linked to the new file and to the renaming decision. Cited anywhere else, or once the new file is gone, it is a finding.
