# Commercial Deal as a Party transaction context

DSBP-DEC-0357 changes the preferred label for the existing `transaction-kind/trade` code to Commercial Deal. The definition still covers a commodity purchase, commodity sale or contracted storage rental. The code identifies the context for a party role on the deal record. Order, Invoice, Payment, and Ticket or Bill of Lading identify the contexts for those related records. [Decision register](../../registers/decision-register.md)

The full viewer already searches literal values. The reference viewer searches alternate labels as well. Both readers can find this code by Trade, its alternate label, and open the Commercial Deal entry. The IRI, notation, scheme and allowed shape value carry forward.

Commercial Deal is the local model's preferred label. Royal Vopak calls its storage arrangement with Shell a “long-term cooperation deal.” Marquard & Bahls distinguishes tank storage logistics from petroleum trading and provides specific instances of bunker fuel storage and rental of tank capacity. Gibson Energy describes storage and terminal services in Infrastructure and commodity purchases and sales in Marketing. These sources establish a distinction between the commercial activities and support the local label choice. [Source records](sources.csv)

Core records storage deal capture under DSBP-P-000257, physical trade capture under DSBP-P-000255, provision of storage services under DSBP-P-000700 and storage billing under DSBP-P-000702. The Party classification leaves those process assignments in place.

| Publisher capture checked on 8 December 2026 | Evidence and limit | SHA-256 |
| --- | --- | --- |
| [Vopak Annual Report 2022](https://www.vopak.com/system/files/Vopak%20Annual%20Report%202022_.pdf) | Page 10 names the storage deal for biofuel feedstocks. Page 17 describes storage of customers' products. Page 111 says the company does not own the products it stores. | `949b8612d1239349f89f7b9574f68a06504acfbfca794fcec5ae2fb2292b6956` |
| [Marquard & Bahls Annual Report 2018](https://www.oiltanking.com/fileadmin/oiltanking-relaunch/downloads/annual-reports/Marquard-Bahls_Annual-Report-2018_EN_web.pdf) | Page 5 lists storage logistics and petroleum trading separately. Page 22 describes a bunker fuel storage contract. Page 28 describes renting out available tank capacity. | `5eee5ea71d59759af9d861e42d09831beadb85fc7e9a35c9993881f1bdd5fc56` |
| [Gibson Energy 2023 Annual Information Form](https://www.gibsonenergy.com/wp-content/uploads/2024/02/Gibson-Energy-2023-Annual-Information-Form-vF.pdf) | Page 23 describes fee-based storage and terminal services. Page 25 describes commodity purchases and sales and the applicable agreements. This comparison describes Gibson's operating model. | `11df844e6a672390a17e02c869ca5e5339ad8154efbce38498089f2faf18c637` |

Perplexity found the three publisher sources. The direct copies confirmed the passages. The stand-in approved the label and definition under DSBP-DEC-0104 subject to the existing IRI being recorded in the validation list and the old label remaining searchable.
