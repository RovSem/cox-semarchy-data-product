#!/usr/bin/env python3
"""Model definition - Contact360 (Cox Automotive Phase 1: dealer contacts mastered across CPQ, Salesforce and
Data 360, plus the CPQ contracts that name a contact as signer).

Source of truth: src/spec/Specification-Contact360.md (built from resources/cox-requirements-pack.md).
Emits src/Contact360 through the vendored emission engine (src/generator/seml_engine.py), then applies the
Cox UI pass (src/generator/modernize-Contact360.json through the vendored sdp-modernize apply.py), so src/
stays 100% generated: change this file, re-run it, rebuild.

Usage:  python3 src/generator/generate-Contact360.py
Build:  sem-design data-product build --data-product-folder src/Contact360
"""
import os, sys, yaml, glob, json, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
SRC_ROOT = os.path.dirname(HERE)                       # <project>/src
sys.path.insert(0, HERE)
import seml_engine as engine

PKG = "Contact360"
SRC = os.path.join(SRC_ROOT, PKG)                      # exactly ONE data product under src/
IMG = f"images://{PKG}"
V = "v1"                                               # image version suffix - bump on every image change

def eqn(e): return f"{PKG}.entities.{e}.{e}"
lov = lambda n: f"{PKG}.list_of_values.{n}"
def AI(desc, instructions):
    """Functional description + the canonical 'AI agent instructions:' section read by MCP/AI consumers."""
    return f"{desc}\n\nAI agent instructions: {instructions}"

PREC = {"LongInteger": 38, "Integer": 10}             # CLI 2.3 pins integer precisions

def A(name, dt, length=None, mand=False, scope=None, is_lov=False, prec=None, scale=None, phys=None, label=None, desc=None):
    a = {"qualifiedName": f"__.{name}", "_type": "AtomicAttribute", "abstractAtomicType": dt,
         "physicalColName": phys or name.upper()[:25], "label": label or name,
         "description": desc or (label or name), "searchable": True, "mandatory": mand}
    if length is not None: a["length"] = length
    prec = prec if prec is not None else PREC.get(dt)
    if prec is not None: a["precision"] = prec
    if scale is not None: a["scale"] = scale
    if mand: a["mandatoryValidationScope"] = scope or "PRE_CONSO"
    if is_lov: a["lovValidationScope"] = "PRE_CONSO"
    return a

def PK(name, dt, mode, phys=None, length=None, label=None, desc=None):
    p = {"qualifiedName": f"__.{name}", "abstractAtomicType": dt, "physicalColName": phys or name.upper()[:25],
         "idGenerationType": mode, "label": label or name, "description": desc or label or name}
    if dt in PREC: p["precision"] = PREC[dt]
    if length is not None: p["length"] = length
    return p

def LOV(name, label, length, values, desc=None):
    return {"qualifiedName": lov(name), "label": label, "length": length, "description": desc or label,
            "lovValues": [{"code": c, "label": l, "description": d} for c, l, d in values]}

def E(name, label, plural, icon, desc, entityType, pk, atoms, enrichers=None, validations=None,
      hist=False, survivorship=None):
    for a in atoms: a["qualifiedName"] = f"{eqn(name)}.{a['qualifiedName'].split('.')[-1]}"
    pk["qualifiedName"] = f"{eqn(name)}.{pk['qualifiedName'].split('.')[-1]}"
    e = {"qualifiedName": eqn(name), "label": label, "pluralLabel": plural, "iconUrl": icon,
         "description": desc, "documentation": desc, "entityType": entityType,
         "physicalTableName": name.upper()[:25], "historizeGolden": hist, "historizeMaster": hist,
         "enableDelete": True, "pkAttributes": [pk], "atomicAttributes": atoms,
         "enrichers": enrichers or [], "validations": validations or []}
    if survivorship: e["survivorship"] = survivorship
    return e

def R(name, fromE, toE, fromRole, toRole, toPhys, label, desc=None, fromPlural=None, toRoleLabel=None, fromRoleLabel=None):
    return {"qualifiedName": f"{PKG}.references.{name}", "fromEntity": eqn(fromE), "toEntity": eqn(toE),
            "fromRoleName": fromRole, "fromRoleLabel": fromRoleLabel or fromRole,
            "fromRolePluralLabel": fromPlural or fromRole + "s",
            "toRoleName": toRole, "toRoleLabel": toRoleLabel or toRole, "toRolePhysicalName": toPhys,
            "physicalName": name.upper()[:25], "deletePropagation": "RESTRICT",
            "validationScope": "PRE_CONSO", "oneToMany": True, "label": label, "description": desc or label}

SOURCES = ["SALESFORCE", "CPQ", "DATA360"]           # survivorship ranking (gate Q6)

def FILL_GAPS(attrs, publishers=SOURCES, preferred="Salesforce"):
    """One rule per attribute: skip-nulls is only allowed on single-attribute rules (CLI 2.3)."""
    return [{"_name": f"{a}FillGap", "strategy": "PREFERRED_PUBLISHER", "label": f"{a} - fill the gap",
             "description": f"{preferred} wins, but an empty value never wins over a filled one.",
             "attributes": [a], "skipNulls": True, "override": "UNTIL_NEXT_USER_CHANGE",
             "publishers": publishers} for a in attrs]

def RANKED(attr, order_by, label, desc):
    return {"_name": f"{attr}Ranked", "strategy": "CUSTOM_RANKING", "label": label, "description": desc,
            "attributes": [attr], "orderBy": order_by, "skipNulls": True, "override": "UNTIL_NEXT_USER_CHANGE"}

def SIM(attr, t): return f"SEM_EDIT_DISTANCE_SIMILARITY(Record1.{attr}, Record2.{attr}) >= {t}"

# SemQL fragments ------------------------------------------------------------------------------
def _trim_upper(x): return f"UPPER(RTRIM(LTRIM({x})))"

def _digits(x):
    s = x
    for ch in ("(", ")", "-", ".", " ", "+", "/"):
        s = f"REPLACE({s}, '{ch}', '')"
    return s
_PH = _digits("Phone")
PHONE_NORM = f"CASE WHEN LENGTH({_PH}) = 11 AND SUBSTR({_PH}, 1, 1) = '1' THEN SUBSTR({_PH}, 2, 10) ELSE {_PH} END"

