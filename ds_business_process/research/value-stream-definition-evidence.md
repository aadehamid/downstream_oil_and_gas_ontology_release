# Value Stream definitions and public evidence

The inventory on `7d4a9962` found 16 Value Stream declarations with labels and definitions that lacked a complete public bibliography. The proposals below preserve the existing graph's direction, endpoints and placement rules. Sources establish different parts of each definition. Local decisions establish the exact predicates and record structure.

| Term | Proposed definition | Evidence and limit |
| --- | --- | --- |
| `ValueStreamProcess` | A unit of work defined for a stage of a value stream. | ArchiMate separates Value Stream from Capability and Business Process. BPMN's Call Activity illustrates a contextual reference to reusable behavior. This model assigns one capability and permits no Core process reference where the source names none. |
| `hasStage` | Links a value stream to a stage it contains. | ArchiMate Composition gives the whole-part comparison. Keep the stream-stage membership and the stage presentation position separate. |
| `hasProcess` | Links a stage to a value-stream process defined for that stage. | ArchiMate Composition supplies the grouping comparison. The contextual process stays in its stage. Its Core references retain their taxonomy parents. |
| `usesCapability` | Links a value-stream process to the capability it uses. | ArchiMate defines Capability as an ability. The single capability rule for a contextual step is local. |
| `usesCapabilityInStream` | Links a value stream to a capability used in that stream. | ArchiMate distinguishes the ability from the value-producing activities. A stream-level link alone supplies no evidence of use in a specific stage. |
| `alignsToProcessGroup` | Links a capability to a Core process group it aligns with. | ArchiMate Grouping provides a comparison. Establish the alignment from the local Core hierarchy and the reviewed scope of the capability. |
| `realizes` | Links a value-stream process to a Core process it realizes or refers to. | ArchiMate Realization illustrates implementation of an abstraction. This ontology also permits contextual references. Preserve the Core process's parent and do not treat the local link as an ArchiMate equivalence. |
| `trigger` | Records the condition or event that starts the value stream. | BPMN Start Event and ArchiMate Triggering illustrate starts. The stream-level condition is a literal stated by the source. |
| `outcome` | Records the result the value stream delivers when it ends. | ArchiMate Outcome supplies the result comparison. BPMN distinguishes where the process ends from what the stakeholder receives. |
| `feeds` | Links a value-stream process to another that uses an output it provides. | ArchiMate Flow and BPMN data modeling illustrate transfer. Require evidence that the target uses the stated output. The inherited Order to Cash edge needs the separate disposition below. |
| `informs` | Links a value-stream process to another that receives information from it. | ArchiMate Flow and BPMN Message Flow illustrate information transfer. A BPMN Message Flow has participant scope. The local link still needs evidence of the information supplied. |
| `loopsTo` | Links a value-stream process to another that starts a new cycle using its feedback. | BPMN loop characteristics illustrate repetition. Repetition alone supplies insufficient evidence of a feedback link. Use an explicit source-supported return to a new cycle. |
| `MeasureLink` | A cited record that associates a value-stream process with a measure definition and names the kind of relationship. | SOSA separates contextual observation from what it observes. The local record represents where a reusable measure is used. It does not record an observed value, assign KPI status or certify the process. |
| `measureLink` | Links a value-stream process to the record of its relationship to a measure. | SOSA provides a comparison for separating the contextual record from the thing being measured. The record and its evidence follow the local shape. |
| `measure` | Links a measure-placement record to the measure definition it references. | SOSA illustrates a reference from a contextual record to the property it describes. A measure definition is not necessarily a SOSA Observable Property. |
| `relationship` | Links a measure-placement record to its relationship kind in the measure-relationship list. | The local choice records how the process relates to the measure. The general separation of context and definition is comparable to SOSA. Leave another placement's relationship unchanged. |

## Publisher passages

