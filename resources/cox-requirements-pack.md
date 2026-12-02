# Cox Automotive — Phase 1 Requirements: Contact Mastering

Source: Cox re-engagement brief and requirements traceability R1–R10 (Dec 2026), lessons learned from the 2026 evaluation. Assumptions marked. The sample data in this folder is synthetic, shaped like Cox's CPQ, Salesforce and Data 360 contacts; it is not Cox data.

## 1. Business need
The same dealer contact lives in CPQ, Salesforce and Data 360, under a different key in each. Nothing confirms that the three records are one person, so duplicates and near-matches build up, and the wrong or a duplicate contact ends up on a contract (R1, R2). Reps create new contacts in Salesforce without first checking whether the person already exists (R5). Cox wants a first version of the contact model built quickly with AI assistance, and its AI tools need governed access to the mastered contacts (R3).

## 2. Scope
Contact, mastered across CPQ, Salesforce and Data 360, plus the CPQ contracts that name a contact as signer, so it is always clear which person is on which contract. *(Confirmed: R1, R2.)* The dealer account appears on each contact as source attributes only. Customer (dealer account) mastering is a later phase; the Phase 1 model must carry forward to it on the same platform, without a rebuild or lift-and-shift *(R9)* — not in scope for Phase 1.

## 3. Sources
| Entity | Source systems | Note |
|---|---|---|
| Contact | CPQ, Salesforce, Data 360 | Same contact population, a different key in each system (CPQ contact ID, Salesforce 18-character contact ID, Data 360 unified individual ID) |
| Contract | CPQ | Each contract names one signer by CPQ contact ID; Phase 1 contract data is representative only |
| D&B company file (`cox-dnb-companies.csv`) | Dun & Bradstreet extract | Provided as a reference file for the later Customer phase. Enrichment is undecided *(R10)* — not a Phase 1 source, not an integration |

## 4. Entity requirements

### Contact
- Deduplicate across CPQ, Salesforce and Data 360 — the same person carries a different key in each source, and duplicates also exist inside a single source (a rep re-created a contact that already existed)
- Match on email first, compared case-insensitively. Where emails differ, consider phone (in any format) together with name and dealer account
- Nicknames and short forms (Bob / Robert) and small email typos are likely the same person, but a person confirms them before they merge
- Two people with the same name at different dealerships are different people and must never merge automatically. The same applies to family members at the same dealership who share the dealership's main phone line (e.g. Sr. / Jr.)
- Keep every source key on the golden contact, so any system can find its own record from the golden one
- A contact that any source marks as having left the company must show as inactive on the golden contact, even if another source still shows the contact as active *(assumption: Salesforce is the most reliable source for contact status)*
- Scale: number of contacts per source and daily creation volume — *needs confirmation*

### Contract
- Each CPQ contract resolves its signer to the golden contact, not to whichever duplicate the rep picked in CPQ
- Flag contracts whose signer is a duplicate or an inactive contact, before signature *(R2)*

## 5. Governance requirements
- A steward reviews and approves or rejects suggested matches before they become golden records — nothing merges silently *(R4)*
- Every golden contact carries its source keys and a full audit trail (which source, when, which rule matched it)
- Search before create: a rep can find an existing golden contact by name, email, phone or dealer account before creating a new one in Salesforce *(R5)*. How Salesforce calls that search is an implementation decision — *needs confirmation* (no native Salesforce connector is assumed)

## 6. Change requirements
Connecting sources usually happens once in implementation, while changes keep arriving after go-live: a new attribute, a new match rule, a corrected merge. Cox needs to see that a single change can go from request to production quickly and safely, without breaking the Phase 1 model:
- Every change is versioned in Git, reviewed, tested through CI/CD and promoted *(R7)*
- Observe and improve: a steward flags a problem, an engineer fixes the rule in VS Code, the fix is tested and promoted *(R8)*

## 7. Infrastructure requirements
- Contacts are mastered in Semarchy Data Platform SaaS, on AWS *(R6)*
- Mastered contacts are published to Snowflake, where Cox's analytics run. Mastering happens in SDP SaaS, not inside Snowflake. The publishing mechanism is *needs confirmation*
- Cox's AI tools read mastered contacts through the data product's MCP server *(R3)*

## 8. Out of scope for Phase 1
- Customer (dealer account) mastering — later phase *(R9)*
- D&B enrichment as an integration — the D&B file is a reference source only *(R10)*
- Write-back to Salesforce or CPQ — *needs confirmation*
- Rollback coverage specifics — *needs confirmation*
- Any deployment inside Snowflake

## 9. Business questions Phase 1 must answer
- Which golden contact is on each contract, and is that contact still active and unique?
- Before a rep creates a contact, does that person already exist under any key, in any system?