# Common US short forms -> formal first name (gate Q4). Used only by review rules: never merges on its own.
NICKNAMES = {
    "ROBERT": ["BOB", "BOBBY", "ROB", "ROBBIE", "BERT"], "WILLIAM": ["BILL", "BILLY", "WILL", "WILLIE", "LIAM"],
    "JAMES": ["JIM", "JIMMY", "JAMIE"], "MICHAEL": ["MIKE", "MICKEY", "MIKEY"], "RICHARD": ["RICK", "RICKY", "RICH", "DICK"],
    "THOMAS": ["TOM", "TOMMY"], "DAVID": ["DAVE", "DAVEY"], "JOSEPH": ["JOE", "JOEY"], "CHRISTOPHER": ["CHRIS"],
    "DANIEL": ["DAN", "DANNY"], "MATTHEW": ["MATT"], "ANTHONY": ["TONY"], "STEVEN": ["STEVE", "STEPHEN"],
    "EDWARD": ["ED", "EDDIE", "TED"], "GREGORY": ["GREG"], "JEFFREY": ["JEFF"], "KENNETH": ["KEN", "KENNY"],
    "PATRICK": ["PAT"], "NICHOLAS": ["NICK"], "ALEXANDER": ["ALEX"], "BENJAMIN": ["BEN"], "SAMUEL": ["SAM"],
    "TIMOTHY": ["TIM"], "ANDREW": ["ANDY", "DREW"], "CHARLES": ["CHUCK", "CHARLIE"], "LAWRENCE": ["LARRY"],
    "GERALD": ["JERRY"], "DOUGLAS": ["DOUG"], "RONALD": ["RON"], "DONALD": ["DON"],
    "ELIZABETH": ["LIZ", "BETH", "BETSY", "LIZZIE"], "KATHERINE": ["KATE", "KATIE", "KATHY", "KAT"],
    "JENNIFER": ["JEN", "JENNY"], "MARGARET": ["MAGGIE", "PEGGY", "MEG"], "PATRICIA": ["PATTY", "TRISH"],
    "SUSAN": ["SUE", "SUZY"], "REBECCA": ["BECKY"], "DEBORAH": ["DEB", "DEBBIE"], "VICTORIA": ["VICKY", "TORI"],
}
_FN = _trim_upper("FirstName")
FIRST_NAME_STD = ("CASE " + " ".join(
    f"WHEN {_FN} IN ({', '.join(repr(n) for n in shorts)}) THEN '{formal}'" for formal, shorts in NICKNAMES.items())
    + f" ELSE {_FN} END").replace('"', "'")
LAST_NAME_STD = f"REPLACE(REPLACE(REPLACE(REPLACE({_trim_upper('LastName')}, '''', ''), '-', ''), ' ', ''), '.', '')"

def _strip_suffixes(expr):
    s = f"(' ' || UPPER(REPLACE(REPLACE(REPLACE({expr}, '.', ''), ',', ''), '&', ' AND ')) || ' ')"
    for suf in (" INCORPORATED ", " INC ", " LLC ", " LTD ", " CORPORATION ", " CORP ", " COMPANY ", " CO ",
                " GROUP ", " AUTO GROUP "):
        s = f"REPLACE({s}, '{suf}', ' ')"
    return f"RTRIM(LTRIM({s}))"
DEALER_NORM = _strip_suffixes("DealerAccountName")
STATUS_FROM_SOURCE = ("CASE WHEN UPPER(SourceStatus) LIKE 'INACTIVE%' OR UPPER(SourceStatus) LIKE '%LEFT%' "
                      "THEN 'INACTIVE' WHEN UPPER(SourceStatus) LIKE 'ACTIVE%' THEN 'ACTIVE' ELSE ContactStatus END")

SAME_DEALER = ("(Record1.DealerAccountNorm = Record2.DealerAccountNorm OR "
               + SIM("DealerAccountNorm", 80) + ")")
SAME_PERSON_NAME = "Record1.LastNameStd = Record2.LastNameStd AND Record1.FirstNameStd = Record2.FirstNameStd"
EMAILS_DIFFER = "(Record1.EmailNorm IS NULL OR Record2.EmailNorm IS NULL OR Record1.EmailNorm <> Record2.EmailNorm)"

# Same role, with the usual dealership abbreviations resolved (GM = General Manager). Compared inside the
# match rule only: no new attribute, so the upgrade adds no column and reloads nothing.
ROLE_ABBREVIATIONS = {
    "GM": "GENERAL MANAGER", "GSM": "GENERAL SALES MANAGER", "DP": "DEALER PRINCIPAL",
    "CFO": "CHIEF FINANCIAL OFFICER", "COO": "CHIEF OPERATING OFFICER", "CEO": "CHIEF EXECUTIVE OFFICER",
}
def _role(rec):
    t = _trim_upper(f"{rec}.Title")
    return ("CASE " + " ".join(f"WHEN {t} = '{short}' THEN '{full}'" for short, full in ROLE_ABBREVIATIONS.items())
            + f" ELSE {t} END")
SAME_ROLE = f"Record1.Title IS NOT NULL AND Record2.Title IS NOT NULL AND {_role('Record1')} = {_role('Record2')}"
SAME_EXACT_NAME = (f"Record1.FirstName IS NOT NULL AND {_trim_upper('Record1.FirstName')} = {_trim_upper('Record2.FirstName')} "
                   "AND Record1.LastNameStd = Record2.LastNameStd")
BOTH_CPQ = "Record1.PublisherID = 'CPQ' AND Record2.PublisherID = 'CPQ'"
SAME_CPQ_ACCOUNT = "Record1.CpqAccountId IS NOT NULL AND Record1.CpqAccountId = Record2.CpqAccountId"

