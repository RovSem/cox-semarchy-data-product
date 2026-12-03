# Contact360 — Specification (Module B)

Cox Automotive Phase 1 master data product: **dealer contacts mastered across CPQ, Salesforce and Data 360, plus the CPQ contracts that name a contact as signer.**
Source of truth: `resources/cox-requirements-pack.md` (R1–R10). Generator: `src/generator/generate-Contact360.py`.
Data product: `src/Contact360/` (SEML 2.0, built with `sem-design` 2.3.0). Sample data is synthetic.

**Overall status: Validated (gate closed 2026-12-02).** Zero lines remain *AI suggestion*. The remaining *Open* lines (O1–O4) have no model impact and were accepted to proceed.

Tags: **Confirmed** = stated in the requirements pack or the build brief · **AI suggestion** = proposed by the build, pending validation · **Open** = needs an answer from Cox; the model does not depend on it, or carries a neutral default.

## 0. Structuring decisions

| # | Requirement / decision | Status | How the model handles it |
|---|---|---|---|
| 0.1 | Product name Contact360; header and app title "Cox Automotive \| Contact360" | Confirmed (brief) | Application title, text-only logo and cover. No Cox logo is drawn |
| 0.2 | Design language: English; Cox vocabulary (dealer, dealership, dealer contact, CPQ quote/contract) | Confirmed (brief) | `design_language = en`; labels such as *Dealer contact*, *Dealership* and *CPQ contract number* |
| 0.3 | One data product for Contact and Contract | Confirmed (§2) | Single data product `Contact360` |
| 0.4 | Golden contact ID is a platform-generated sequence; every source key is kept as an attribute and in the lineage | Confirmed at gate (Q1) | `ContactID` sequence; `CpqContactId`, `SalesforceContactId`, `Data360IndividualId` |

## 1. Business need

| # | Requirement | Status | How the model handles it |
|---|---|---|---|
| 1.1 | Confirm that the CPQ, Salesforce and Data 360 records of one dealer contact are one person (R1) | Confirmed (§1) | Contact is FUZZY_MATCHED across three publishers |
| 1.2 | Stop the wrong or a duplicate contact from ending up on a contract (R2) | Confirmed (§1) | Contract → golden signer; signer checks (§5) |
| 1.3 | Reps search before creating a contact in Salesforce (R5) | Confirmed (§1) | §6.3 |
| 1.4 | Cox AI tools get governed access to mastered contacts (R3) | Confirmed (§1, §7) | Every entity, attribute and LOV carries a description with *AI agent instructions*; read-only `AIAgentReader` role (Q9) |

## 2. Sources and publishers

| # | Requirement | Status | How the model handles it |
|---|---|---|---|
| 2.1 | Contact sources: CPQ (CPQ contact ID), Salesforce (18-character contact ID), Data 360 (unified individual ID) | Confirmed (§3) | Publishers `CPQ`, `SALESFORCE`, `DATA360` |
| 2.2 | Contract source: CPQ; one signer per contract by CPQ contact ID; representative data only | Confirmed (§3) | Contract loaded from CPQ; signer resolved by CPQ source key |
| 2.3 | D&B company file is a reference for the later Customer phase, not a Phase 1 source or integration (R10) | Confirmed (§3, §8) | Not modeled, not loaded |
| 2.4 | Dealer account appears on each contact as source attributes only; dealer mastering is a later phase on the same platform (R9) | Confirmed (§2) | `DealerAccountName`, `CpqAccountId`, `SalesforceAccountId`, City, State on Contact. A later Dealer entity can be added with a Contact → Dealer reference, without a rebuild |

## 3. Contact — matching

