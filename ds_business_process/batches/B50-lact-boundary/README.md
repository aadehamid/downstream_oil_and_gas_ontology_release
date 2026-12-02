# Batch B50: where crude gathering meets the Upstream fence

Status: decided, DSBP-DEC-0130. The batch changes no text of the core, so it has no build script, like batch B18.

## Why

The vision adds crude gathering under Midstream & Logistics (H-10, DSBP-DEC-0043), and the scope review keeps Upstream out (DSBP-DEC-0046). Both left the line between them for an evidence row. The outside industry review of 2026-12-02 asked where that line is. The owner chose the LACT unit on 2026-12-02 ("All as recommended").

## The line

A LACT unit (lease automatic custody transfer) is the metering skid on a lease that hands produced crude to the pipeline or other carrier without anyone attending it. It measures the volume and quality that change hands.

- **Upstream, out of the reference:** the well, treating and storing oil on the lease, and the producer's royalty measurement.
- **Downstream reference, in:** everything from the LACT unit's custody transfer onward. Crude gathering (Midstream & Logistics) moves the oil; lease purchasing and lease actualization (Supply & Trading) buy it and settle it.
- **No LACT unit:** where crude is trucked from lease tanks, the line is the custody transfer at the lease tank, gauged by hand and written on the run ticket (API MPMS Chapter 18.1). Perform Lease Actualization already reads both run tickets and LACT records, so nothing it covers falls outside the line.
- **Custody, not title:** the LACT unit is where custody passes. When ownership passes is set by the purchase contract. BLM's rule defines the transporter (who moves the oil) and the purchaser (who takes ownership) separately.

## The evidence

`evidence.csv` holds 11 rows. `sources.csv` lists the three eCFR sections, which are new. The other rows cite sources the register already holds: API's 2025 Petroleum Measurement catalogue (`src-api-mpms-001`) and the 10-Ks `paa-10k`, `mplx-10k` and `dkl-10k`, listed by batches B5 and B7.

| Claim | Source | Tier |
|---|---|---|
| The LACT system is the custody transfer of lease oil to the transporting carrier | 43 CFR 3174.1, last amended 2017-01-18 per eCFR's versions API | 1, regulator |
| Oil is measured on the lease, by tank gauging or a LACT system | 43 CFR 3174.2, last amended 2017-01-18 | 1, regulator |
| The transporter moves oil from the measurement point; the purchaser takes ownership | 43 CFR 3170.3, last amended 2017-01-18 | 1, regulator |
| The industry standard for LACT systems, and for lease-tank truck gathering | API MPMS Chapter 6.4A (1st edition, December 2023, which supersedes Chapter 6.1) and Chapter 18.1 (3rd edition, May 2018, reaffirmed September 2023), link and title only | 1, standard |
| Crude gathering is part of a logistics business: Plains' Crude Oil segment, MPLX's Crude Oil and Products Logistics segment, Delek Logistics' Midland Gathering System | Plains All American, MPLX and Delek Logistics 10-Ks for 2025 | 2, three companies |

Each eCFR and 10-K passage is quoted from the page opened on 2026-12-02. API's standards are paid documents, so the rows cite their titles and editions as API's 2025 Petroleum Measurement catalogue lists them, and quote nothing. The catalogue shows that Chapter 6.1, the LACT chapter usually cited, is superseded by Chapter 6.4A, so this batch cites 6.4A.

Limitation: BLM's rule binds Federal and Indian leases only. It is cited for what a LACT unit is and where it sits, which API MPMS Chapter 6.4A covers for the industry at large; state rules differ in detail.

## What this batch does not do

- It adds no crude gathering process. A later batch adds it and cites this line.
- NGL fractionation and power trading still need their own evidence row.

## Test

`test_b50_lact_boundary.py` was written first and failed on the unchanged files. It checks the register row, the two scope-review rows, BUILD-STATUS, the evidence and source lists, that API is cited by title only, and that the core is unchanged.
