# How the ontology modules connect

Start with Core to find a process and its stable identifier. Use that identifier to follow a measure, a responsibility, a system capability or a value-stream step back to the process. For deployment records, use the same reference identifiers in a separate graph that supplies the company's own facts.

## Select a package set

Read the per-module manifests for versions, file hashes and dependencies. Use the package index from the same build to select the exact versions together. The assembly and replay commands verify the package index against the selected package files. [Package assembly](../batches/B72-release-package-inputs/README.md)

Each package includes an ontology graph named for the module, a `shapes.ttl` graph for validation, a `catalog.ttl` record for discovery, and a manifest. The manifest lists any additional artifacts. Use the ontology graph for queries, the shapes to check the data and the catalog to identify the distribution. [Combined SHACL checks](../validation/SHACL.md) · [Projection preflight](../projection/README.md)

| Module | What it answers | Required packages |
|---|---|---|
| `core` | What work does a downstream business perform, and how does that work fit together? | None |
| `data-product` | What inputs, outputs, service ports, status and domain does a data product declare? | `core` |
| `integration` | What does a placement link claim, and what evidence governs it? | `core`, `kpi`, `lane`, `market-data`, `value-stream` |
| `kpi` | What does a measure mean, how is it constructed and which process does it describe? | `core`, `party` |
| `lane` | Which office function typically performs this commercial process? | `core` |
| `logical-model` | How can a project describe entities, attributes and keys and link them to the reference? | `core`, `party`, `system` |
| `market-data` | Which price basis, benchmark or spread recipe does a definition identify? | `core`, `kpi`, `party` |
| `organization` | How does a role type take responsibility for a process? | `core` |
| `party` | How do parties, their contextual roles, accounts, sites and customer stages relate? | `core`, `organization` |
| `system` | Which system capabilities support a process? | `core` |
| `technical-graph` | What evidence identifies the asset version, run or measure a deployment actually reported? | `core`, `kpi`, `system` |
| `transport-mode` | Which transport mode is recorded for a process? | `core`, `organization`, `party` |
| `value-stream` | Which processes put a stage's steps into practice? | `core`, `data-product`, `kpi`, `party` |

## Register an approved module