# ---------------------------------------------------------------------------
# Model definition
# ---------------------------------------------------------------------------
def build_model():
    lovTypes = [
        LOV("ContactStatus", "Contact status", 10,
            [("ACTIVE", "Active", "The person works at the dealership"),
             ("INACTIVE", "Inactive", "At least one source says the person left the dealership")],
            desc="Whether the dealer contact still works at the dealership. Inactive in any source wins."),
        LOV("ContractStatus", "Contract status", 20,
            [("DRAFT", "Draft", "Quote being prepared in CPQ"),
             ("PENDING_SIGNATURE", "Pending signature", "Sent to the dealer, waiting for the signer"),
             ("ACTIVE", "Active", "Signed and in force")],
            desc="CPQ contract status, as received from CPQ."),
        LOV("ContractType", "Contract type", 10,
            [("NEW", "New", "First contract for this product"), ("RENEWAL", "Renewal", "Renews an existing contract"),
             ("ADD_ON", "Add-on", "Adds a product to an existing relationship")],
            desc="Kind of CPQ contract."),
    ]

    entities = [
        # ---------------- Contact (fuzzy-matched across CPQ, Salesforce and Data 360) ----------------
        E("Contact", "Dealer contact", "Dealer contacts", f"{IMG}/ent-contact-{V}.svg",
          AI("Golden dealer contact: one person working at a dealership, mastered across CPQ, Salesforce and "
             "Data 360. Carries every source key (CPQ contact ID, Salesforce contact ID, Data 360 unified "
             "individual ID) so any system can find its own record from the golden one. The dealer account is "
             "held as source attributes only (dealer mastering is a later phase).",
             "Count people on golden records only - source records are provenance. Before suggesting a new "
             "contact, search golden contacts by email, phone (digits only), name and dealer. Treat "
             "ContactStatus = INACTIVE as 'left the dealership': never propose an inactive contact as a contract "
             "signer. Two people with the same name at different dealers are different people."),
          "FUZZY_MATCHED",
          PK("ContactID", "LongInteger", "SEQUENCE", label="Contact360 ID",
             desc="Golden identifier generated by the platform. Source keys are kept as attributes and in the lineage."),
          [A("FirstName", "String", 80, phys="FIRST_NAME", label="First name"),
           A("LastName", "String", 80, True, phys="LAST_NAME", label="Last name"),
           A("Title", "String", 120, label="Job title", desc="Job title at the dealership, as received."),
           A("Email", "String", 254, label="Email", desc="Business email as received."),
           A("Phone", "String", 40, label="Phone", desc="Business phone as received, in any format."),
           A("Mobile", "String", 40, label="Mobile", desc="Mobile phone (Salesforce)."),
           A("DealerAccountName", "String", 200, phys="DEALER_ACCOUNT_NAME", label="Dealership",
             desc="Dealer account name as received from the source. Source attribute only in Phase 1."),
           A("CpqAccountId", "String", 30, phys="CPQ_ACCOUNT_ID", label="CPQ dealer account ID"),
           A("SalesforceAccountId", "String", 18, phys="SFDC_ACCOUNT_ID", label="Salesforce dealer account ID"),
           A("City", "String", 100, label="City"),
           A("State", "String", 2, label="State", desc="Two-letter state code."),
           A("ContactStatus", lov("ContactStatus"), is_lov=True, phys="CONTACT_STATUS", label="Status",
             desc="Active or inactive. A contact that any source marks as having left the company is inactive."),
           A("SourceStatus", "String", 60, phys="SOURCE_STATUS", label="Status as received",
             desc="Status text as received (for example 'Inactive - Left Company'), kept as evidence."),
           A("CpqContactId", "String", 30, phys="CPQ_CONTACT_ID", label="CPQ contact ID",
             desc="Source key in CPQ. When CPQ duplicates merge, the oldest CPQ key survives; the others stay in the lineage."),
           A("SalesforceContactId", "String", 18, phys="SFDC_CONTACT_ID", label="Salesforce contact ID",
             desc="18-character Salesforce contact ID."),
           A("Data360IndividualId", "String", 40, phys="D360_INDIVIDUAL_ID", label="Data 360 unified individual ID"),
           A("LastEngagementDate", "Date", phys="LAST_ENGAGEMENT", label="Last engagement",
             desc="Most recent engagement recorded in Data 360."),
           A("SourceLastModified", "Date", phys="SOURCE_LAST_MODIFIED", label="Last modified at source"),
           A("EmailNorm", "String", 254, phys="EMAIL_NORM", label="Email (normalized)",
             desc="Email in lower case, for matching. Populated automatically."),
           A("PhoneNorm", "String", 20, phys="PHONE_NORM", label="Phone (digits)",
             desc="Phone as 10 digits, whatever the source format. Populated automatically; searchable."),
           A("FirstNameStd", "String", 80, phys="FIRST_NAME_STD", label="First name (standardized)",
             desc="First name in capitals with common short forms resolved (Bob -> ROBERT). Populated automatically."),
           A("LastNameStd", "String", 80, phys="LAST_NAME_STD", label="Last name (standardized)",
             desc="Last name in capitals without apostrophes, hyphens or spaces (O'Brien -> OBRIEN). Populated automatically."),
           A("DealerAccountNorm", "String", 200, phys="DEALER_ACCOUNT_NORM", label="Dealership (normalized)",
             desc="Dealer name without punctuation or legal suffixes (LLC, Co, Group...), for matching. Populated automatically.")],
          enrichers=[
              {"_name": "StandardizeContact", "_type": "SemQLEnricher", "label": "Standardize contact values",
               "description": "Normalizes email, phone, names and dealer name so the same person is recognized "
                              "across CPQ, Salesforce and Data 360, and derives the status from the source text.",
               "enricherExecutionScope": "PRE_CONSO",
               "semQlEnricherExpressions": [
                   {"attributeName": "EmailNorm", "expression": "LOWER(RTRIM(LTRIM(Email)))"},
                   {"attributeName": "PhoneNorm", "expression": PHONE_NORM},
                   {"attributeName": "FirstNameStd", "expression": FIRST_NAME_STD},
                   {"attributeName": "LastNameStd", "expression": LAST_NAME_STD},
                   {"attributeName": "DealerAccountNorm", "expression": DEALER_NORM},
                   {"attributeName": "State", "expression": "UPPER(State)"},
                   {"attributeName": "ContactStatus", "expression": STATUS_FROM_SOURCE}]}],
          validations=[
              {"_name": "EmailFormat", "label": "Email looks valid",
               "condition": "Email IS NULL OR Email LIKE '%_@_%._%'", "validationScope": "POST_CONSO",
               "validationLabel": "The email address is not in a valid format."}],
          hist=True,
          survivorship=[
              {"_name": "DefaultRule", "defaultRule": True, "strategy": "PREFERRED_PUBLISHER",
               "label": "Default value selection",
               "description": "Salesforce wins, then CPQ, then Data 360.",
               "attributes": ["FirstName", "LastName", "FirstNameStd", "LastNameStd", "Email", "EmailNorm",
                              "DealerAccountName", "DealerAccountNorm"],
               "skipNulls": False, "override": "UNTIL_NEXT_USER_CHANGE", "publishers": SOURCES},
              *FILL_GAPS(["Title", "Phone", "PhoneNorm", "Mobile", "City", "State", "CpqAccountId",
                          "SalesforceAccountId", "SalesforceContactId", "Data360IndividualId"]),
              RANKED("ContactStatus", "CASE WHEN ContactStatus = 'INACTIVE' THEN 0 ELSE 1 END",
                     "Inactive in any source wins",
                     "If any source says the person left the company, the golden contact is inactive - even when "
                     "another source still shows it active."),
              RANKED("SourceStatus", "CASE WHEN ContactStatus = 'INACTIVE' THEN 0 ELSE 1 END",
                     "Status text follows the status", "Keeps the source text that explains the golden status."),
              RANKED("CpqContactId", "CpqContactId", "Oldest CPQ key",
                     "When CPQ duplicates merge, the oldest (lowest) CPQ contact ID survives on the golden contact."),
              RANKED("LastEngagementDate", "LastEngagementDate DESC", "Most recent engagement",
                     "The most recent engagement date survives."),
              RANKED("SourceLastModified", "SourceLastModified DESC", "Most recent change",
                     "The most recent source change date survives."),
              {"_name": "IdRule", "kind": "ID", "strategy": "PREFERRED_PUBLISHER", "label": "Identity",
               "description": "The golden identity follows the preferred source ranking.",
               "publishers": SOURCES, "skipNulls": False}]),

        # ---------------- Contract (CPQ, single source) ----------------
        E("Contract", "Contract", "Contracts", f"{IMG}/ent-contract-{V}.svg",
          AI("CPQ quote/contract that names one dealer contact as signer. The signer resolves to the golden "
             "contact, not to whichever duplicate the rep picked in CPQ. Phase 1 contract data is representative only.",
             "To answer 'who is on this contract', follow Signer to the golden contact. Flag the contract when the "
             "signer is inactive, under duplicate review, or when the CPQ key the rep picked is a duplicate of the "
             "golden contact's surviving CPQ key."),
          "BASIC",
          PK("ContractNumber", "String", "MANUAL", length=30, phys="CONTRACT_NUMBER", label="CPQ contract number"),
          [A("DealerAccountName", "String", 200, phys="DEALER_ACCOUNT_NAME", label="Dealership"),
           A("CpqAccountId", "String", 30, phys="CPQ_ACCOUNT_ID", label="CPQ dealer account ID"),
           A("ProductFamily", "String", 100, phys="PRODUCT_FAMILY", label="Product family"),
           A("ContractType", lov("ContractType"), is_lov=True, phys="CONTRACT_TYPE", label="Contract type"),
           A("ContractStatus", lov("ContractStatus"), is_lov=True, mand=True, phys="CONTRACT_STATUS", label="Status"),
           A("TermStart", "Date", phys="TERM_START", label="Term start"),
           A("TermEnd", "Date", phys="TERM_END", label="Term end"),
           A("SignerCpqContactId", "String", 30, phys="SIGNER_CPQ_CONTACT_ID", label="Signer key picked in CPQ",
             desc="The CPQ contact ID the rep picked as signer, kept as evidence. Compared with the golden contact's surviving CPQ key.")],
          validations=[
              {"_name": "TermOrder", "label": "Term end after term start",
               "condition": "TermStart IS NULL OR TermEnd IS NULL OR TermEnd >= TermStart", "validationScope": "PRE_CONSO",
               "validationLabel": "The term end date must be on or after the term start date."}]),
    ]

    refs = [
        R("ContractHasSigner", "Contract", "Contact", "SignedContract", "Signer", "SIGNER_ID", "Contract - Signer",
          "The golden dealer contact who signs this contract.", fromPlural="Signed contracts",
          fromRoleLabel="Signed contract", toRoleLabel="Signer"),
    ]
    order = ["Contact", "Contract"]
    entities.sort(key=lambda e: order.index(e["qualifiedName"].split(".")[-1]))
    return {"entities": entities, "referenceRels": refs, "lovTypes": lovTypes}

