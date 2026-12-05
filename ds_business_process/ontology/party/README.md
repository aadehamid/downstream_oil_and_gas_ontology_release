# Party module

The Party module describes people and organizations, the dated roles they hold and the agreements, accounts and sites that give those roles context. A party can act as buyer on one account, supplier in another transaction and exchange counterparty under a separate agreement. A transaction association identifies the role involved in that transaction.

The module links customer lifecycle stages to Core processes. Its code lists distinguish party roles, customer classes, site types and other classifications. For example, a loading-authorized party holds permission to load at a terminal. A Ship-To identifies a site. The Shipper role retains the identifier `throughput-holder`.

## Files and checks

| File | Use |
|---|---|
| [party.ttl](party.ttl) | Read definitions, code lists and process links. |
| [party-shapes.ttl](party-shapes.ttl) | Validate dated roles, code lists and related records with Core loaded. |
| [manifest.json](manifest.json) | Find the working dependency and the reference competency queries. |
| [examples.ttl](examples.ttl) | Load five synthetic organizations and a person in a separate test graph. |
| [Party migration batch](../../batches/B32-party-module/README.md) | Trace the sources, predecessor term dispositions and checks. |

Run [question 24a](../../regression/queries/q24a-one-party-many-roles.rq) with both the module and the synthetic examples. The [expected answer](../../regression/answers/q24a-one-party-many-roles.csv) identifies the trader's three role records. [Question 19](../../regression/queries/q19-party-vs-account.rq) checks the distinction between a party and its account.