Use the [ontology skill's onboarding steps](../../skills/ontology/references/new-module.md)
to review scope, evidence and competency questions. For a vocabulary request,
start from the [reviewed source archive](../intake/README.md#stage-vocabulary-source-files)
or its registration patch. The patch adds the module README, source
changelog, dependency row and an asserted example in this guide. Keep the
signed records with the approval record.

1. Record the module owner and approval in the [decision register](../registers/decision-register.md).
   Record every public citation in the [source register](../registers/sources.md).
   Check that each cited passage supports its definition.
2. Put the files in `ds_business_process/ontology/<module>/` as
   `<module>.ttl` and `<module>-shapes.ttl`. Set `module`, `requires`
   and `files` in the working manifest. Key each SHA-256 hash by filename.
   Use the same key in the package registry and the table in this guide.
   The assembler writes the pinned `dcterms:requires` links in the package.
   Keep dependency links by IRI and leave issued packages intact.
   [Package registry](../batches/B72-release-package-inputs/build_index.py)
3. Register the query and expected answers. Include the module in cases
   that test the whole reference. Keep the recorded answers for cases
   whose scope stays the same, and verify changed answers from the
   registered graphs. Where the questions depend on external
   records, use a conforming test graph under the skill's example rule.
   Run `replay_questions.py --list` from the package validation tools to
   list the registered questions, including those in a new module.
   [Competency registry](../regression/cases.json)
4. Search for an existing module's name to find other registration points.
   Check the release builder, check scripts, projection inputs and prefixes,
   store configuration, regression data and module counts. Check this
   project's viewer, release catalog and operator guides too. Regenerate
   the HTML guides after applying a registration patch or changing
   their Markdown. Run `python3 scripts/build_docs_html.py` from the
   source checkout. It also builds the new module's README page.
   The registration patch adds the module's fixed prefix to the
   [projection profile](../projection/reference-profile.json).
5. Commit the candidate source and build the complete preview. Run the
   packaged graph checks, combined SHACL and competency replay. Run the
   projection preflight with `--preview` and the complete index. The
   preflight reads the package pins from that index. If the package graphs
   contain blank nodes, use the derived projection inputs described in the
   projection guide.
   [Package assembly](../batches/B72-release-package-inputs/README.md) · [Projection preflight](../projection/README.md)
6. Run `python3 ds_business_process/validation/dsbp_graph.py check` and
   `scripts/check-dsbp.sh`. Use `scripts/check.sh` if the change reaches
   outside `ds_business_process/`. Finish the independent review before
   merging.

Use a candidate version until the Ontology Owner approves the module's
first release at `1.0.0`. Target-store loads require the owner's approval.

## Follow links between modules

Each block quotes triples from the named module. A block can show a reference relationship or a vocabulary statement that tells a consuming project how to attach its own records.

### Core

Commercial & Marketing is part of Downstream Operations in the process hierarchy.

<!-- module: core -->
```turtle parse
@prefix proc: <https://w3id.org/ds-bp/ontology/process/> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .

proc:DSBP-P-000001 skos:broader proc:DSBP-P-000676 ;
    skos:prefLabel "Commercial & Marketing"@en .
proc:DSBP-P-000676 skos:prefLabel "Downstream Operations"@en .
proc:DSBP-P-000217 skos:prefLabel "Perform Production Accounting"@en .
proc:DSBP-P-000230 skos:prefLabel "Trading Management"@en .
proc:DSBP-P-000250 skos:prefLabel "Trade Capture"@en .
proc:DSBP-P-000427 skos:prefLabel "Terminal Loading"@en .
```

### KPI and Market Data

Gross input to atmospheric crude distillation units is a measure of the Perform Production Accounting process. The ICE Brent Crude futures benchmark links to the separate Futures settlement price measure definition. Benchmark identifiers and measure definitions let a project join its own data without including price observations or targets in the reference. [KPI](kpi/README.md) · [Market Data](market-data/README.md)

<!-- module: kpi -->
```turtle parse
@prefix dsbp: <https://w3id.org/ds-bp/ontology/> .
@prefix measure: <https://w3id.org/ds-bp/ontology/measure/> .
@prefix proc: <https://w3id.org/ds-bp/ontology/process/> .

@prefix skos: <http://www.w3.org/2004/02/skos/core#> .

measure:DSBP-M-000001 dsbp:isMeasureOf proc:DSBP-P-000217 ;
    skos:prefLabel "Gross input to atmospheric crude distillation units"@en .
measure:DSBP-M-000031 skos:prefLabel "Futures settlement price"@en .
```

<!-- module: market-data -->
```turtle parse
@prefix dsbp: <https://w3id.org/ds-bp/ontology/> .
@prefix measure: <https://w3id.org/ds-bp/ontology/measure/> .

@prefix skos: <http://www.w3.org/2004/02/skos/core#> .

<https://w3id.org/ds-bp/ontology/benchmark/ice-brent-futures>
    dsbp:priceOf measure:DSBP-M-000031 ;
    skos:prefLabel "ICE Brent Crude futures"@en .
```

### Party and Organization

The Party module links the Onboarding stage to Core processes. Party uses the Organization bibliography for its comparison with GLEIF parent records. Organization defines `forProcess` for responsibility assignments. To answer who is accountable at a particular company, add its assignments with the role and the RACI level. [Party](party/README.md) · [Organization](organization/README.md)

<!-- module: party -->
```turtle parse
@prefix dsbp: <https://w3id.org/ds-bp/ontology/> .
@prefix proc: <https://w3id.org/ds-bp/ontology/process/> .

<https://w3id.org/ds-bp/ontology/lifecycle-stage/onboarding>
    dsbp:stageProcess proc:DSBP-P-000624 .
```

<!-- module: organization -->
```turtle parse
@prefix dsbp: <https://w3id.org/ds-bp/ontology/> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

dsbp:forProcess rdfs:domain dsbp:ResponsibilityAssignment .
dsbp:assignedRole rdfs:domain dsbp:ResponsibilityAssignment .
dsbp:raciLevel rdfs:domain dsbp:ResponsibilityAssignment .
```

### Lane, Transport Mode and System

Trading Management has a Front Office placement. Terminal Loading has a Terminal Transfer classification. The System module records sanctions screening as a capability used in one of the Onboarding processes above. These links answer different questions about the work. [Lane](lane/README.md) · [Transport Mode](../batches/B46-transport-lanes/README.md) · [System](system/README.md)

<!-- module: lane -->
```turtle parse
@prefix dsbp: <https://w3id.org/ds-bp/ontology/> .
@prefix proc: <https://w3id.org/ds-bp/ontology/process/> .

proc:DSBP-P-000230 dsbp:officeLane <https://w3id.org/ds-bp/ontology/lane/front-office> .
```

<!-- module: transport-mode -->
```turtle parse
@prefix dsbp: <https://w3id.org/ds-bp/ontology/> .
@prefix proc: <https://w3id.org/ds-bp/ontology/process/> .

proc:DSBP-P-000427
    dsbp:transportMode <https://w3id.org/ds-bp/ontology/transport-mode/terminal-transfer> .
```

<!-- module: system -->
```turtle parse
@prefix dsbp: <https://w3id.org/ds-bp/ontology/> .
@prefix proc: <https://w3id.org/ds-bp/ontology/process/> .

<https://w3id.org/ds-bp/ontology/system-capability/sanctions-screening>
    dsbp:capabilityUsedIn proc:DSBP-P-000624 .
```

### Value Stream and Integration

Deal Negotiation and Capture is a step in the Commercial Hydrocarbon Lifecycle. It realizes the Trade Capture process in Core. Integration identifies `consumes` as contextual placement. Use declared production to identify an owning process under the product placement rule. [Value Stream](value-stream/README.md) · [Placement guide](integration/placement.md) · [Source authority guide](integration/authority.md)

<!-- module: value-stream -->
```turtle parse
@prefix dsbp: <https://w3id.org/ds-bp/ontology/> .
@prefix proc: <https://w3id.org/ds-bp/ontology/process/> .

@prefix skos: <http://www.w3.org/2004/02/skos/core#> .

<https://w3id.org/ds-bp/ontology/stream/commercial-hydrocarbon-lifecycle>
    skos:prefLabel "Commercial Hydrocarbon Lifecycle"@en ;
    dsbp:hasStage <https://w3id.org/ds-bp/ontology/stage/market-strategy-formation> .
<https://w3id.org/ds-bp/ontology/stage/market-strategy-formation>
    dsbp:hasProcess <https://w3id.org/ds-bp/ontology/value-stream-process/deal-negotiation-capture> .
<https://w3id.org/ds-bp/ontology/value-stream-process/deal-negotiation-capture>
    skos:prefLabel "Deal Negotiation and Capture"@en ;
    dsbp:realizes proc:DSBP-P-000250 .
```

<!-- module: integration -->
```turtle parse
@prefix dsbp: <https://w3id.org/ds-bp/ontology/> .

dsbp:consumes dsbp:placementKind <https://w3id.org/ds-bp/ontology/placement-kind/context> .
dsbp:produces dsbp:placementKind <https://w3id.org/ds-bp/ontology/placement-kind/owning-process> .
```

### Data Product, Logical Model and Technical Graph

Data Product cites the DPROD vocabulary for design declarations. Logical Model defines `logicalKey` to link an entity description to a declared key. Technical Graph links a reported measure record to the exact measure definition. Apply those three profiles to the design and deployment records supplied by your project. [Data Product](data-product/README.md) · [Logical Model](logical-model/README.md) · [Technical Graph](technical-graph/README.md)

<!-- module: data-product -->
```turtle parse
@prefix dcterms: <http://purl.org/dc/terms/> .

<https://w3id.org/ds-bp/ontology/modules/data-product>
    dcterms:references <https://www.omg.org/spec/DPROD/2026-06-01/> .
```

<!-- module: logical-model -->
```turtle parse
@prefix dsbp: <https://w3id.org/ds-bp/ontology/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .

dsbp:logicalKey a owl:AnnotationProperty .
```

<!-- module: technical-graph -->
```turtle parse
@prefix dsbp: <https://w3id.org/ds-bp/ontology/> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

dsbp:reportsMeasure rdfs:range dsbp:MeasureDefinition .
```

For questions that join several modules or use deployment fixtures, see the recorded queries and expected results. [Competency regression guide](../regression/README.md)
