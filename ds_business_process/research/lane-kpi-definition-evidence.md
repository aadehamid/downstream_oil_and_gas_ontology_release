# Office placement and measure distinction

The two proposals below address the open Lane and KPI bibliography entries. They preserve the inherited property domains, ranges and asserted relationships.

| Term | Proposed definition | Evidence and limit |
| --- | --- | --- |
| `officeLane` | Links a process to the office lane assigned to it in the process map. | Trafigura and the Committee of Chief Risk Officers describe front, middle and back office with different placements for operational work. BPMN supplies a partition comparison. This ontology uses a separate operations category for physical execution. Each assignment applies to the process where the map records it. A child needs its own assignment. |
| `notToBeConfusedWith` | Links a measure definition to another measure definition that a reader could mistake for it. | DSBP-DEC-0309 governs this editorial link. Use it from the definition being explained to the potentially confusable definition. State the distinguishing calculation, population or scope in a scope note. SKOS supports this documentation role. A paired measure comparison does not establish a mapping or a logical axiom. |

## Verified publisher evidence

- **Trafigura EMTN Base Prospectus, 27 June 2025, printed page 126, Operational Organisation and Procedures.** The front office consists of “traders on the different trading desks.” The middle office provides “necessary support functions to the front office (Deals Desk, operations, chartering, contracts administration and finance).” The back office provides “diversified services to Trafigura’s operations (accounting, legal, compliance, corporate affairs, tax, IT and human resources).” This operator puts operations inside the middle office. Candidate process assignments still require their own evidence. [Trafigura publisher PDF](https://www.trafigura.com/media/4a5oa3jn/trafigura-emtn-base-prospectus-2025-final.pdf)
- **Committee of Chief Risk Officers, 2002 white paper, Logistics.** The Lane module's existing evidence describes scheduling physical movements and nominations under front-office work. The Trafigura example gives a different placement for related execution functions. Preserve both evidence patterns without adding a company-specific lane or universal reporting assignment. [SEC-filed exhibit](https://www.sec.gov/Archives/edgar/data/67646/000119312503054119/dex991.htm)
- **OMG BPMN 2.0.2, §10.8, Lanes.** “Lanes are used to organize and categorize Activities within a Pool. The meaning of the Lanes is up to the modeler.” The comparison supports explicit categorization. The model's ordering and code values follow the Lane decision and shape. [OMG specification](https://www.omg.org/spec/BPMN/2.0.2/PDF)
- **W3C SKOS Reference, §7.1, Documentation Properties.** A note may contain “information about the scope of a concept, editorial information, or any other type of information.” The same section describes “extension points for defining more specific types of note.” The scope note explains the distinction. The reference model uses the existing object property as the directional pointer. [W3C Recommendation](https://www.w3.org/TR/skos-reference/#notes)

Perplexity located an OECD example that distinguishes capital services from the value of capital. The publisher's HTML endpoint returned HTTP 403 during verification. The example remains a lead for the KPI review. [OECD Compendium of Productivity Indicators](https://www.oecd.org/en/publications/oecd-compendium-of-productivity-indicators_f25cdb25-en/full-report/component-3.html)

| Original copy | Retrieved UTC | SHA-256 |
| --- | --- | --- |
| Trafigura 2025 prospectus PDF | 2026-12-08 19:17:56 | `8d3d343519e9eadc14b67f6078dee673f949c60f388de1c6e2bba3c4143ea99e` |
| BPMN 2.0.2 PDF | 2026-12-08 17:59:27 | `d3d9258a70bf808c11ac52becea4ce645540a8b881117535f60a56fbf13e22f2` |
| SKOS Reference HTML | 2026-12-08 18:33:05 | `3aa00cd16ee4d86d3a19b75501bb317d0b0c134e1f4029e9f3098c4dd3669e4c` |

DSBP-DEC-0325 records the delegated Lane decision on the reviewed wording and the application of both definitions. [Decision register](../registers/decision-register.md)
