# Application kind in the deployment inventory

DSBP-DEC-0382 defines Application as an operational software system that supports a specific business or technical function. Those qualifiers are local choices for this deployment inventory. A deployed database, dashboard or integration service can be an Application if the inventory records it as a system. Use Office tool where a deployment serves general-purpose productivity or workplace communications. Record a spreadsheet file, dataset or interface specification as an artifact. The deployment record establishes the purpose and classification.

NIST describes a software program hosted by an information system. WaTech's guidelines describe application inventory examples, including cloud-hosted software, platforms and components. WaTech records its office suite within its application inventory under its own policy. The two-kind distinction in this project follows DSBP-DEC-0310. The 2023 WaTech edition cites a June 2026 sunset review date. It serves here as a dated example. [NIST Application glossary](https://csrc.nist.gov/glossary/term/application) · [WaTech MGMT-01-01-G v7.1, guidelines 3–6](https://watech.wa.gov/sites/default/files/2024-02/Standard%20Application%20Guidelines%20Update%202023.pdf)

The Open Group's N221 reference cards distinguish the application component, application interface and data object. They provide a modeling comparison. Value Stream owns the bibliography for N221. The Application value has no asserted mapping to ArchiMate. I checked the sources after reviewing the inventory distinction with Perplexity. [The Open Group, N221, PDF p. 8](https://www.opengroup.org/sites/default/files/docs/downloads/n221p.pdf)

| Publisher capture | SHA-256 |
| --- | --- |
| NIST Application glossary HTML | `b93f4134adb6f332bf6567a2be70a10a56fdd6c94e05772e9a766f003617ca27` |
| WaTech application guidelines PDF | `3c856fb3c8b6e1f1ea6537f79a738bd95c3649477dcddd3af0b7b75074fe7335` |
| The Open Group N221 reference cards PDF | `0dab858eda810c6bb67926e044951f540ec683dd5c35fbfd849ccffa0ef836df` |

Q117 expects zero deployed kind assignments in the reference graph. Its control adds a hosted workflow system, an integration service and an office suite, each with one assignment. The companion workbook has no system kind. The batch test also verifies that the existing shape rejects a second kind on a system.