# ---------------------------------------------------------------------------
# Config consumed by the engine
# ---------------------------------------------------------------------------
# Signer check on a contract (golden context: Contract is BASIC). Order = severity.
SIGNER_STATE = ("CASE WHEN Signer.ContactID IS NULL THEN 'NO_SIGNER' "
                "WHEN Signer.ContactStatus = 'INACTIVE' THEN 'INACTIVE' "
                "WHEN Signer.CpqContactId IS NOT NULL AND SignerCpqContactId IS NOT NULL "
                "AND SignerCpqContactId <> Signer.CpqContactId THEN 'DUPLICATE' ELSE 'OK' END")
OPEN_CONTRACT = "ContractStatus IN ('DRAFT', 'PENDING_SIGNATURE')"

# Cox Automotive palette
COX_BLUE, COX_NAVY, COX_LIGHT = "#0072CE", "#0B2341", "#00AEEF"
RED, AMBER, GREEN, GREY = "#C62828", "#B26A00", "#2E7D32", "#78909C"

CFG = {
    "pkg": PKG, "src": SRC,
    "seml_version": "2.0",
    "design_language": "en",
    "databaseType": "POSTGRESQL",
    "description": "Contact360 - Cox Automotive dealer contacts mastered across CPQ, Salesforce and Data 360, "
                   "with the CPQ contracts that name a contact as signer.",

    # Matching. Same email, and a CPQ re-creation (two CPQ records, same exact name, CPQ dealer account, phone
    # and role), merge automatically (score above the EXCLUSIVE threshold of 90); every other signal scores below it and lands as a suggested merge for a steward to approve or reject.
    "fuzzy": {
        "Contact": {
            "mergeThreshold": 90,
            "rules": [
                {"_name": "SameEmail", "label": "Same email", "color": "md:green 800", "matchScore": 95,
                 "description": "Same email address, compared case-insensitively. Merged automatically, with the "
                                "rule recorded in the lineage.",
                 "condition": "Record1.EmailNorm IS NOT NULL AND Record1.EmailNorm = Record2.EmailNorm",
                 "binning": ["EmailNorm"]},
                {"_name": "CpqRecreation", "label": "CPQ re-creation: same name, dealer, phone and role",
                 "color": "md:green 600", "matchScore": 95,
                 "description": "Two CPQ records with the same first and last name (no short forms), the same CPQ "
                                "dealer account, the same phone (any format) and the same role (GM = General "
                                "Manager): a rep re-created the contact. Merged automatically, with the rule "
                                "recorded in the lineage. Different roles, short forms or email typos stay in review.",
                 "condition": (f"{EMAILS_DIFFER} AND {BOTH_CPQ} AND {SAME_CPQ_ACCOUNT} AND Record1.PhoneNorm IS NOT NULL "
                               f"AND Record1.PhoneNorm = Record2.PhoneNorm AND {SAME_EXACT_NAME} AND {SAME_ROLE}"),
                 "binning": ["PhoneNorm"]},
                {"_name": "SimilarEmailSameName", "label": "Email typo, same name and dealer",
                 "color": "md:amber 700", "matchScore": 85,
                 "description": "Emails differ by a small typo, same last name, same dealer. Suggested for steward review.",
                 "condition": (f"{EMAILS_DIFFER} AND Record1.EmailNorm IS NOT NULL AND Record2.EmailNorm IS NOT NULL "
                               f"AND Record1.LastNameStd = Record2.LastNameStd AND {SIM('EmailNorm', 90)} "
                               f"AND {SAME_DEALER}"),
                 "binning": ["LastNameStd"]},
                {"_name": "SamePhoneNameDealer", "label": "Same phone, name and dealer",
                 "color": "md:orange 800", "matchScore": 80,
                 "description": "Emails differ, but the same phone (any format), the same name (short forms such "
                                "as Bob / Robert resolved) and the same dealer. Suggested for steward review - "
                                "never automatic, because family members (Sr. / Jr.) can share the dealership's "
                                "main line.",
                 "condition": (f"{EMAILS_DIFFER} AND Record1.PhoneNorm IS NOT NULL "
                               f"AND Record1.PhoneNorm = Record2.PhoneNorm AND {SAME_PERSON_NAME} AND {SAME_DEALER}"),
                 "binning": ["PhoneNorm"]}]},
    },

    "publishers": [("CPQ", "CPQ"), ("SALESFORCE", "Salesforce"), ("DATA360", "Data 360")],
    "workflow_entities": ["Contact"],
    "core": ["Contact", "Contract"],
    "reference_ent": [],
    "list_avatars": True,
    "id_columns": ["Contact"],
    "lineage_views": ["Contact"],
    "lineage_labels": {"Contact": {"MasterRecords": "Contributing sources", "SourceRecords": "Source records",
                                   "MasterHistory": "Source history", "GoldenHistory": "Change history"}},
    "hidden_columns": {"Contact": ["EmailNorm", "PhoneNorm", "FirstNameStd", "LastNameStd", "DealerAccountNorm",
                                   "SourceStatus", "CpqAccountId", "SalesforceAccountId", "Mobile",
                                   "SourceLastModified", "City"],
                       "Contract": ["CpqAccountId", "SignerCpqContactId"]},

    # Status-coloured cards. Contact: plain attribute (the default card also renders master/source rows).
    # Contract is BASIC, so its expression is evaluated in the golden context and may follow Signer.
    "avatar_url_expr": {
        "Contact": (f"CASE WHEN ContactStatus = 'INACTIVE' THEN '{IMG}/ent-contact-inactive-{V}.svg' "
                    f"ELSE '{IMG}/ent-contact-{V}.svg' END"),
        "Contract": (f"CASE {SIGNER_STATE} WHEN 'OK' THEN '{IMG}/ent-contract-ok-{V}.svg' "
                     f"WHEN 'DUPLICATE' THEN '{IMG}/ent-contract-amber-{V}.svg' "
                     f"ELSE '{IMG}/ent-contract-red-{V}.svg' END")},
    "row_colors": {
        "Contact": {"textColor": f"CASE WHEN ContactStatus = 'INACTIVE' THEN '{GREY}' END"},
        "Contract": {"textColor": (f"CASE {SIGNER_STATE} WHEN 'INACTIVE' THEN '{RED}' WHEN 'NO_SIGNER' THEN '{RED}' "
                                   f"WHEN 'DUPLICATE' THEN '{AMBER}' END")}},
    "form_banners": {
        "Contact": [{"_name": "InactiveNotice", "visible": "ContactStatus = 'INACTIVE'",
                     "text": ("'**Inactive dealer contact.** At least one source says this person left the "
                              "dealership (' || COALESCE(SourceStatus, 'status') || '). Do not name them as a "
                              "contract signer.'")}],
        "Contract": [{"_name": "SignerNotice",
                      "visible": f"{SIGNER_STATE} <> 'OK'",
                      "text": (f"CASE {SIGNER_STATE} "
                               f"WHEN 'INACTIVE' THEN '**Inactive signer.** The signer has left the dealership. "
                               f"Pick an active dealer contact before signature.' "
                               f"WHEN 'DUPLICATE' THEN '**Duplicate signer key.** The rep picked CPQ contact ' "
                               f"|| COALESCE(SignerCpqContactId, '') || ', a duplicate of golden contact ' "
                               f"|| COALESCE(Signer.CpqContactId, '') || '. Update CPQ to the surviving key.' "
                               f"ELSE '**No signer.** The signer could not be resolved to a golden dealer contact.' END")}]},

    "bv_filters": {
        "Contact": [
            {"_name": "Inactive", "label": "Inactive dealer contacts", "condition": "ContactStatus = 'INACTIVE'",
             "description": "Contacts that a source marks as having left the dealership."},
            {"_name": "NotInSalesforce", "label": "Not yet in Salesforce", "condition": "SalesforceContactId IS NULL",
             "description": "Golden contacts known to CPQ or Data 360 but not to Salesforce."},
            {"_name": "NoEmail", "label": "No email", "condition": "Email IS NULL",
             "description": "Contacts that can only be matched on phone, name and dealer."}],
        "Contract": [
            {"_name": "SignerAtRisk", "label": "Open contracts with a signer issue",
             "condition": f"{OPEN_CONTRACT} AND {SIGNER_STATE} <> 'OK'",
             "description": "Draft or pending-signature contracts whose signer is inactive, a duplicate or unresolved - fix before signature."},
            {"_name": "SignerInactive", "label": "Inactive signer", "condition": f"{SIGNER_STATE} IN ('INACTIVE', 'NO_SIGNER')",
             "description": "Contracts whose signer has left the dealership or is not resolved."},
            {"_name": "SignerDuplicate", "label": "Duplicate signer key", "condition": f"{SIGNER_STATE} = 'DUPLICATE'",
             "description": "The rep picked a CPQ contact that is a duplicate of the golden contact."},
            {"_name": "PendingSignature", "label": "Pending signature", "condition": "ContractStatus = 'PENDING_SIGNATURE'",
             "description": "Contracts sent to the dealer and waiting for the signer."}]},

    "display_text": {
        "Contact": {"primary": "COALESCE(FirstName, '') || ' ' || COALESCE(LastName, '')",
                    "secondary": "COALESCE(Title, '') || COALESCE(' - ' || DealerAccountName, '')",
                    "supporting": "COALESCE(Email, Phone, '')"},
        "Contract": {"primary": "ContractNumber || COALESCE(' - ' || DealerAccountName, '')",
                     "secondary": "COALESCE(ProductFamily, '') || COALESCE(' (' || ContractType || ')', '')",
                     "supporting": ("'Signer: ' || COALESCE(Signer.FirstName || ' ' || Signer.LastName, 'not resolved')")},
    },

    "bv_transitions": {
        "Contact": [{"_name": "SignedContracts", "label": "Signed contract", "plural": "Signed contracts",
                     "path": "SignedContract", "type": "FULLY_QUALIFIED", "target": eqn("Contract"), "tab": True}],
    },

    "diagram": {"label": "Contact360",
                "description": "Dealer contacts mastered across CPQ, Salesforce and Data 360, and the CPQ contracts "
                               "that name a golden contact as signer."},
    "diagram_colors": {"Contact": COX_BLUE, "Contract": COX_NAVY},

    "form_layout": {
        "Contact": [("Person", ["FirstName", "LastName", "Title", "ContactStatus"],
                     "Status is inactive as soon as any source says the person left the dealership."),
                    ("Reach", ["Email", "Phone", "Mobile"]),
                    ("Dealership (source attributes)", ["DealerAccountName", "City", "State", "CpqAccountId", "SalesforceAccountId"],
                     "Dealer account mastering is a later phase; these values are kept as received."),
                    ("Source keys", ["CpqContactId", "SalesforceContactId", "Data360IndividualId"],
                     "Every system can find its own record from the golden contact. All merged keys are listed under Contributing sources."),
                    ("Activity", ["LastEngagementDate", "SourceLastModified", "SourceStatus"]),
                    ("Matching (technical)", ["EmailNorm", "PhoneNorm", "FirstNameStd", "LastNameStd", "DealerAccountNorm"],
                     "Values standardized automatically for duplicate detection - not meant to be edited.")],
        "Contract": [("Contract", ["ContractNumber", "ContractStatus", "ContractType", "ProductFamily"]),
                     ("Dealer and signer", ["DealerAccountName", "CpqAccountId", "FDN_Signer", "SignerCpqContactId"],
                      "The signer is the golden dealer contact, whatever duplicate key was picked in CPQ."),
                     ("Term", ["TermStart", "TermEnd"])],
    },

    "app": {
        "name": PKG, "label": "Cox Automotive | Contact360", "title": "Cox Automotive | Contact360",
        "description": "Cox Automotive | Contact360 - dealer contacts mastered across CPQ, Salesforce and Data 360, "
                       "and the CPQ contracts they sign.",
        "documentation": "Contact360 masters Cox Automotive dealer contacts from CPQ, Salesforce and Data 360. The "
                         "same email merges automatically; every other candidate duplicate (email typo, same phone "
                         "with the same name and dealer, short-form first names) waits for a data steward's "
                         "decision, with full source lineage. Each CPQ contract resolves its signer to the golden "
                         "contact and is flagged when the signer is inactive or a duplicate. Search here before "
                         "creating a contact in Salesforce.",
        "avatar": f"{IMG}/avatar-{V}.svg", "logo": f"{IMG}/logo-{V}.svg", "cover": f"{IMG}/cover-{V}.svg",
        "favIcon": f"{IMG}/favicon-{V}.svg",
        "core_group": {"label": "Contact360", "icon": f"{IMG}/nav-contacts-{V}.svg", "color": "md:blue"},
        "ref_group": {"label": "Reference data", "icon": f"{IMG}/nav-admin-{V}.svg", "color": "md:blue-grey"},
        "browsers": ["Contact", "Contract"],
        "filtered_folders": [
            {"_name": "SignerChecks", "label": "Contract signer checks", "icon": f"{IMG}/nav-signer-{V}.svg",
             "color": "md:red", "desc": "CPQ contracts to fix before signature.",
             "views": [
                 {"_name": "ContractsAtRisk", "label": "Open contracts with a signer issue", "entity": "Contract",
                  "filter": "SignerAtRisk", "icon": f"{IMG}/view-atrisk-{V}.svg",
                  "desc": "Draft or pending signature, with an inactive, duplicate or unresolved signer."},
                 {"_name": "ContractsInactiveSigner", "label": "Inactive signer", "entity": "Contract",
                  "filter": "SignerInactive", "icon": f"{IMG}/view-inactive-{V}.svg",
                  "desc": "The signer left the dealership."},
                 {"_name": "ContractsDuplicateSigner", "label": "Duplicate signer key", "entity": "Contract",
                  "filter": "SignerDuplicate", "icon": f"{IMG}/view-duplicate-{V}.svg",
                  "desc": "The rep picked a duplicate CPQ contact."},
                 {"_name": "ContractsPending", "label": "Pending signature", "entity": "Contract",
                  "filter": "PendingSignature", "icon": f"{IMG}/view-pending-{V}.svg",
                  "desc": "Waiting for the dealer's signer."}]},
            {"_name": "ContactQuality", "label": "Dealer contact quality", "icon": f"{IMG}/nav-quality-{V}.svg",
             "color": "md:blue", "desc": "Dealer contacts to watch.",
             "views": [
                 {"_name": "ContactsInactive", "label": "Inactive dealer contacts", "entity": "Contact",
                  "filter": "Inactive", "icon": f"{IMG}/view-inactive-{V}.svg",
                  "desc": "Left the dealership according to at least one source."},
                 {"_name": "ContactsNotInSfdc", "label": "Not yet in Salesforce", "entity": "Contact",
                  "filter": "NotInSalesforce", "icon": f"{IMG}/view-nosfdc-{V}.svg",
                  "desc": "Known to CPQ or Data 360 only."},
                 {"_name": "ContactsNoEmail", "label": "No email", "entity": "Contact",
                  "filter": "NoEmail", "icon": f"{IMG}/view-noemail-{V}.svg",
                  "desc": "Matched on phone, name and dealer only."}]}],
        "nav_labels_visible": True,
        "error_views": ["Contact", "Contract"],
        "matching_review": ["Contact"],
        "matching_review_view": "DEDICATED",
        "history_browsing": True,
        "stewardship_label": "Steward review",
        "stewardship_desc": "Approve or reject suggested matches, confirm merges and fix records in error.",
        "matching_review_label": "Match & merge review",
        "search_desc": "Search before you create: find a dealer contact by name, email, phone or dealership.",
        "admin_icon": f"{IMG}/nav-admin-{V}.svg",
        "import_folder_icon": f"{IMG}/nav-import-{V}.svg",
        "errors_icon": f"{IMG}/nav-errors-{V}.svg",
        "matching_review_icon": f"{IMG}/nav-matching-{V}.svg",
        "stewardship_icon": f"{IMG}/nav-steward-{V}.svg",
        "search_icon": f"{IMG}/nav-search-{V}.svg",
        "mytasks_icon": f"{IMG}/nav-tasks-{V}.svg",
    },

    "job_meta": {
        "INGEST_ALL": {"description": "Loads, matches and consolidates dealer contacts and CPQ contracts."},
        "INGEST_WKF": {"description": "Publishes dealer contact changes approved by a data steward."},
    },

    "grants": [
        {"role": "DataSteward", "label": "Contact360 Data Steward",
         "desc": "Approves or rejects suggested matches, merges and splits dealer contacts, and maintains contacts and contracts.",
         "entities": "ALL", "access": "READ_WRITE", "dataAdminRole": True},
        {"role": "DealerSalesRep", "label": "Dealer Sales Rep",
         "desc": "Searches golden dealer contacts before creating one in Salesforce, and consults contracts.",
         "entities": "ALL", "access": "READ"},
        {"role": "AIAgentReader", "label": "AI Agent (read-only)",
         "desc": "Governed read access for Cox AI tools through the data product's MCP server.",
         "entities": "ALL", "access": "READ"},
        {"role": "SemAdmin", "roleName": "semarchyAdmin", "label": "Platform Administrator",
         "desc": "Built-in platform administrators: full access and data loads.",
         "entities": "ALL", "access": "READ_WRITE", "dataAdminRole": True, "integrationWsRole": True},
        {"role": "SemConnect", "roleName": "semarchyConnect", "label": "Platform Integration",
         "desc": "Built-in platform integration users: full data access and data-loading privileges.",
         "entities": "ALL", "access": "READ_WRITE", "integrationWsRole": True},
    ],
}

