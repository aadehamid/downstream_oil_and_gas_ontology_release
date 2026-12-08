# KPI mapping rehearsal

This rehearsal checks two draft KPIOnto associations in the KPI mapping table. The verified package carries the table as SSSOM metadata. The publisher's graph stays outside the package. The release check takes the original KPIOnto 2.0.0 Turtle as an operator input and verifies its SHA-256 before checking the two class endpoints. [Publisher release file](https://raw.githubusercontent.com/KDMG/kpionto/1c36644a40123447fb6469b9832865b4b4c2f7ba/kpionto.ttl)

Pass the publisher file as `--kpionto-source` with the release tree and package index when running the packaged V1–V9 checks. A missing file, different digest, different revision, missing endpoint or changed association fails the mapping check. The table is for the rehearsal until the mapping comments and survey treatment have a recorded decision.
