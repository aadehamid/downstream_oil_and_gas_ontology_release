# Continuous operating mode

DSBP-DEC-0380 clarifies Operating Mode, the scheme that answers the operation and initiation part of Q6. Continuous applies to work that continues between individual activities within its operating scope. Periodic and Event-driven describe runs that start on a repeating schedule or a defined event. Repetition alone supplies no evidence that work continues between runs.

Use the process scope note to record the scheduled or triggered activities within an ongoing process. Use cadence for a periodically run process with a specified frequency. Record any duty to operate uninterrupted or cover specified hours as a separate requirement.

The two reviews under DSBP-DEC-0104 supported updating the scheme while preserving its three identifiers and the one-mode rule. The second review asked for wording that distinguishes ongoing work from a responsibility that merely stays assigned. The model still records its 91 previous Continuous assignments. The 17 [provisional assignments](provisional-assignments.csv) require confirmation of the work or trigger. They do not serve as confirmed examples.

The formula and timing of performance reporting remain open for DSBP-P-000127 and DSBP-P-000223. Replace the inherited editorial claims about recorded cadence in the batch that confirms those assignments.

## Evidence

NIST SP 800-137 uses continuous monitoring for work that collects data at discrete intervals. Its footnote describes a minimum frequency sufficient for risk decisions in that context. NIST SP 800-37 Revision 2 describes ongoing authorization that uses both time-driven and event-driven decisions. These are examples for interpreting the scheme. [NIST SP 800-137, printed p. 1, footnote 2](https://nvlpubs.nist.gov/nistpubs/Legacy/SP/nistspecialpublication800-137.pdf) · [NIST SP 800-37 Revision 2, Appendix F, printed pp. 139 and 153](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-37r2.pdf)

NIST SP 800-160 Volume 1 Revision 1 requires uninterrupted protection when the protection applies. The physical definition of a continuous unit operation in 40 CFR §63.1423 concerns continuous inputs and outputs in polyether polyol production. Both illustrate claims that require separate evidence. [NIST SP 800-160, Appendix E.8](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-160v1r1.pdf) · [40 CFR §63.1423, 2025 annual edition](https://www.govinfo.gov/content/pkg/CFR-2025-title40-vol13/xhtml/CFR-2025-title40-vol13-sec63-1423.html)

HPCL describes real-time tracking of fuel trucks. Viva Energy describes dispatch and delivery notifications and intervention when replanning is necessary. This supports monitoring during delivery operations. The evidence establishes no common KPI reporting interval. The second review found the definition of Monitor Secondary Distribution Performance compatible with standing monitoring. It remains in the provisional list for assignment review. [HPCL, Vehicle Tracking System](https://www.hindustanpetroleum.com/pages/Systemic-Improvements-SOD) · [Viva Energy, Paperless on-time delivery](https://www.vivaenergy.com.au/blog/innovation/new-technology-bringing-efficiency-to-supply)

IPLOM describes hourly yield reconciliation, KPI availability and aggregation at the end of a running plan. Joly reports a monthly plan-versus-actual production comparison and daily planning-model checks. The reviewed passages do not establish when a run to measure adherence to the issued production schedule starts. That assignment remains provisional. [IPLOM, PDF pp. 12, 20 and 22](https://cdn.osisoft.com/corp/en/media/presentations/uc/uc2003/255.pdf) · [Joly, Role of in-house technology development as a competitive differential](https://www.scielo.br/j/bjce/a/GMRKZJGQ5HPqWRPfwKxnWTq/?format=html&lang=en)

I checked the original sources after comparing the definitions and operator examples with Perplexity. The NIST SP 800-137 capture has SHA-256 `2d1c0bf459f5e1bfd41ceb5eac83bf62e4c34bf08e2e7088b37cb73a11442b98`.

[Q115](../../regression/queries/q115-operating-mode-boundaries.rq) checks the scope of all three modes and cadence. The batch test checks that the reference edit preserves every process assignment, including the 17 provisional cases.
