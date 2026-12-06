# Read process placement claims

A placement can give context or identify the process responsible for producing a data product. Read the predicate and its `dsbp:placementKind` before you interpret a link. This profile gives the owning-process kind to `dsbp:produces`. All other declared placements carry context. [Integration vocabulary](integration.ttl) · [Integration shapes](integration-shapes.ttl)

| Claim | How to interpret it |
|---|---|
| A process or step produces a data product | The declared production link identifies the product's owning process or producing step in this profile. Trace a step's Core links when the question is about the underlying process. |
| A process or step consumes a data product | The product is a declared input or used resource. |
| A measure describes or informs a process | The link describes the measure's primary scope or its use elsewhere. Certification and company accountability need their own records. |
| A process has a lane or a step uses a capability | The link classifies the work or gives context for how it is performed. |
| A price or series refers to a measure | The link associates the definition with a price or series. It supplies no observed value. |

The Data Product shapes check the subject and product target. Integration checks the stage for a placement on a value-stream step. For ownership through a Core process, use the recorded production relationship and the Core identifier. For accountability in a deployment, follow the design and production links and read the applicable RACI assignment. Deployment records also distinguish actual runs from declared design. [Data Product](../data-product/README.md) · [Value Stream](../value-stream/README.md) · [Technical Graph](../technical-graph/README.md)

The owning-process interpretation is a project rule. A consumption record, catalog listing or observed activity is insufficient evidence for that claim. [OMG Data Product Ontology](https://www.omg.org/spec/DPROD/) · [PROV-O](https://www.w3.org/TR/prov-o/)

## Check the saved answers

Use Q07a and Q07b to trace products and identify products without a recorded owning process. Q37a separates the process a typical KPI measures from the processes it informs. Q37b traces a step's placement through the declared product or measure link. Q38a detects measure ownership or certification claims. Its positive control shows that the check rejects such links, including links through intermediate records. Q38b gives one count per declared placement predicate and preserves zero for predicates absent from the selected reference graphs. A zero count is specific to those packaged graphs. [Integration checks](../../batches/B63-integration/README.md) · [Competency regression](../../regression/README.md)