# ---------------------------------------------------------------------------
# Post-emission refinements (deterministic, re-applied on every run, so src/ stays 100% generated)
# ---------------------------------------------------------------------------
REVIEW_STATE = ("CASE WHEN SuggestedMergeID IS NOT NULL THEN 'Pending review' "
                "WHEN MastersCount > 1 AND ConfirmationStatus = 'PARTIALLY_CONFIRMED' THEN 'Suspect - confirm' "
                "WHEN MastersCount > 1 THEN 'Merged' ELSE 'Single source' END")
REVIEW_BG = ("CASE WHEN SuggestedMergeID IS NOT NULL THEN '#FFF1D6' "
             "WHEN MastersCount > 1 AND ConfirmationStatus = 'PARTIALLY_CONFIRMED' THEN '#FDE2E2' "
             "WHEN MastersCount > 1 THEN '#DDF3E6' ELSE '#E3F1FB' END")
REVIEW_FG = ("CASE WHEN SuggestedMergeID IS NOT NULL THEN '#8A5300' "
             "WHEN MastersCount > 1 AND ConfirmationStatus = 'PARTIALLY_CONFIRMED' THEN '#B3261E' "
             f"WHEN MastersCount > 1 THEN '#1B6E3C' ELSE '{COX_BLUE}' END")

