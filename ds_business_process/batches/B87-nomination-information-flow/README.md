# Pipeline nomination and scheduling information flows

DSBP-DEC-0209 distinguishes three records exchanged between a shipper and a pipeline carrier. The shipper submits a nomination to request transportation. The carrier uses nominations to schedule movements and communicates the schedule. An allocation or confirmation communicates capacity when the applicable rules provide for it. It can be issued separately from the schedule.

The shipper-side flows are on Plan & Execute Nominations (DSBP-P-000105). The corresponding carrier-side flows are on Schedule Pipeline Shipments (DSBP-P-000692), under Pipeline Transportation Services. The Core scope notes describe whose record each flow carries. Schedule Pipeline Shipments uses the applicable nomination and scheduling period.

The sources document the roles in distinct systems and jurisdictions. The Department of Energy describes refined-product pipeline operations. Colonial's manual describes its refined-product pipeline service. The two Texas tariff filings apply to the named carriers and their crude-pipeline services under the tariffs' stated conditions. The evidence supports the distinction between the records. Each carrier's schedule horizon, allocation procedure and confirmation requirements remain governed by its own terms. [Opened source passages](passages.csv) · [Source records](sources.csv)

The batch builder applies the recorded deletions and additions to the preceding Core graph. Its replay writes the current Core Turtle byte for byte. It checks the input before writing and rejects an already updated graph. The replay also checks that the earlier California fuel-program source has identical metadata before and after the change.
