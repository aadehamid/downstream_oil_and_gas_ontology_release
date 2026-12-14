# Company-neutral text

Under DSBP-DEC-0427 the published graphs no longer route work to the predecessor's internal tools and teams, or name it in an example. Item 1 of that decision applies here. Item 2, which moves the predecessor's working history out of the graphs, is a later batch. The changes are:

- **Predecessor tools and teams.** Literals that sent work to "KPI Store", the "Candidate KPI Register", the "Enterprise KPI Catalog", the "Enterprise Measurement Catalog" or a "KPI workstream" now say "the organization's KPI governance process". The "Data Governance workstream" is now "enterprise data governance". The change notes, editorial notes and provenance notes lose only these names. `core-literals.json` lists each replacement.
- **Review batches and old codes.** References to the predecessor's review batches leave the scope notes and flows. The rule they name stays. Its old process codes (`CM-...`) become their `DSBP-P-` IDs. The history notes keep both until the later batch moves them.
- **Headers.** The "Generalized from ... KPI Store 1.2" sentence leaves the Core header and the seven module headers that had it. Transport Mode's header no longer mentions the predecessor.
- **Examples.** Core and Market Data examples quote filings without naming the company. The filings stay as cited sources. Party's scope notes on credit terms, account agreements and transaction kinds no longer name a supplier.
- **V5.** `registers/company-terms-added.csv` adds the predecessor's tools and teams as `system` terms, so they fail anywhere. It reclassifies MPC, MPLX, Marathon and Marathon Petroleum as `predecessor`: a cited source's record may name them, an example may not. These terms apply from release 1.0.1. `dsbp_checks.REGISTERS` names the files in force for each release line. A test that replays a build made for 1.0.0 passes `register="1.0.0"` to `company_neutral`, or `--company-terms-register 1.0.0` on the command line.

The Core build is `build_candidate.py`, after B268. Each module's edit is its `*-reviewed-edits.patch`. `replay_structural_annotations.py` replays the patches for KPI, Lane, Organization, Party, System and Value Stream. The test applies the Market Data and Transport Mode patches to their B268 files.

System still gives two vendor products as labelled examples. Removing them changes question 69, its answer and the System shapes, so it is a separate change.