def _load(p):
    with open(p, encoding="utf-8") as f: return yaml.safe_load(f)
def _save(p, obj):
    with open(p, "w", encoding="utf-8") as f:
        f.write(yaml.dump(obj, Dumper=engine._Dumper, sort_keys=False, allow_unicode=True, width=100000,
                          default_flow_style=False))

def post_process():
    # 1. Status-coloured "Review state" column first in the matching-review (golden-only) collection.
    p = os.path.join(SRC, "entities", "Contact", "collection_views", "ContactStewardshipCollectionView.CollectionView.seml")
    cv = _load(p)
    cols = [c for c in cv["tableColumns"] if c["_name"] != "ReviewState"]
    cols.insert(0, {"_type": "TextColumn", "_name": "ReviewState", "value": REVIEW_STATE,
                    "useCustomLabel": True, "label": "Review state", "dataType": "STRING",
                    "columnAlign": "LEFT", "visibleByDefault": True,
                    "componentProperties": {"cellBackgroundColor": REVIEW_BG,
                                            "cellBackgroundColorValueInterpreter": "SEMQL",
                                            "textColor": REVIEW_FG, "textColorValueInterpreter": "SEMQL"}})
    cv["tableColumns"] = cols
    _save(p, cv)
    # 2. Steward approval: any data steward can pick up the review task, not only the requester.
    for p in glob.glob(os.path.join(SRC, "workflows", "Validation*.Workflow.seml")):
        wf = _load(p)
        for st in wf.get("steps", []):
            st.pop("assigneeCondition", None)
        _save(p, wf)
    # 3. No reference-data entities in Phase 1: drop the empty Reference data folder from the drawer.
    ap = os.path.join(SRC, "applications", f"{PKG}.Application.seml")
    app = _load(ap)
    for f in app["rootFolder"]["appActions"]:
        if f.get("_name") == "MasterData":
            f["appActions"] = [a for a in f["appActions"] if not (a.get("_name") == "ReferenceData" and not a.get("appActions"))]
        if f.get("_name") == "Administration":
            for sub in f["appActions"]:
                for a in sub.get("appActions", []):
                    if a.get("_type") == "ImportDataAppAction":
                        a["label"] = {"ImportContact": "Import dealer contacts", "ImportContract": "Import CPQ contracts"}.get(a["_name"], a["label"])
    _save(ap, app)
    # 4. Cox UI pass (theme, glance blocks, status colours, grid) through the vendored sdp-modernize apply.py.
    dp = os.path.join(HERE, "modernize-Contact360.json")
    with open(dp, "w", encoding="utf-8") as f:
        json.dump(modernize_decisions(), f, indent=2)
    subprocess.run([sys.executable, os.path.join(HERE, "apply.py"), dp, "--model", SRC], check=True)

