# Refinery measure unit links

DSBP-DEC-0334 records four approved measure-definition unit links. The packaged V2 check verifies the full set of approved unit links against the pinned publisher files. B205 adds three more links and their observation rules. [B205 reporting scopes](../B205-ethanol-qudt-units/README.md) Each unit link belongs to a measure definition. Its existing text unit and formula remain in the KPI record.

| Measure | QUDT unit | Required source context |
| --- | --- | --- |
| DSBP-M-000002 | `BBL_US-PER-DAY` | Keep the calendar-day capacity basis. Stream-day capacity is a different reporting convention. |
| DSBP-M-000003 | `PERCENT` | The denominator is operable calendar-day capacity. Preserve the published percent scale. |
| DSBP-M-000005 | `BBL_US-PER-DAY` | The selected EIA monthly rate series reports thousands of barrels per day. Preserve the reported value, unit and multiplier in any imported observation. A published value of 11,451 means 11,451,000 U.S. barrels per day. |
| DSBP-M-000006 | `PERCENT` | Keep the product and applicable EIA numerator adjustments with each imported observation. |

Use the raw QUDT 3.5.4 sources from commit `91870e1e281e5ce048e019eb5871832f2ee69f1d`. The validator verifies SHA-256 before it reads the publisher's unit and property declarations. [QUDT units](https://raw.githubusercontent.com/qudt/qudt-public-repo/91870e1e281e5ce048e019eb5871832f2ee69f1d/src/main/rdf/vocab/unit/VOCAB_QUDT-UNITS-ALL.ttl) · [QUDT schema](https://raw.githubusercontent.com/qudt/qudt-public-repo/91870e1e281e5ce048e019eb5871832f2ee69f1d/src/main/rdf/schema/SCHEMA_QUDT.ttl)

The package tests reject a missing unit, a wrong unit and an incorrect reporting basis. Supply the original publisher files as `VOCAB_QUDT-UNITS-ALL.ttl` and `SCHEMA_QUDT.ttl` in the local directory passed to `--qudt-source-dir`.

Before loading prepared EIA observations, check the source context in a file containing a JSON array of observation records. The fields below cover DSBP-M-000005 and DSBP-M-000006. B205 records the fields for gross distillation input and the two ethanol measures.

```sh usage=ds_business_process/batches/B203-refinery-qudt-units/check_observations.py
python3 ds_business_process/batches/B203-refinery-qudt-units/check_observations.py "$observations"
```

For net production, include `measure`, `source`, `period` (YYYY-MM), `reported_unit`, `reported_value`, `multiplier`, `unit` and `value`. For yield from January 2009, include `measure`, `method_source`, `period`, `product` as named in the EIA table, `reported_unit`, `reported_value`, `value`, `unit` and `numerator_adjustments`. Keep the published numeric percentage when the unit is `PERCENT`. Use the original EIA links below. The “Refinery Yield” entry in the EIA table definitions distinguishes the formula before January 2009 from the current formula. The monthly series contains observations before January 2009. This check covers the current formula. It requires the numerator adjustments named in the definitions for the three affected products and uses the product names from the monthly yield table. Apply the result to the prepared file before any store operation.

[Local package checks](../../validation/README.md#check-the-packaged-core-release) · [EIA utilization and capacity](https://www.eia.gov/dnav/pet/tbldefs/pet_pnp_unc_tbldef2.asp) · [EIA net production](https://www.eia.gov/dnav/pet/pet_pnp_refp2_dc_nus_mbblpd_m.htm) · [EIA refinery yield definitions](https://www.eia.gov/dnav/pet/tbldefs/pet_pnp_pct_tbldef2.asp) · [EIA monthly refinery yield series](https://www.eia.gov/dnav/pet/pet_pnp_pct_dc_nus_pct_m.htm)
