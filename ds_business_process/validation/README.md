# Release checks

Use the [package shapes guide](SHACL.md) to verify SHACL on the selected release packages.

`dsbp_checks.py` holds the checks that every DS_Business_Process change must pass (decision DSBP-DEC-0011). Each check returns a list of failures; none means it passed.

| ID | What it proves | How the tests show it can fail |
|---|---|---|
| V1 | Every KPI Store 1.2 release manifest in `../registers/baseline-manifests.csv` is present with its recorded SHA-256, and every file it lists still matches its hash | One byte changed in a copy; a manifest deleted; a manifest edited |
| V2 | Each baseline process has exactly one row in the migration map, with a known status, and each living concept has its own neutral new ID of the form `DSBP-P-000123` (DSBP-DEC-0031), is in the candidate, and its old IRI is gone; a row is `deprecated` exactly when the concept is `owl:deprecated`; an excluded concept has no new IRI and is gone. Given `--term-map` (`../migration/core-term-map.csv`, DSBP-DEC-0091), each module term of the baseline (each subject with an `rdf:type` under the old module namespace: a property, class, code list or code-list value) has exactly one row there; a kept one moves to `https://w3id.org/ds-bp/ontology/` with its local path and its types, and its old IRI is gone; and no term is left or minted in the old module namespace. Given `--source-map` (`../migration/core-source-map.csv`, DSBP-DEC-0092), each source record the baseline holds under the old source namespace (each subject there typed `dcterms:BibliographicResource`) has exactly one row there; a kept one either moves to `https://w3id.org/ds-bp/ontology/source/` with its local path and its types, or moved to a public web address where the candidate holds a source record (batch B6, DSBP-DEC-0054); its old IRI is gone, no two sources share a new IRI, and no IRI is left or minted in the old source namespace; a source the map excludes or re-points to a web address is not in the candidate under the new source namespace either, as subject or object. Given `--fact-map` (`../migration/core-fact-map.csv`, DSBP-DEC-0093), each canonical fact and scoped sequence the baseline holds under the old namespace has exactly one row there, `retained` or `excluded`; a kept one moves to `https://w3id.org/ds-bp/` with its types, its ends are the new IRIs the migration map gives the baseline's ends, and the direct triple a fact records holds; an excluded one has a reason, no new IRI, and is gone with its direct triple; and no IRI is left or minted in the old namespace's fact or sequence path; and every direct triple between two processes with one of the baseline facts' nine predicates is recorded by a canonical fact node (whether that record carries public evidence is for the relationship batch's own check) | A dropped row, a duplicate row, an unknown status, an exclusion with no reason, an old code carried over, two concepts under one new ID, an old IRI left beside the new one, a deprecation the map does not record; a module term with no row or two, a row for something else, a term given another name or stripped of its type, an old term IRI used again, a term minted in the old module namespace; a source record with no row or two, a row for something else, a source given another name, moved to an address the candidate does not hold or stripped of its type, two sources moved to one IRI, an old source IRI used again, an IRI left in the old source namespace; a fact or sequence with no row or two, a row for something else or with another status, a kept fact whose end or direct triple is wrong, an excluded fact whose direct triple stays, an old fact IRI used again, an IRI left in the fact or sequence path, a relationship between processes that no fact records |
| V3 | Only concepts on the batch's approved list changed, were excluded or are new; any other named subject (a class, a property, the ontology header) whose statements changed is on the list too. The list may name old codes or new IDs. A move of a term or a source record to the new namespace, with its local path, is not a change. A source record the candidate removes may be listed by its old IRI, as batch B6's list names them; one it adds or changes under the new namespace must be listed by its own name (DSBP-DEC-0092). In module mode, a term or a source record that the module's map excludes and the candidate removes is approved by that map row and is never listed under the new namespace, where it would read as a reference term (since batch B32, decision pack 8, Part 8, under DSBP-DEC-0104); so is a source record the map re-points to another IRI, and the 1.2 module's ontology header, whose statements V3 compares on the new header, so a module's list names no 1.2 IRI. A term or a source record in both namespaces at once fails; a record left only in the old source namespace, or a citation left at a record's old IRI, alone or beside its new one, is compared as if moved, so V2 catches it, given `--source-map`. So does a record the source map excludes or re-points that is in the candidate under the new namespace, as subject or object. `--ignore` names predicates a batch changes everywhere by an approved rule, such as `skos:notation`. A blank node is compared by its content and how many times it occurs, so an edit inside one, or a second copy of one, is a change, and a new blank-node label is not. Blank nodes that nothing points at, such as an `owl:AllDisjointClasses` axiom, are compared together. A missing list file is an error, and a line that starts with `#`, indented or not, is a comment | A label changed outside the list; a class comment added; a note inside a blank node edited; a blank node doubled; an axiom added |
| V4 | No cycles; one parent below the top, and it is a process; one level, not negative, its parent's plus one; `skos:narrower`, where given, is the exact inverse of `skos:broader`; every level is an integer literal; every concept has one preferred label per language, none blank, and no other concept has the same label (one concept's label in two languages is not a clash); every live concept has one non-blank definition; SHACL shapes conform when given | A cycle, a second parent, a level jump, a level that is not an integer, a blank or doubled label, a duplicate label, a missing label, a deleted definition, a narrower link with no matching broader |
| V5 | No term from `../registers/company-terms.csv` or, from release 1.0.1, `../registers/company-terms-added.csv` (DSBP-DEC-0427; its row for a term replaces the first file's) appears in any literal of the candidate, on any subject and any property, the ontology header included, or in any IRI. An IRI is read in any letter case and split into words at marks and case changes, so camel case around a registered term and the predecessor's namespace both produce findings; a term of five letters or more is also found inside a run of letters, such as a company name written without spaces in a domain. Only a letter or digit joins a word, so a registered system name followed by an underscore still matches. `skos:example`, and a cited source's title, description, publisher, URL and IRI, may name a company, never a company-built system. The predecessor company and its affiliates, acquired companies, brands and trading subsidiary (kind `predecessor`) may stand only in a cited source's record, never in an example (DSBP-DEC-0427, DSBP-DEC-0429). A commercial product an example once named (kind `product`) may stand nowhere. From 1.0.1 any run of spaces, non-breaking spaces, hyphens or underscores joins the words of a term, so "KPI-Store" matches "KPI Store". `--company-terms-register` names the release line whose register applies, `1.0.1` by default. A test that replays a build made before 1.0.1 passes `register="1.0.0"` to `company_neutral`. The IRI is exempt only where it is cited (as the object of `dcterms:source`, the subject of any statement about the source, such as its record or its `rdf:type`, or a URL given as its identifier; the same IRI as the object of another statement is not exempt), and never when this project or its predecessor minted it, so a source named under the predecessor's namespace, with or without a path, still fails. An IRI the ontology models is never a cited source, even as the object of `dcterms:source`: one that is the subject of an OWL or SKOS statement or of a class or property axiom, or that has a type from OWL, SKOS or RDF Schema, such as a concept, class, property or ontology header. Nor is a subject that cites itself. No literal carries the predecessor's parked-tree-change codes, such as `PTC-001`, in any letter case, or, from release 1.0.1, its process codes, such as `CM-1-3`, its requirement numbers, such as `RF 1.2.1`, or its name for itself in a note, `1.2's` (DSBP-DEC-0427), and none outside a cited source's record or an example carries a working file name ending in `.md`, `.xlsx`, `.xlsm`, `.csv`, `.json`, `.py`, `.ipynb`, `.docx` or `.pptx`. A web address is not read as a file name. A phrase in `../registers/company-terms-allowed.csv` (a generic meaning of the same letters, such as "days payable outstanding (DPO)") is not a hit. It reads one graph, so each migrated module is checked on its own | A registered system name put back into a label, an example, a class comment, the ontology header or an IRI, in any letter case; the predecessor named in an example; "PTC-001" or a working file name in a note |
| V6 | Every new or changed definition, on any subject, cites a public source with title, publisher, URL, version or issue date, and access date, none blank, and cites no internal source beside it (see "How a source is recorded" below). An IRI this project minted is not a URL. The internal workbook never counts, in any case or in the identifier; a `urn:` source IRI is internal, while a `urn:` identifier such as an ISBN is allowed | A missing access date; the workbook given as the source, alone or beside a public one; a new class with no source |
| V7 | The baseline's process-to-process statements (core properties and `skos:related`) still hold under the new IRIs, for approved concepts too. A statement may go only when one end is excluded or the batch lists it in `--removals` (since batch B22, `../migration/core-removals.txt`, DSBP-DEC-0093) | One statement deleted |
| V8 | The HermiT reasoner finds the candidate consistent. The reasoner strips `owl:imports`. For a profile fixture it reads the candidate, core and example together. A file it cannot load fails the check. A range in a listed set of XML Schema types outside the OWL 2 datatype map (`xsd:date`, `xsd:time`, the `xsd:g...` types and the three duration types), which HermiT refuses, is read as `rdfs:Literal` (since batch B32): a weaker axiom, so V8 can miss a clash of date values but never reports a false one | Two disjoint classes sharing a member |
| V9 | Given `--queries` and `--answers` (since batch B29, DSBP-DEC-0102: `../regression/queries/` and `../regression/answers/`), each competency question's query, run on the candidate (for a module, with the working core it requires), returns exactly the rows its answer file records, in any order. The answers are what 1.2's queries return on 1.2's releases, moved through the maps. Question 9 is the first with a query; the others follow with their modules. A module runs only the queries its `manifest.json` lists under `questions` (question number to query names), so another module's queries in the shared folder do not run on it. Without the two folders V9 counts as a failure unless `--skip V9` is given | A query with no answer file, an answer file with no query, an empty answer, a query that does not run, other variables, or rows missing or added. The KPI waiting-list query may expect zero rows if the graph has no waiting-link notes |

A module after the core is checked with `--module <name>` (since batch B29, DSBP-DEC-0102): the baseline is that module's 1.2 release, the candidate is the module's own file, `--core` names the working core it requires, and `--term-map` is the module's map, with one row for each of its terms, each source record it names under the old source namespace, and each process it places. V2 then checks that each term moves with its local path, the module segment dropped (`.../modules/lane/officeLane` becomes `dsbp:officeLane`), that each source record is kept or excluded as for the core, and that each placement moves to the new IRI the core's process map gives its process, with the baseline's statements and nothing more, that each retained term keeps the baseline's labels (`skos:prefLabel` and `rdfs:label`), definition, notation, scheme, top-concept link (`skos:topConceptOf`) and range (`rdfs:range`) (V3 cannot see these, since the module's approved list names every term whose citation the batch rewrites; V2 does not compare a property's domain (`rdfs:domain`) or a list's top concepts (`skos:hasTopConcept`), which a module batch's own test guards, as B29's does), and that no IRI is left under an old module namespace. V3 compares the module's subjects, approving by its map row each excluded term or re-pointed source record the module removes, and the 1.2 header, V4 runs the module's shapes over the module and the core together. V5 and V8 read the module. V6 can use the core's source records. For a header-only profile, V6 checks each source cited by its header. For the Data Product profile, pass `--query-fixture` with the example graph. V4 and V9 check the profile and fixture with the selected Core. V5 checks the profile and fixture. V8 reasons over the profile, fixture and Core together. V4 uses the Value Stream shapes beside the selected Core. Pass `--value-stream-shapes` to select a different file. V7 has nothing to compare, since a module holds no statement between two processes of the core. The tests show each module check failing: a term with no row, a retained term with a changed label (in `skos:prefLabel` or `rdfs:label`), definition, notation, scheme, top-concept link or range, a query the manifest lists that is missing, a row for something else, a placement on another process, dropped, moved to another lane or added, an old IRI left beside the new one, an unapproved change, a changed definition with no public source, and shapes that need the core.

For the Party module, pass `--query-fixture` with `ontology/party/examples.ttl`. Use `--fixture-namespace` if the fixture uses a different dedicated example namespace. V4 checks the fixture against the reference vocabulary. V4 and V9 use Party, Core and the fixture. V5 checks Party and the fixture. V6 traces sources for the mapped Party terms. V8 reasons over Party and Core. V4 validates the fixture's dates, which fall outside the OWL 2 datatype map.

Three edges of V9 by manifest stay open for the release batch (review round 2 of batch B29, skill gap SG-36):

1. The core has no `questions` list. On the core alone both question 9 queries return no rows, so the core's runs skip V9 (BUILD-STATUS, Next item 3), and GOAL.md's done line 2 allows no skip: the core needs its own list before the release.
2. With no manifest, or with `questions` empty, V9 falls back to every query in the folder. That fails loudly, which is safe, but a module with no questions cannot pass V9 in the shared folder.
3. A query that no manifest lists never runs, and nothing reports it.

## Check the packaged Core release

From the clean source checkout that the package index names, run all nine
checks with the assembled bundle and reviewed index. Add `--preview`
only for a marked preview. The command uses the migration maps, approved
list, shapes and registered competency questions. The migration maps stay
on the release owner's machine and are not in the repository
(DSBP-DEC-0431, item 5). In a copy without them, V2 checks only the
packaged mappings, and V3, V6 and V7 are skipped with the reason
(`migration_map.py`).

```sh usage=ds_business_process/validation/dsbp_checks.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with owlready2==0.51 --with pyyaml==6.0.3 python -B \
    ds_business_process/validation/dsbp_checks.py --release-tree "$bundle" --package-index "$index" \
    --kpionto-source "$kpionto_source" --fibo-caa-source "$fibo_caa_source" --qudt-source-dir "$qudt_source_dir"
```

For `kpionto_source`, use the local path to the original KPIOnto 2.0.0 Turtle. V2 checks its SHA-256 and verifies both class endpoints. The publisher file stays outside the package. [Pinned publisher file](https://raw.githubusercontent.com/KDMG/kpionto/1c36644a40123447fb6469b9832865b4b4c2f7ba/kpionto.ttl)

For `fibo_caa_source`, use the local path to the original FIBO ClientsAndAccounts RDF/XML. V2 checks its SHA-256 and version IRI before verifying the Party class association. Keep the publisher file outside the package. [Pinned publisher file](https://raw.githubusercontent.com/edmcouncil/fibo/33a92cd34285d532c158da97bb42add089f135d3/FBC/ProductsAndServices/ClientsAndAccounts.rdf)

For `qudt_source_dir`, supply the pinned `VOCAB_QUDT-UNITS-ALL.ttl` and `SCHEMA_QUDT.ttl` files. V2 checks both file hashes and the seven approved unit links. Keep those publisher files outside the package. [Pinned inputs and observation check](../batches/B203-refinery-qudt-units/README.md) · [Distillation and ethanol reporting scopes](../batches/B205-ethanol-qudt-units/README.md)

The package audit first verifies the files against the committed source
and checks the Core staging transform. V3 then compares that exact
authoring Core with the frozen predecessor and the approved changes.
It also checks that an archived bibliography stub cited only by mapped,
excluded sequences is absent from the authoring graph.

V9 runs the full registered package replay with its controlled cases.
An expected empty answer requires its counterexample. The other Core
checks use the verified packaged graph or the pinned predecessor as
specified above.

## Run them

From the repository root:

```bash skip reason="illustration: the angle brackets stand for your own files"
uv run --with rdflib --with pyshacl --with owlready2 python ds_business_process/validation/dsbp_checks.py \
    --candidate <candidate.ttl> --map <migration-map.csv> --approved <approved.txt> [--term-map <term-map.csv>] [--source-map <source-map.csv>] [--shapes <shapes.ttl>]
uv run --with rdflib --with pyshacl --with owlready2 python ds_business_process/validation/dsbp_checks.py --module lane \
    --candidate ds_business_process/ontology/lane/lane.ttl --map ds_business_process/migration/core-process-map.csv \
    --term-map ds_business_process/migration/lane-term-map.csv --approved ds_business_process/migration/lane-approved.txt \
    --shapes ds_business_process/ontology/lane/lane-shapes.ttl --queries ds_business_process/regression/queries \
    --answers ds_business_process/regression/answers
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

Renamed to the new IDs and otherwise unchanged (the tests' identity candidate), the baseline passes V1, V2, V3, V6, V7 and V8. It fails V4 on two live concepts with no definition (CM-1-1-3-5-3 and CM-1-1-4-6-1). Against the 1.0.0 register, it fails V5 1,458 times: 343 literals that name registered company terms; 49 literals that carry the predecessor's working trace, such as `PTC-001` and `step4-decisions.md`; and 1,066 IRIs that still sit under the predecessor's namespace (its module properties and classes, facts, sequences and sources), which must move to `https://w3id.org/ds-bp/` or leave before release. V5 reads every literal on every subject, examples included. V9 is not built, so the command fails until it is, unless it is skipped. Those are the failures the batches are there to remove.

## Limits

- V5 in this runner reads RDF. The [file migration audit](../batches/B66-release-file-map/README.md#predecessor-file-migration) scans the resolved migrated text successors for done line 5 of `../GOAL.md`.
- V5 finds only the terms in the register. A company reference written another way passes.
- V7 compares direct statements between processes, in the core namespace and `skos:related`.
- V3 compares a blank node through the named subject that points at it. Blank nodes that no named subject reaches are compared as a group, by content and count, a detached loop of them included; one whose every statement is on an ignored property is left out. A blank node that two statements share is compared as two copies of its content, so sharing one blank node and using two equal ones look the same.

## The consistency graph: do the documents agree?

V1 to V9 test the ontology. `dsbp_graph.py` tests the documents around it (DSBP-DEC-0051). It reads the decision register, the competency questions, B3's change file, the skill-gap register, every other text file of the build outside this folder, and the Step 4 facts, joins what they state into one graph, and reports where they disagree. It rebuilds the graph on every run, so it never drifts from the files. It started from the `consistency-graph` skill's template (personal-agent-skills, `skills/engineering/consistency-graph/`).

| What it checks | Kind of finding |
|---|---|
| Every decision a file cites, in full, short or range form, is a row of the register | Link to nothing |
| When a row says it amends, extends, refines, confirms, supersedes or widens one or more decisions, each linked row names it back. The check also follows links stated in reverse | Link stated on one side only |
| Every B3 change names its decision | Required link missing |
| The counts the documents promise match their sources: locked, held and moved questions, B3's changes by kind, skill-gap rows, Step 4 facts | Count that does not add up |
| Every repository path a file cites exists. A path a done line of `../GOAL.md` names, for a file a later step makes, is pending, not a finding. A path in `OUTSIDE_FILES`, the working research that stays in the project's working files (`../README.md`), is recorded as an outside file, not a finding. The graph does not read the migration map (`../migration/`), which stays on the release owner's machine. A path into it is recorded as a local file in a copy without the map. The tracked skill receipt in that folder does not count as the map | Link to nothing |
| A row or ID the parser cannot read is reported, never skipped | Unreadable source form |

Its commands: `check` prints the findings and exits 1 when there are any; `summary` counts nodes and links; `impact ID` lists what is linked to a decision, question, change or file within three hops, so run it before you change what the ID names; `query 'CYPHER'` runs read-only Cypher; `export` prints the graph as Cypher. `check`, `summary` and `export` need only Python. `impact` and `query` need `relate`.

`scripts/check.sh` runs its tests, then runs `check` as a gate: any finding fails the script. On 2026-11-28 `check` first found 13: 8 links between decisions stated on one side only, and 5 citations of files in `research/`, which is not in the repository. The 7 rows those 8 links point to now name them back, and the 3 cited research files are listed in `OUTSIDE_FILES`, since they stay outside the public repository on purpose. Batch B5 renamed the approved list to `migration/core-approved.txt` (DSBP-DEC-0053), and DSBP-DEC-0050's quoted review still names the old file, since a quote is not edited. `RENAMED_FILES` maps the old path to the new one, the decision that renamed it and the one decision row that may still cite it. On that row, and while the new file exists, the old path is recorded as a renamed path, linked to the new file and to the renaming decision. Cited anywhere else, or once the new file is gone, it is a finding.

## Report facts from a verified reference

Use the selected package index and bundle to count processes with published responsibility, system capability, data product, office lane, value stream or measure links. Set `bundle` and `index` to that selection. Add `--preview` for a marked preview or `--branch` followed by a full Core process IRI for a branch. The report reads the questions from the commit named in the index and writes the JSON to standard output.

```sh usage=ds_business_process/batches/B72-release-package-inputs/report_reference_coverage.py
uv run --no-project --with rdflib==7.6.0 --with pyoxigraph==0.5.13 --with pyshacl==0.40.2 python -B \
    ds_business_process/batches/B72-release-package-inputs/report_reference_coverage.py \
    --release-tree "$bundle" --index "$index"
```

Each category counts a process once. The report includes active Core processes and omits structural anchors from the count. A branch includes its active descendants. Each link uses the corresponding competency question, including a realized process where the data product question permits it. A link on a parent gives no coverage to its children. A missing link describes the selected reference and must be interpreted against the module's scope. The measure category includes measures with a primary process link. [KPI coverage procedure](../ontology/kpi/README.md)

The facts utility ledger (`migration/reference-facts-files.csv`) traces the earlier script and its tests at `ddf6b68`.

| Earlier reporting task | Current evidence |
| --- | --- |
| Count or locate a source row, fact, review hold, sequence or taxonomy move | Use the [consistency graph](#the-consistency-graph-do-the-documents-agree) to check the current registers and links. Use [V2 and the migration audit](#release-checks) for baseline process and file dispositions. Historical workbook rows, issue sections and review holds remain in the frozen build. |
| Check decisions, quotations, citations and sensitive names | Use the [decision register](../registers/decision-register.md) for recorded wording, the consistency graph for missing and reciprocal decision references, V5 for registered terms, and V6 and the [Core source trace](../registers/core-source-trace.csv) for source metadata. Review each quoted passage against its cited source. The predecessor commands still serve the earlier documents in the protected source tree. |
| Report package versions, dependencies, projection and viewer counts | Read the [verified package index](../batches/B72-release-package-inputs/README.md), the [projection and load receipts](../projection/README.md#build-the-projection-from-the-verified-package-selection), and the [viewer checks](../batches/B69-offline-viewer/README.md). Keep those records with the exact selection. |
| Count process coverage | Use the command above and the indexed competency questions. Keep the older stage names and release-folder version selection for historical replay. |
