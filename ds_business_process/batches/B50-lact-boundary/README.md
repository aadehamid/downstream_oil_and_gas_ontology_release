# Batch B50: where crude gathering meets the Upstream fence

Status: decided, DSBP-DEC-0130. The batch changes no text of the core, so it has no build script, like batch B18.

## Why

The vision adds crude gathering under Midstream & Logistics (H-10, DSBP-DEC-0043), and the scope review keeps Upstream out (DSBP-DEC-0046). Both left the line between them for an evidence row. The outside industry review of 2026-12-02 asked where that line is. The owner chose the LACT unit on 2026-12-02 ("All as recommended").

## The line

A LACT unit (lease automatic custody transfer) is the metering skid on a lease that hands produced crude to the pipeline or other carrier without anyone attending it. It measures the volume and quality that change hands.

The custody transfer measurement is the event both sides share. Under BLM's rule it is also the measurement on which royalty is owed, so the line splits the work by who does what, not by the measurement itself.

- **Upstream, out of the reference:** the well, treating and storing oil on the lease, operating the lease's measurement point, and the producer's royalty reporting to the regulator.
- **Downstream reference, in:** the gatherer's or first purchaser's side of the custody transfer (taking the oil, the run ticket or LACT meter record), crude gathering (Midstream & Logistics) from there on, and the lease purchase work the core already holds: Manage Lease Contract, Perform Lease Actualization, Settle First Purchaser/Leases and Manage Marketing Interests & Royalty Payments (Supply & Trading). Manage Lease Contract starts before any barrel moves; it is in because it is the buyer's side of the same transfer.
- **No LACT unit:** the line is the same measurement made another way: a lease tank gauged by hand and written on the run ticket (API MPMS Chapter 18.1), or a Coriolis or other approved meter (43 CFR 3174.2). Perform Lease Actualization already reads both run tickets and LACT records, so nothing it covers falls outside the line.
- **Custody, not title:** 43 CFR 3174.1 says the LACT unit is where custody passes. The recommendation the owner answered said it is "where ownership legally changes hands". Our reading, not quoted from a source: title often passes at the same point, but the purchase contract sets when it does (BLM's rule defines the transporter and the purchaser separately), so the reference draws the line on custody. The line the owner approved is unchanged; only the reason is corrected.

## The evidence

`evidence.csv` holds 11 rows. `sources.csv` lists the three eCFR sections, which are new. The other rows cite sources the register already holds: API's 2025 Petroleum Measurement catalogue (`src-api-mpms-001`) and the 10-Ks `paa-10k`, `mplx-10k` and `dkl-10k`, listed by batches B5 and B7.

| Claim | Source | Tier |
|---|---|---|
| The LACT system is the custody transfer of lease oil to the transporting carrier | 43 CFR 3174.1, last amended 2017-01-18 per eCFR's versions API | 1, regulator |
| Oil is measured on the lease; the measurement facilities on which royalty is owed are the gauged tank, the LACT system, the Coriolis measurement system or another approved meter | 43 CFR 3174.2, last amended 2017-01-18 | 1, regulator |
| The transporter moves oil from the measurement point; the purchaser takes ownership | 43 CFR 3170.3, last amended 2017-01-18 | 1, regulator |
| The industry standard for LACT systems, and for lease-tank truck gathering | API MPMS Chapter 6.4A (1st edition, December 2023, which supersedes Chapters 6.1 and 6.7) and Chapter 18.1 (3rd edition, May 2018, reaffirmed September 2023), link and title only | 1, standard |
| Crude gathering is part of a logistics business: Plains' Crude Oil segment, MPLX's Crude Oil and Products Logistics segment, Delek Logistics' Midland Gathering System | Plains All American, MPLX and Delek Logistics 10-Ks for 2025 | 2, three companies |

Each eCFR and 10-K passage is quoted from the page opened on 2026-12-02. API's standards are paid documents, so the rows cite their titles and editions as API's 2025 Petroleum Measurement catalogue lists them, and quote nothing. The catalogue shows that Chapters 6.1 and 6.7, the LACT chapters usually cited, are superseded by Chapter 6.4A, so this batch cites 6.4A.

The line rests on the BLM rule and the two API titles alone. The three 10-Ks support the placement only: Plains and Delek Logistics describe gathering from the wellhead or battery, and none of the three names a LACT unit. Plains is a midstream company, not a refiner; it counts as one of the 3 or more independent companies the evidence rule asks for, as it did for Midstream & Logistics in batch B5. MPLX and Delek Logistics are refiners' logistics companies.

Limitation: BLM's rule binds Federal and Indian leases only. It is cited for what a LACT unit is and where it sits, which API MPMS Chapter 6.4A covers for the industry at large; state rules differ in detail.

## What this batch does not do

- It adds no crude gathering process. A later batch adds it and cites this line. That batch also updates the editorial note on Midstream & Logistics (DSBP-P-000682), which still says the evidence row is to come. DSBP-DEC-0046's row and the B3 and B5 definition reviews say the same; they are records of their date and stay as they are.
- NGL fractionation and power trading still need their own evidence row.

## Test

`test_b50_lact_boundary.py` was written first and failed on the unchanged files. It checks the register row, the two scope-review rows (the Upstream row must name the lease purchase processes that stay in), BUILD-STATUS, the evidence and source lists, that API is cited by title only, and that B50 has no Core build script.
