# Refinery unit application rehearsal

The stand-in approved four measure-definition unit links under DSBP-DEC-0104. This local rehearsal verifies the approved pairs against the pinned publisher files. The working KPI graph still needs the four links and the packaged V2 check. The unit lemma is an addition to a measure definition. Its existing text unit and formula remain in the KPI record.

| Measure | QUDT unit | Required source context |
| --- | --- | --- |
| DSBP-M-000002 | `BBL_US-PER-DAY` | Keep the calendar-day capacity basis. Stream-day capacity is a different reporting convention. |
| DSBP-M-000003 | `PERCENT` | The denominator is operable calendar-day capacity. Preserve the published percent scale. |
| DSBP-M-000005 | `BBL_US-PER-DAY` | The selected EIA monthly rate series reports thousands of barrels per day. Preserve the reported value, unit and multiplier in any imported observation. A published value of 11,451 means 11,451,000 U.S. barrels per day. |
| DSBP-M-000006 | `PERCENT` | Keep the product and applicable EIA numerator adjustments with each imported observation. |

Use the raw QUDT 3.5.4 sources from commit `91870e1e281e5ce048e019eb5871832f2ee69f1d`. The validator verifies SHA-256 before it reads the publisher's unit and property declarations. The paid or deployment-specific reporting paths remain governed by their own rules. [QUDT units](https://raw.githubusercontent.com/qudt/qudt-public-repo/91870e1e281e5ce048e019eb5871832f2ee69f1d/src/main/rdf/vocab/unit/VOCAB_QUDT-UNITS-ALL.ttl) · [QUDT schema](https://raw.githubusercontent.com/qudt/qudt-public-repo/91870e1e281e5ce048e019eb5871832f2ee69f1d/src/main/rdf/schema/SCHEMA_QUDT.ttl)

The placement tests exercise a missing unit, a wrong unit and an incorrect reporting basis. Before application, wire the guard into the assembled package check and verify how the observation import preserves unit scale and product-specific formula scope. The held throughput and processing-gain measures, and the separate three-row pilot, are outside this batch's approval. [EIA utilization and capacity](https://www.eia.gov/dnav/pet/tbldefs/pet_pnp_unc_tbldef2.asp) · [EIA net production](https://www.eia.gov/dnav/pet/pet_pnp_refp2_dc_nus_mbblpd_m.htm) · [EIA refinery yield](https://www.eia.gov/dnav/pet/tbldefs/pet_pnp_pct_tbldef2.asp)
