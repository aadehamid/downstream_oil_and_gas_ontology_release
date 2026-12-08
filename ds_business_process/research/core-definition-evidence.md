# Core process vocabulary and relationship evidence

This review covers the 27 Core class and property declarations without complete public RDF bibliography in candidate `0af710b9`. It compares each local meaning with published practice. Local field choices, code lists and scope need their own decision evidence. Process placement, names and relationship assertions follow their own decisions.

## Verified publisher evidence

Perplexity located the standards and SIPOC guidance. I checked the original copies. W3C RDF 1.1 Concepts §3.1 defines triple components. RDF 1.1 Semantics Appendix D.1 distinguishes description of a triple from assertion of that triple. The reification and the asserted triple are logically independent. The Core evidence record requires a separately asserted direct relationship and allows only one evidence record for it. [RDF 1.1 Concepts](https://www.w3.org/TR/rdf11-concepts/#section-triples) · [RDF 1.1 Semantics, D.1](https://www.w3.org/TR/rdf11-mt/#reification)

W3C SKOS §3.5.1 distinguishes a concept from a class or property. §§5.3–5.4 cover preferred and alternative labels. §7.3 describes history notes. §§8.6.6–8.6.9 distinguish direct parent paths from transitive hierarchy and leave applications to make tree and cycle policy explicit. §10 covers mapping properties between schemes. Core's numeric display depth, history-only label field and APQC review disposition are local fields. The decision record establishes the relation the reviewer actually approved. [W3C SKOS Reference](https://www.w3.org/TR/skos-reference/)

OMG BPMN 2.0.2 §§8.4.13 and 13.3.1 define Sequence Flow's execution semantics, including order and token transfer. §§10.4.1 and 10.5.5 describe data associations and event definitions. A timer can have a date, duration or cycle. A process diagram or periodic trigger supplies no general order for all instances of a reference process. The ArchiMate 3.2 reference cards distinguish transfer, shown by Flow, from the temporal or causal relation shown by Triggering. The Core predicate carries the direction and conditions stated in its definition. [BPMN 2.0.2](https://www.omg.org/spec/BPMN/2.0.2/PDF) · [ArchiMate 3.2 Reference Cards, PDF p. 2](https://www.opengroup.org/sites/default/files/docs/downloads/n221p.pdf)

The AHRQ SIPOC guidance, steps 4–7, records outputs, users, inputs and suppliers separately. Core's planned fields record a design description. Its flow literals record governed names, with a separate modeled information or data artifact when a use case needs one. The field's presence is insufficient to establish a handoff, a prerequisite or an observed result. [AHRQ SIPOC guidance](https://digital.ahrq.gov/health-it-tools-and-resources/evaluation-resources/workflow-assessment-health-it-toolkit/all-workflow-tools/sipoc)

The annual 29 CFR §1910.119 text, paragraphs (f), (i) and (l), distinguishes governing operating procedures, pre-startup prerequisites and authorization or information associated with a change. Paragraph (i)(1) covers new facilities and facilities whose modifications are significant enough to require a change to the process safety information. Paragraph (i)(2) identifies the checks that must be complete before introducing highly hazardous chemicals in those cases. It supports an example of a substantive prerequisite. A chronology on its own does not establish one. [2025 CFR Title 29, volume 5, §1910.119](https://www.govinfo.gov/content/pkg/CFR-2025-title29-vol5/pdf/CFR-2025-title29-vol5-sec1910-119.pdf)

ADMS defines a semantic asset's status in a particular workflow. W3C OWL 2 §5.5 supplies the `owl:deprecated` annotation. Neither publication supplies Core's code lists. Review and publication, applicability in the concept's lifecycle, and an open hold have independent effects in this model. [ADMS, status](https://www.w3.org/TR/vocab-adms/#adms_status) · [OWL 2 Structural Specification, §5.5](https://www.w3.org/TR/owl2-syntax/#Annotation_Properties)

## Publisher copy record

| Copy | Retrieved UTC | SHA-256 |
| --- | --- | --- |
| RDF 1.1 Concepts | 2026-12-08 18:33:05 | `3838c992097f72ee8784b6c96194d9879f86f2e08f53ced5a05aa4031750c5ac` |
| RDF 1.1 Semantics | 2026-12-08 18:33:05 | `a4bc1dc53bc66fb7d57cd4b646e2527e35dbcce74fc54d8dd59beb255a830f80` |
| SKOS Reference | 2026-12-08 18:33:05 | `3aa00cd16ee4d86d3a19b75501bb317d0b0c134e1f4029e9f3098c4dd3669e4c` |
| BPMN 2.0.2 | 2026-12-08 17:59:27 | `d3d9258a70bf808c11ac52becea4ce645540a8b881117535f60a56fbf13e22f2` |
| ArchiMate reference cards | 2026-12-08 17:57:31 | `0dab858eda810c6bb67926e044951f540ec683dd5c35fbfd849ccffa0ef836df` |
| AHRQ SIPOC guidance | 2026-12-08 18:34:50 | `b44f4491ef4ad9367c92f7e1a903470a6b371a98e14c8e8e5cf60397ebf190b5` |
| 2025 CFR 29 §1910.119 | 2026-12-08 18:33:29 | `2faac8cb912f208e03751e801f192b80c509c3eb6ccf1dca0d7e04e8903f2721` |
| ADMS | 2026-12-08 18:34:50 | `533d103beb36841660a349e54b0365e8bd44545560573693f838759e0d2d8adf` |
| OWL 2 Structural Specification | 2026-12-08 18:33:05 | `2849f489758f82df474536d66ddd86bca8cf96f67500ce063faa172dc29ebf7a` |

## Proposed definitions and limits

| Term | Proposed definition | Evidence and limit |
| --- | --- | --- |
| `factSubject` | Links a canonical fact to the process that is the subject of its asserted relationship triple. | RDF 1.1 Concepts §3.1 and Semantics D.1. The local object is a Core process. |
| `factPredicate` | Links a canonical fact to the predicate of its asserted relationship triple. | RDF triple and reification components. The Core list of nine permitted predicates is local. |
| `factObject` | Links a canonical fact to the process that is the object of its asserted relationship triple. | RDF triple and reification components. The Core object must be a Core process. |
| `precedes` | Links a process that completes in full to the process that begins after that completion. | BPMN Sequence Flow illustrates execution order. Retain the Core requirement that the whole subject process completes before the object begins. It makes no guarantee of a universal order among sibling processes. |
| `triggeredBy` | Links a process to the process that generates, detects, manages or records an event that initiates or materially invokes it. | BPMN Event Definitions and ArchiMate Triggering. The subject is the invoked process. A periodic signal, handoff or exception establishes a trigger only where the source says so. |
| `informedBy` | Links a process to another process that supplies information it uses. | BPMN data associations and ArchiMate Flow support transfer of information. Keep the existing boundary with required output dependency. Two explicit links can record information moving in both directions. |
| `requires` | Links a process to another process whose work, control completion or condition is necessary for it to start, proceed or reach its controlled state. | 29 CFR §1910.119(i)(2) supplies a scoped readiness example. A later use of related information gives insufficient evidence of a prerequisite. |
| `governedBy` | Links a process to another process that owns the policy, authority, controls, delegation, limits or rules under which it operates. | 29 CFR §1910.119(f) supplies a governed-procedure example. Core's actual order and credit assertion has its own evidence record. Establish authority before adding an edge. |
| `cadence` | Links a periodically run process to the frequency specified for it in the cadence list. | BPMN TimerEventDefinition illustrates a recurring schedule. Retain an absent value where the source states no frequency. The reference uses a categorical list. |
| `operatingMode` | Links a process to its event-driven, periodic or continuous operating mode from the local list. | BPMN examples support event and timer modes. Evidence for a common continuously running category still needs a direct source for this field. |
| `plannedInput` | Records a named input that the process is designed to receive. | AHRQ SIPOC step 6. The literal describes design, with no assertion of an actual intake. |
| `plannedOutput` | Records a named output that the process is designed to produce. | AHRQ SIPOC step 4. The literal describes design, with no assertion of an observed result. |
| `keyInputFlow` | Records the governed name of an input the process consumes. | AHRQ SIPOC step 6 and BPMN data modeling. A literal identifies a name. Explicit handoff, dependency and data product edges have their own requirements. |
| `primaryOutputFlow` | Records the governed name of the process's principal output. | AHRQ SIPOC step 4 and BPMN data modeling. Main-output selection and literal representation are local. |
| `primaryPurpose` | Records the purpose for which the process was defined. | Find a published process reference requirement that names the intended purpose. The local field records a statement distinct from an output and a KPI target. |
| `apqcMappingDecision` | Links a concept to the recorded outcome of its APQC alignment review. | SKOS mapping properties support relations between schemes. The local audit field records a decision. A separately approved correspondence uses its reviewed SKOS mapping relation. The disposition field itself records only the review outcome. |
| `businessDomain` | Links a process or capability concept to the business domain responsible for it, from the business-domain list. | SKOS supplies classification machinery. A local ownership decision establishes the assignment. Find public evidence for the responsibility pattern before adopting a new domain claim. |
| `responsibleDomain` | Records the responsible business domain of a process as a literal in a historical reference version. | This property is deprecated in 2.0.0 in favor of `businessDomain`. OWL 2 supports the deprecation annotation. The literal's meaning comes from the historical Core decision. |
| `conceptKind` | Links a concept to its kind in the local concept-kind list. | SKOS §3.5.1 separates classification of concepts from OWL class axioms. Preserve filtering of structural anchors when asking for executable process concepts. |
| `taxonomyLevel` | Records the concept's rendered depth in the local process hierarchy, with roots at level zero. | SKOS supports hierarchy. Numbering and the choice of path are local and derived. Security, importance and responsibility rely on their own modeled facts. |
| `priorPreferredLabel` | Records a formerly preferred label as migration history. | SKOS distinguishes history notes from alternate lexical labels. Keep the local restriction that ambiguous or obsolete labels stay out of search aliases. |
| `plannedChildNote` | Records a possible future child process named in the source but absent from the approved process taxonomy. | SKOS documentation and the hierarchy comparison. Use an approved concept and an explicit parent relation when adding a child. The note carries no placement decision. |
| `planningLevel` | Links a process to its planning horizon in the planning-level list. | Check published industrial planning models for independent horizons and decision rights. The local planning hierarchy and numeric taxonomy depth serve different purposes. |
| `governanceStatus` | Links a concept to its review or governance stage in the governance-status list. | ADMS supplies a workflow-status comparison. The field does not stand in for a lifecycle state or hold. |
| `lifecycleStatus` | Links a concept to its lifecycle state in the lifecycle-status list. | ADMS supplies a lifecycle-status comparison, and OWL 2 supplies the deprecation annotation. The local rule requires the annotation on deprecated and retired concepts. |
| `holdStatus` | Links a concept to its hold category in the hold-status list. | ADMS supplies a status comparison. Hold categories and their effect on approval are local and need separate recorded evidence. |
| `holdReason` | Records the stated reason a concept is on hold. | The reason is independent of classification and lifecycle. Direct public support for a reason field in an ontology workflow needs verification. |

## Validation boundary

The assembled `0af710b9` Core graph has one canonical relationship and its evidence record. In a read-only probe, removing the direct link left the evidence record in place and triggered a missing-edge violation. Removing the record left the direct link queryable and triggered a missing-record violation. Adding a second record for the same link triggered the duplicate-record constraint. The published RDF pattern supports the distinction. The local SHACL checks establish the stronger relationship between the two representations.

For a later application, keep the existing graph axioms and process endpoints unchanged unless a separate decision authorizes a semantic change. Prove that a recurring trigger, an informational transfer and a prerequisite have distinct answers. Keep a former label out of alias lookup. Confirm that the source register and citation query reflect the exact published locators. Keep terms with indirect evidence open until the applicable source or local decision is verified.