def modernize_decisions():
    """Cox Automotive UI decisions (written to modernize-Contact360.json, applied by apply.py)."""
    import glance_styles as gl
    status_pill = gl.case([("ContactStatus = 'INACTIVE'", gl.pill("Inactive - left the dealership", GREY))],
                          gl.pill("Active", GREEN))
    def src_pill(attr, name):
        return gl.case([(f"{attr} IS NOT NULL", gl.pill(f"&#10003; {name}", COX_BLUE))],
                       gl.pill(f"Not in {name}", "#ECEFF1", "#607D8B", "#CFD8DC"))
    contact_card = gl.card(
        heading=gl.expr("COALESCE(FirstName, '') || ' ' || COALESCE(LastName, '')", "Dana Whitfield"),
        subtitle=gl.expr("COALESCE(Title, 'No title') || ' - ' || COALESCE(DealerAccountName, 'No dealership')",
                         "General Manager - Brightwater Motors"),
        detail=gl.expr("COALESCE(Email, 'No email') || ' | ' || COALESCE(Phone, 'No phone')",
                       "dana.whitfield@brightwater-motors.com | (614) 555-0118"),
        badges=[status_pill, src_pill("SalesforceContactId", "Salesforce"), src_pill("CpqContactId", "CPQ"),
                src_pill("Data360IndividualId", "Data 360"),
                gl.pill(gl.count("SignedContract", one="signed contract", many="signed contracts", sample=2), COX_NAVY)],
        accent=COX_BLUE, tint="#E8F3FC", edge="#B8DAF3")
    sig_text = gl.expr(f"CASE {SIGNER_STATE} WHEN 'OK' THEN 'SIGNER OK' WHEN 'INACTIVE' THEN 'INACTIVE SIGNER' "
                       f"WHEN 'DUPLICATE' THEN 'DUPLICATE SIGNER KEY' ELSE 'NO SIGNER' END", "SIGNER OK")
    sig_color = gl.expr(f"CASE {SIGNER_STATE} WHEN 'OK' THEN '{GREEN}' WHEN 'DUPLICATE' THEN '{AMBER}' "
                        f"ELSE '{RED}' END", GREEN)
    contract_banner = gl.banner(
        "Signer check", sig_text, sig_color,
        gl.expr("'Signer: ' || COALESCE(Signer.FirstName || ' ' || Signer.LastName, 'not resolved') "
                "|| COALESCE(' - ' || Signer.Title, '')", "Signer: Dana Whitfield - General Manager"),
        [("Contract status", gl.expr("COALESCE(CASE ContractStatus WHEN 'DRAFT' THEN 'Draft' WHEN 'PENDING_SIGNATURE' "
                                     "THEN 'Pending signature' WHEN 'ACTIVE' THEN 'Active' END, 'Not set')", "Active"), COX_BLUE),
         ("Product", gl.text("ProductFamily", "Dealer Website"), COX_NAVY),
         ("Term", gl.expr("COALESCE(SEM_CAST_STRING(TermStart), '?') || ' to ' || COALESCE(SEM_CAST_STRING(TermEnd), '?')",
                          "2026-12-01 to 2027-11-30"), COX_LIGHT)])
    return {
        "app": {
            "theme": {"primaryColor": "md:blue 700", "secondaryColor": "md:light-blue 500", "errorColor": "md:red 800",
                      "titleBarDefaultColor": f"css: {COX_NAVY}", "titleBarDefaultContrastColor": "css: #FFFFFF",
                      "titleBarAuthoringColor": f"css: {COX_BLUE}", "titleBarAuthoringContrastColor": "css: #FFFFFF",
                      "titleBarErrorColor": f"css: {RED}", "titleBarErrorContrastColor": "css: #FFFFFF"},
            "favIcon": f"{IMG}/favicon-{V}.svg",
            "quick_links_color": "md:blue",
        },
        "grid": True,
        "entities": {
            "Contact": {"colors": {"ContactStatus": {"ACTIVE": GREEN, "INACTIVE": GREY}},
                        "glance": {"semql": contact_card.semql, "height": 150, "label": "Dealer contact at a glance"}},
            "Contract": {"colors": {"ContractStatus": {"DRAFT": "#546E7A", "PENDING_SIGNATURE": AMBER, "ACTIVE": GREEN}},
                         "glance": {"semql": contract_banner.semql, "height": contract_banner.height,
                                    "label": "Signer check"}},
        },
    }

if __name__ == "__main__":
    engine.generate(build_model(), CFG)
    post_process()
