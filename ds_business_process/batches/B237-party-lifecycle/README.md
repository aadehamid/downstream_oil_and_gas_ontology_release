# Customer lifecycle stages

DSBP-DEC-0377 generalizes five definitions in the customer lifecycle scheme. It keeps six stage identifiers and all 19 links to processes. Credit decisions, account servicing and collection can recur. The stages describe the work and its context.

| Stage | Evidence |
| --- | --- |
| Prospect | Ampol 1.1 separates the completed application and requested information from acceptance or decline. Set Up Prospect (DSBP-P-000575) captures applications. Financial statements, banking information and tax identifiers are examples of inputs where the checks require them. |
| Onboarding | Ampol 1.1 and 1.2 separate acceptance from providing a facility. WEX 2.1 says “We may require you to activate a Card prior to use.” WEX 4.1 describes notification of the limit when the account opens. Applicable customer and credit checks remain part of setup. The processes that create or distribute master data support setup where the operating model uses them. |
| Relationship management | WEX 3.1 and 3.4 cover changes in cardholder access. WEX 7.1 to 7.3 cover statement disputes and corrections. Ampol 6.3(c) permits limit review and adjustment. The agreement or policy supplies the review trigger. |
| Payment management | Ampol 6.1 records when payment is received. Clause 5.7 says money received “will be applied in the manner and order determined by Ampol.” WEX 6.8 applies payments to overdue balances before current balances. WEX 6.7 addresses overpayments. Ampol 10.1(a) and WEX 11.5(a) make amounts due at closure or termination. |
| Risk management | Ampol 3.1 to 3.3 state the credit limit and the refusal and consequences that can follow when it is exceeded. Ampol 6.3 separates suspension and termination. WEX 4.3 addresses exposure above a limit. WEX 10.1(a) and 11.6 cover default and suspension. |

Two independent operators supply examples of commercial account practice. The verified original copies are recorded in [B234](../B234-party-offboarding/README.md). Perplexity located the source terms for the lifecycle review. The previously registered [AmpolCard and Bulk Facility terms](https://www.ampol.com.au/business/products-and-services/fuel-cards/ampolcard/terms-and-conditions) have SHA-256 `a1fa89636f28dd0ef64738c757589b5780560debc648ff7927a0a4156dcbae7f`. The [WEX Motorpass Card Terms](https://www.wexinc.com/motorpass/app-terms-conditions/) have SHA-256 `604c0dcc9dab898f5fa188b3b3adeb22ee66c1327c121bbf561b6ed5f29f7199`.

Q112 checks the published wording and a set of separate activity cases. Q111 also replays holds and closure with outstanding amounts. The scenario facts and interpretation rules are fixtures. The released Party graph describes the stages and their process links.