| # | Requirement | Status | How the model handles it |
|---|---|---|---|
| 3.1 | Deduplicate across the three sources and inside one source | Confirmed (§4) | One matcher over all source records, whatever the publisher |
| 3.2 | Match on email first, case-insensitively | Confirmed (§4) | `EmailNorm` = lower-cased, trimmed email; rule `SameEmail` |
| 3.3 | Same email merges automatically (score 95, above the exclusive threshold of 90). The rule and the score are recorded in the lineage | Confirmed at gate (Q2) | `SameEmail`, score 95 |
| 3.4 | Where emails differ: phone (any format) together with name and dealer account | Confirmed (§4) | `PhoneNorm` (10 digits from any format, leading 1 dropped), `DealerAccountNorm` (LLC, Co, Group… removed) |
| 3.5 | Same phone, name and dealer is suggested for steward review (score 80), never merged automatically, except for the CPQ re-creation case in 3.11 | Confirmed at gate (Q3), narrowed by 3.11 | `SamePhoneNameDealer`, score 80 |
| 3.6 | Short forms (Bob / Robert) and small email typos are likely the same person, but a person confirms before they merge | Confirmed (§4) | Short forms resolved in `FirstNameStd`; `SimilarEmailSameName` (email similarity ≥ 90 %, same last name and dealer, score 85). Both below the threshold, so they become suggestions |
| 3.7 | Short-form list: about 40 common US first names (Bob, Bill, Mike, Jim, Liz…), held in the generator | Confirmed at gate (Q4) | `NICKNAMES` in the generator → `FirstNameStd` enricher |
| 3.8 | Same name at different dealerships never merges automatically | Confirmed (§4) | Every non-email rule requires the same or a very similar dealer; no rule is name-only |
| 3.9 | Family members at one dealership sharing its main line (Sr. / Jr.) never merge automatically | Confirmed (§4) | Phone-based matching is review-only (3.5); the steward rejects the suggestion |
| 3.10 | Scale: contacts per source and daily creation volume | Open (§4) — kept open, accepted to proceed (O1) | No effect on the model; every rule has binning, so matching stays sized for volume |
| 3.11 | A CPQ re-creation merges automatically: two **CPQ** records with the same first and last name (exact, no short forms), the same CPQ dealer account, the same phone and the same role (abbreviations resolved: GM = General Manager). The rule is recorded in the lineage. Different roles (Sr. / Jr.), short forms (Bob / Robert) and email typos stay in review | Confirmed (data steward, issue #2) | `CpqRecreation`, score 95. CPQ-only, exact first name, `CpqAccountId` equal, `PhoneNorm` equal, role compared in the rule with `ROLE_ABBREVIATIONS` from the generator. No new attribute, so the upgrade adds no column and reloads nothing |

## 4. Contact — golden record

| # | Requirement | Status | How the model handles it |
|---|---|---|---|
| 4.1 | Keep every source key on the golden contact | Confirmed (§4) | One attribute per source key, plus *Contributing sources* and *Source records* tabs listing every merged key |
| 4.2 | When two CPQ duplicates merge, the oldest (lowest) CPQ key survives on the golden contact; the other stays in the lineage | Confirmed at gate (Q7) | Survivorship rule `CpqContactIdRanked` |
| 4.3 | A contact that any source marks as having left the company is inactive on the golden contact, even if another source still shows it active | Confirmed (§4) | Status derived from the source text (`Inactive - Left Company` → INACTIVE); survivorship rule *Inactive in any source wins* |
| 4.4 | The pack adds "assumption: Salesforce is the most reliable source for contact status". Implemented: inactive from any source wins, and Salesforce is not given priority over it | Confirmed at gate (Q5) | As 4.3 |
| 4.5 | Other values: Salesforce wins, then CPQ, then Data 360; an empty value never wins over a filled one for title, phone, mobile, city, state, account IDs and source keys; most recent engagement and most recent change survive | Confirmed at gate (Q6) | Default rule plus fill-the-gap and ranking rules |

## 5. Contract

| # | Requirement | Status | How the model handles it |
|---|---|---|---|
| 5.1 | Each CPQ contract resolves its signer to the golden contact, not to the duplicate the rep picked | Confirmed (§4) | Reference Contract → Contact (*Signer*), loaded by CPQ source key and resolved to the golden contact; the picked key stays in `SignerCpqContactId` |
| 5.2 | Contract is a single-source basic entity keyed by CPQ contract number; status LOV = the three values in the sample (Draft, Pending signature, Active); type LOV = New, Renewal, Add-on | Confirmed at gate (Q8) | BASIC entity `Contract`, LOVs `ContractStatus`, `ContractType` |
| 5.3 | Flag contracts whose signer is a duplicate or an inactive contact, before signature (R2) | Confirmed (§4) | Signer check: *Inactive signer* (red), *Duplicate signer key* (amber, when the picked CPQ key differs from the golden contact's surviving key), *No signer* (red). Queue *Open contracts with a signer issue* for Draft and Pending-signature contracts |
| 5.4 | A signer whose duplicate is still waiting for review shows that state on the contact page, not on the contract. The platform does not expose a contact's pending-review state through a reference (build-validated). The contract turns amber as soon as the steward approves the merge | Confirmed at gate (Q8) | As 5.3 |

## 6. Governance

| # | Requirement | Status | How the model handles it |
|---|---|---|---|
| 6.1 | A steward approves or rejects suggested matches before they become golden records; nothing merges silently (R4) | Confirmed (§5) | Review rules score below the threshold and become suggestions. *Steward review → Match & merge review* has a colored *Review state* column; Review and Merge or Split actions |
| 6.2 | Edits to a golden contact also go through steward approval (any data steward, four eyes), then are published | Confirmed at gate (Q10) | Workflow `ValidationContact` |
| 6.3 | Search before create by name, email, phone or dealer account (R5) | Confirmed (§5) | Global search is the app's landing page, labeled "Search before you create", over every searchable attribute, including `PhoneNorm` (digits only) |
| 6.4 | How Salesforce calls that search (no native connector assumed) | Open (§5) — kept open; reps use the Contact360 app for now (O2) | Not part of the model. The golden contacts are exposed through the platform's REST API and the data product's MCP server |
| 6.5 | Every golden contact carries its source keys and a full audit trail: which source, when, and which rule matched it | Confirmed (§5) | Golden and master history; lineage tabs (contributing sources, source records, source history, change history); match rule and score per merge |
| 6.6 | Roles: Contact360 Data Steward (write, approves matches), Dealer Sales Rep (read and search), AI Agent (read-only, MCP), plus the built-in admin and integration roles | Confirmed at gate (Q9) | Grants generated; `DealerSalesRep` and `AIAgentReader` must exist on the platform before deployment (`src/assets/platform-roles/`). `DataSteward` already exists on the tenant |

## 7. Change management (R7, R8)

| # | Requirement | Status | How the model handles it |
|---|---|---|---|
| 7.1 | New sources and new rules can be added after go-live without a rebuild; a change goes from request to production quickly and safely | Confirmed (§6) | — |
| 7.2 | Approach: every change is made in the generator (new publisher + loader mapping, new attribute, new match rule) and versioned in Git. It is rebuilt and validated (`sem-design build`), reviewed in a pull request, then upgrade-deployed onto the same data location. Data is preserved, with no reload. A corrected merge is a steward action (merge or split) that needs no deployment | Confirmed at gate (Q11) | Generator-driven model; *Merge or Split* steward action |
| 7.3 | CI/CD pipeline that runs the build and promotes between environments | Open (§6) — kept open, accepted to proceed (O3) | Outside the model. The build command and the upgrade deploy are scriptable |

## 8. Infrastructure

| # | Requirement | Status | How the model handles it |
|---|---|---|---|
| 8.1 | Mastered in Semarchy Data Platform SaaS on AWS (R6) | Confirmed (§7) | This build deploys to the Semarchy presales SaaS tenant, datasource 19 (brief) |
| 8.2 | Mastered contacts published to Snowflake; mechanism needs confirmation; no mastering inside Snowflake | Open (§7) — kept open, accepted to proceed (O4) | Not part of the model; golden data is reachable through the REST/query APIs |
| 8.3 | Cox AI tools read mastered contacts through the data product's MCP server (R3) | Confirmed (§7) | Platform capability; descriptions and the `AIAgentReader` role prepare it |
| 8.4 | Write-back to Salesforce or CPQ, and rollback-coverage specifics | Confirmed out of Phase 1 at gate (O5) | Not modeled. Consumers find their own record through the source keys on the golden contact |

## 9. User experience

| # | Requirement | Status | How the model handles it |
|---|---|---|---|
| 9.1 | Cox-branded header "Cox Automotive \| Contact360", Cox blues (#0072CE primary, #0B2341 header, #00AEEF accent) on white | Confirmed (brief) | Title bar #0B2341; primary Material blue 700; accent Material light blue 500 (the theme takes Material colors only); edit-mode title bar #0072CE; icon family on Cox blues |
| 9.2 | Navigation: Dealer contacts, Contracts, Steward review | Confirmed (brief) | Drawer: Search · My tasks │ Contact360: *Dealer contacts*, *Contracts*, *Contract signer checks*, *Dealer contact quality* │ *Steward review*: Match & merge review, Records in error │ Administration |
| 9.3 | Readable record pages | Confirmed (brief) | *At a glance* profile card on the dealer contact (status, systems the contact is known in, signed-contract count). *Signer check* banner on the contract. Sectioned forms on a 3-column grid; *Signed contracts* tab on the contact |
| 9.4 | Status-colored indicators for match/merge review states | Confirmed (brief) | *Review state*: Pending review (amber), Suspect – confirm (red), Merged (green), Single source (Cox blue). Match rules color-coded green (auto) and amber or orange (review). Contact status colored green/grey; contract cards and rows colored by signer check |

## 10. Data model summary

| Entity | Type | Key | Purpose |
|---|---|---|---|
| Contact (*Dealer contact*) | Fuzzy-matched | ContactID (sequence) | Golden dealer contact with every source key |
| Contract | Basic | ContractNumber | CPQ contract → golden signer |

Reference: Contract → Contact (*Signer* / *Signed contracts*). LOVs: Contact status, Contract status, Contract type. Certification order: Contact, Contract.

## 11. Sample data walk-through (synthetic, `resources/`)

28 contact source records (10 CPQ, 11 Salesforce, 7 Data 360) and 7 contracts. Expected after load: **15 golden contacts and 3 suggested merges**:
- Auto-merged on email: Dana Whitfield (3 sources), Bob Kessler (CPQ + Data 360), Robert Kessler (Salesforce + Data 360), Maria Gonzalez at Palmetto (3), Maria Gonzalez at Redstone (2), Tasha Morrison (2, **inactive**: Salesforce says *Left Company*), Luis Ortega (3), Grant Holloway (2), Priya Raman (2).
- Auto-merged as a CPQ re-creation (`CpqRecreation`): Dana Whitfield's `CPQ-C-104981` joins her golden contact (same name, CPQ dealer account `CPQ-A-2201`, phone, and role GM = General Manager). `CPQ-C-104882` survives as the CPQ key.
- To approve: Bob ↔ Robert Kessler (short form + same phone); Kevin OBrien ↔ O'Brien (email domain typo).
- To reject: James Carter (CPQ) ↔ James Carter Jr. (Salesforce): same name and the dealership's line, different people.
- Never suggested: the two Maria Gonzalez at different dealerships.
- After the steward's decisions: 13 golden contacts. Contract `CQ-2026-08812` (pending signature) is flagged **inactive signer**. `CQ-2026-08817` is flagged **duplicate signer key** once Dana's duplicate is merged.

## 12. Build evidence

- `sem-design data-product build --instance-url <tenant>` (CLI 2.3.0): **Build successful**. A deliberately broken SemQL copy fails the same build, so it is validating expressions
- `check-xrefs.js`: 403 qualified names, 0 missing references
- Language check: no mixed-language labels

## 13. Decision log

| Date | Item | Decision |
|---|---|---|
| 2026-12-02 | Build | Generated and built green with every recommended default |
| 2026-12-02 | Q1–Q11 | All AI suggestions accepted at the recommended default, item by item (no model change) |
| 2026-12-02 | O1–O5 | O1 volume, O2 Salesforce search call (reps use the app for now), O3 CI/CD and O4 Snowflake publishing kept open and accepted to proceed; O5 write-back and rollback confirmed out of Phase 1 |
| 2026-12-02 | Deploy | Device-flow login. Roles `DealerSalesRep` and `AIAgentReader` created (`DataSteward` already existed, unchanged). Image library `Contact360` imported. New data location `Contact360` on `datasource19`: `DL_READY`, deployed 22:20:10 UTC. The `/dpc` deployment URL returned 404 on this tenant (nothing written); the deploy went through the CLI default route. App: https://semarchy-presales-sandbox.eu.semarchy.net/dm/mdm-app/Contact360/Contact360 |
| 2026-12-02 | Sample data | `src/data/load-sample-data.py` loaded resources/*.csv (load 10349, batch 4761 DONE): 28 contact source records → 16 golden contacts, 0 errors; 7 contracts, 0 errors. 8 golden contacts carry a suggested merge = the 4 expected pairs (Dana Whitfield 1↔2, Kessler 3↔4, O'Brien 7↔8, Carter 11↔12). Tasha Morrison golden is INACTIVE; every contract signer resolved to a golden contact |
| 2026-12-03 | Issue #2 | Data steward asked that CPQ re-creations merge automatically. Rule `CpqRecreation` added (score 95, CPQ-only, exact name + CPQ dealer account + phone + role). Matcher change only: no new attribute, no reload. `sem-design data-product build`: **Build successful**. On the sample data only Dana Whitfield `CPQ-C-104882` ↔ `CPQ-C-104981` qualifies; Carter / Carter Jr., Bob / Robert Kessler and Kevin O'Brien stay in review. The Dana pair already waiting in review needs the steward to approve it once, or the record to be matched again; new re-creations merge on arrival |
| 2026-12-03 | Deploy (issue #2) | Device-flow login. `main` at `5c92212` (PR #3) upgrade-deployed onto data location `Contact360` on `datasource19` through the CLI default route: **Build successful**, **Deployment successful**. Data kept, no reload. Next: the steward approves the pending Dana Whitfield pair (`CPQ-C-104882` ↔ `CPQ-C-104981`) once in Match & merge review |
