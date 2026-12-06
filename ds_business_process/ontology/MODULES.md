# How the ontology modules connect

Start with Core to find a process and its stable identifier. Use that identifier to follow a measure, a responsibility, a system capability or a value-stream step back to the process. For deployment records, use the same reference identifiers in a separate graph that supplies the company's own facts.

## Select a package set

Read the per-module manifests for versions, file hashes and dependencies. Use the package index from the same build to select the exact versions together. The assembly and replay commands verify those pins before they use the graphs. [Package assembly](../batches/B72-release-package-inputs/README.md)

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
| `party` | How do parties, their contextual roles, accounts, sites and customer stages relate? | `core` |
| `system` | Which system capabilities support a process? | `core` |
| `technical-graph` | What evidence identifies the asset version, run or measure a deployment actually reported? | `core`, `kpi`, `system` |
| `transport-mode` | Which transport mode is recorded for a process? | `core`, `organization`, `party` |
| `value-stream` | Which processes put a stage's steps into practice? | `core`, `data-product`, `kpi`, `party` |

## Follow links between modules

Each block quotes triples from the named module. A block can show a reference relationship or a vocabulary statement that tells a consuming project how to attach its own records.

### Core

Commercial & Marketing is part of Downstream Operations in the process hierarchy.

<!-- module: core -->
```turtle
@prefix proc: <https://w3id.org/ds-bp/ontology/process/> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .

proc:DSBP-P-000001 skos:broader proc:DSBP-P-000676 .
```

### KPI and Market Data

Gross input to atmospheric crude distillation units describes Perform Production Accounting. The ICE Brent Crude futures benchmark links to the separate Futures settlement price measure definition. Benchmark identifiers and measure definitions let a project join its own data without including price observations or targets in the reference. [KPI](kpi/README.md) · [Market Data](market-data/README.md)

<!-- module: kpi -->
```turtle
@prefix dsbp: <https://w3id.org/ds-bp/ontology/> .
@prefix measure: <https://w3id.org/ds-bp/ontology/measure/> .
@prefix proc: <https://w3id.org/ds-bp/ontology/process/> .

measure:DSBP-M-000001 dsbp:isMeasureOf proc:DSBP-P-000217 .
```

<!-- module: market-data -->
```turtle
@prefix dsbp: <https://w3id.org/ds-bp/ontology/> .
@prefix measure: <https://w3id.org/ds-bp/ontology/measure/> .

<https://w3id.org/ds-bp/ontology/benchmark/ice-brent-futures>
    dsbp:priceOf measure:DSBP-M-000031 .
```

### Party and Organization

The Party module links the Onboarding stage to Core processes. Organization defines `forProcess` for responsibility assignments. To answer who is accountable at a particular company, add its assignments with the role and the RACI level. [Party](party/README.md) · [Organization](organization/README.md)

<!-- module: party -->
```turtle
@prefix dsbp: <https://w3id.org/ds-bp/ontology/> .
@prefix proc: <https://w3id.org/ds-bp/ontology/process/> .

<https://w3id.org/ds-bp/ontology/lifecycle-stage/onboarding>
    dsbp:stageProcess proc:DSBP-P-000624 .
```

<!-- module: organization -->
```turtle
@prefix dsbp: <https://w3id.org/ds-bp/ontology/> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

dsbp:forProcess rdfs:domain dsbp:ResponsibilityAssignment .
```

### Lane, Transport Mode and System

Trading Management has a Front Office placement. Terminal Loading has a Terminal Transfer classification. The System module records sanctions screening as a capability used in one of the Onboarding processes above. These links answer different questions about the work. [Lane](lane/README.md) · [System](system/README.md)

<!-- module: lane -->
```turtle
@prefix dsbp: <https://w3id.org/ds-bp/ontology/> .
@prefix proc: <https://w3id.org/ds-bp/ontology/process/> .

proc:DSBP-P-000230 dsbp:officeLane <https://w3id.org/ds-bp/ontology/lane/front-office> .
```

<!-- module: transport-mode -->
```turtle
@prefix dsbp: <https://w3id.org/ds-bp/ontology/> .
@prefix proc: <https://w3id.org/ds-bp/ontology/process/> .

proc:DSBP-P-000427
    dsbp:transportMode <https://w3id.org/ds-bp/ontology/transport-mode/terminal-transfer> .
```

<!-- module: system -->
```turtle
@prefix dsbp: <https://w3id.org/ds-bp/ontology/> .
@prefix proc: <https://w3id.org/ds-bp/ontology/process/> .

<https://w3id.org/ds-bp/ontology/system-capability/sanctions-screening>
    dsbp:capabilityUsedIn proc:DSBP-P-000624 .
```

### Value Stream and Integration

Deal Negotiation and Capture realizes Trade Capture in the Commercial Hydrocarbon Lifecycle. Integration identifies `consumes` as contextual placement. Use declared production to identify an owning process under the product placement rule. [Value Stream](value-stream/README.md)

<!-- module: value-stream -->
```turtle
@prefix dsbp: <https://w3id.org/ds-bp/ontology/> .
@prefix proc: <https://w3id.org/ds-bp/ontology/process/> .

<https://w3id.org/ds-bp/ontology/value-stream-process/deal-negotiation-capture>
    dsbp:realizes proc:DSBP-P-000250 .
```

<!-- module: integration -->
```turtle
@prefix dsbp: <https://w3id.org/ds-bp/ontology/> .

dsbp:consumes dsbp:placementKind <https://w3id.org/ds-bp/ontology/placement-kind/context> .
```

### Data Product, Logical Model and Technical Graph

Data Product cites the DPROD vocabulary for design declarations. Logical Model defines `logicalKey` to link an entity description to a declared key. Technical Graph links a reported measure record to the exact measure definition. Apply those three profiles to the design and deployment records supplied by your project. [Data Product](data-product/README.md) · [Logical Model](logical-model/README.md) · [Technical Graph](technical-graph/README.md)

<!-- module: data-product -->
```turtle
@prefix dcterms: <http://purl.org/dc/terms/> .

<https://w3id.org/ds-bp/ontology/modules/data-product>
    dcterms:references <https://www.omg.org/spec/DPROD/2026-06-01/> .
```

<!-- module: logical-model -->
```turtle
@prefix dsbp: <https://w3id.org/ds-bp/ontology/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .

dsbp:logicalKey a owl:AnnotationProperty .
```

<!-- module: technical-graph -->
```turtle
@prefix dsbp: <https://w3id.org/ds-bp/ontology/> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

dsbp:reportsMeasure rdfs:range dsbp:MeasureDefinition .
```

For questions that join several modules or use deployment fixtures, see the recorded queries and expected results. [Competency regression guide](../regression/README.md)
