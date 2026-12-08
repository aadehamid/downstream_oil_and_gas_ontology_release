# Coverage review of dispatch and fuel transfers

The Core places production-site dispatch under Midstream & Logistics and renewable fuel transfer evidence under Commercial & Marketing, in Supply & Trading. Renewable Fuels provides the underlying production and pathway evidence. Test the three areas together when a consignment leaves a production site. [Dispatch decisions](../B90-plant-dispatch/README.md) · [Fuel transfer decision](../B196-renewable-fuel-transfer-evidence/README.md)

## Production-site dispatch

Perplexity found the April 2015 UK Rail Accident Investigation Branch report on the Stoke Lane derailment. Paragraph 41 on printed page 18 records that freight train 6M35 departed Humber refinery. Paragraph 16 on page 12 names DB Schenker as the operator and records that it owned the locomotive and employed the driver. Other parties owned and maintained the wagons. The example distinguishes the production-site departure from the role of the carrier. The publisher PDF read for this review has SHA-256 `72d0ad0f28d0bd8532861c1510f8fdfcee48565d1511e1965b1f3ee01bf492b3`. [RAIB report 02/2015](https://assets.publishing.service.gov.uk/media/5a803a77e5274a2e8ab4eee7/150402_R022015_Stoke_Lane.pdf)

| Case | Expected interpretation |
| --- | --- |
| A loaded train departs the refinery | Record the verified departure under production-site dispatch. The train operator's carriage responsibility is a separate fact. The report leaves the custody and title events unspecified. |
| A refinery transfers feedstock to an onsite chemical plant | EIA-810 can count the transfer as a refinery shipment for its reporting boundary. A movement that stays within the production site does not meet the Core dispatch definition. |
| Product has been loaded and a shipping document exists | Loading and document generation are separate steps. Verify actual departure or crossing of the outbound shipping interface before recording dispatch. |

EIA-810 names the onsite reporting case. ASCM distinguishes loading and shipping, with separate external and internal order cases. These sources support the distinction by event. The mode, shipment contract and operator determine who records the evidence. [EIA, ASCM and dispatch evidence](../B90-plant-dispatch/evidence.md)

## Fuel transfer evidence

| Case | Expected interpretation |
| --- | --- |
| A distributor transfers eligible renewable fuel it purchased | The program may require the distributor to exchange evidence for its own transfer. Producer registration and pathway certification keep their existing scope. |
| A biointermediate changes custody at a renewable fuel production facility | RFS §80.1453(f) distinguishes title from custody. The additional documents can be required on delivery to a production facility without a change of title. |
| A separated RIN changes hands without fuel | Use environmental credit management and the relevant registry process. The document rule does not create a physical departure or a fuel-transfer event. |

Q73 checks the structure of a fuel transfer record. Q78 checks the separate dispatch process under Midstream & Logistics. Q108 checks the commercial process and the separate pathway, environmental credit and registry responsibilities. These checks support the boundaries described above. The coverage table still needs the remaining mode and operating-model cases and owner approval. [Fuel transfer evidence and tests](../B196-renewable-fuel-transfer-evidence/README.md) · [Coverage register](../../registers/coverage.md)