- **The Open Group ArchiMate 3.2 Reference Cards, N221, 2022.** PDF page 2, Relationships. Composition “Represents that an element consists of one or more other concepts.” Flow “Represents transfer from one element to another.” Triggering “Represents a temporal or causal relationship between elements.” PDF page 3 defines Outcome as an “end result, effect, or consequence of a certain state of affairs.” Page 5 defines Value Stream and Capability. Page 6 defines Business Process. Page 13 describes Grouping as concepts that belong together based on a common characteristic. [Publisher reference cards](https://www.opengroup.org/sites/default/files/docs/downloads/n221p.pdf)
- **OMG BPMN 2.0.2, December 2013, formal/2013-12-09.** Section 9.4 describes “the flow of Messages between two Participants.” Section 10.3.8 explains that “The StandardLoopCharacteristics class defines looping behavior based on a boolean condition.” Sections 10.5.2 and 10.5.3 distinguish Start and End Events. Section 10.4 supplies the input and output comparison. [OMG specification](https://www.omg.org/spec/BPMN/2.0.2/PDF)
- **W3C and OGC Semantic Sensor Network Ontology, 19 October 2017.** Sections 4.3.2.1 to 4.3.2.3 describe an Observable Property and an Observation with a separate observed-property reference. The Observation definition begins “Act of carrying out an (Observation) Procedure to estimate or calculate a value of a property of a FeatureOfInterest.” [Dated W3C Recommendation](https://www.w3.org/TR/2017/REC-vocab-ssn-20171019/)

Perplexity also identified the full ArchiMate Strategy Layer chapter and TOGAF Value Streams guide. Both publisher URLs returned a sign-in surface in the file check. The proposed definitions rely on the publisher copies above. [ArchiMate Strategy Layer](https://pubs.opengroup.org/architecture/archimate32-doc/ch-Strategy-Layer.html) · [TOGAF Series Guide](https://pubs.opengroup.org/togaf-standard/business-architecture/value-streams.html)

## Proposed disposition for the inherited Order to Cash handoff

The candidate contains one `feeds` edge. Develop Root Cause Analysis and Action Plan points to Maintain Commercial Policies. The first process's source covers corrective action for a complaint. The second process's sources describe commercial terms. Perplexity's targeted research found quality feedback and policy review examples. The passages reviewed supply no direct evidence that the commercial policy process uses the corrective action plan.

Shell's lubricants account describes a method for “handling customer complaints and carrying out root-cause analysis.” It supports retaining the complaint investigation and root-cause work. The article's technical example concerns customer complaints and fogging in automotive materials. The example gives no delivery route to the separate commercial policies process. [Shell TechXplorer Digest 2021](https://www.shell.com/what-we-do/technology-and-innovation/shell-techxplorer-digest/shell-techxplorer-digest-2021/_jcr_content/root/main/section/simple/call_to_action_copy/links/item0.stream/1669901239768/eff002e392487177be763f9387fd09428ee98555/digest.pdf)

DSBP-DEC-0326 applies the withdrawal. The migration ledger now records the inherited edge and its disposition. Both processes and their Core references, stage and capability assignments carry forward. [Flow migration ledger](../migration/value-stream-flow-map.csv) A company extension can record the link where the company establishes the actual use of the plan. Apply the same evidence test to any proposed replacement relation. The release replay must preserve stage membership, capability assignments, process-group alignment, earlier handoff dispositions and the linked measure definitions. Confirm the exact single-edge difference and the unchanged competency answers except those that deliberately report the edge or its disposition.

## Publisher copy record

| Original copy | Retrieved UTC | SHA-256 |
| --- | --- | --- |
| ArchiMate 3.2 reference cards PDF | 2026-12-08 17:57:31 | `0dab858eda810c6bb67926e044951f540ec683dd5c35fbfd849ccffa0ef836df` |
| OMG BPMN 2.0.2 PDF | 2026-12-08 17:59:27 | `d3d9258a70bf808c11ac52becea4ce645540a8b881117535f60a56fbf13e22f2` |
| W3C SSN/SOSA Recommendation HTML | 2026-12-08 19:07:37 | `f563c81c267c36d9a59a163c0a1cafcd75a0eedb5664e20a778fed8547fee31f` |
| Shell TechXplorer Digest 2021 PDF | 2026-12-08 19:16:51 | `2e5917c9420c7f716704c4a2d1df2b55f85fba37ca0284a6addfac4986e01ad1` |
