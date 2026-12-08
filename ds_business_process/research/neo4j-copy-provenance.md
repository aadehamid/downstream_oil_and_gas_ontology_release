# Neo4j copy provenance evidence

Perplexity acted as the delegated reviewer under DSBP-DEC-0104 on December
7, 2026. It approved keeping the administrative records in verified package
metadata and target observations. It described the placement as “provenance
continuity” and required that the process:

1. Preserve and map the former module, dependency, release and readiness records.
2. Verify the full reference content against independently pinned inputs.
3. Bind durable evidence to the observed target, source commit and load report.
4. Test each consumer contract and record overlay and transaction scope separately.

DCAT 3 section 1 leaves catalog deployment open. Section 6.5 describes a
catalog record as registration of a resource. PROV-O section 1 describes
exchange of provenance information across systems. Neo4j documents the
atomic database transaction and its read isolation separately. These sources
support the location of the records. The deployment owner still checks any
consumer that used the predecessor's database marker.
[DCAT 3](https://www.w3.org/TR/vocab-dcat-3/#Class:Catalog_Record) · [PROV-O](https://www.w3.org/TR/prov-o/#introduction) · [Neo4j transactions](https://neo4j.com/docs/operations-manual/current/database-internals/transaction-management/) · [Neo4j concurrent access](https://neo4j.com/docs/operations-manual/current/database-internals/concurrent-data-access/)

The file-only proof for preview source commit `9ca84259` checked 13 catalog
version IRIs and 28 dependency pins against the indexed ontology files.
It verified that both disposable Neo4j observations refer to distinct
databases, the same source commit and the same load-report digest.

In a separate disposable test, the copy code at `843941ac` loaded the
verified preview, refused a changed module tag on a node and a relationship,
copied 3,074 nodes and 14,696 relationships, and confirmed an exact retry
without a write. The probe exercised the copy transaction with disposable
databases. The [operator evidence procedure](../projection/README.md#read-module-provenance-and-copy-evidence)
sets the retention rules for a future approved deployment. Consumer
compatibility in that deployment remains open.
