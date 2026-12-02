#!/usr/bin/env python3
"""Load the Cox synthetic sample CSVs (resources/) into a Contact360 data location via the DM REST loads API.

One load, one batch (INGEST_ALL): Contact (CPQ, Salesforce, Data 360 source records), then Contract.
Re-running is safe: persists merge on SourceID+PublisherID (fuzzy Contact) or the PK (basic Contract).
- Contact is fuzzy-matched: each CSV row is a source record (SourceID = the source key, PublisherID = the source).
  Each source also fills its own source-key attribute (CpqContactId / SalesforceContactId / Data360IndividualId).
- Contract references its signer by SOURCE key (SourceID_Signer = signer_cpq_contact_id, PublisherID_Signer = CPQ),
  resolved at integration to the golden contact that CPQ record belongs to.
- cox-dnb-companies.csv is NOT loaded: it is a reference file for the later Customer phase (R10).

Usage:
  python3 src/data/load-sample-data.py --url https://<tenant> --data-location Contact360 (--token <bearer> | --api-key <key>) [--dry-run]
Stdlib only.
"""
import argparse, csv, json, os, sys, time, urllib.request, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(os.path.dirname(os.path.dirname(HERE)), "resources")
TERMINAL = ("DONE", "WARNING", "ERROR", "FINISHED", "CANCELED")

def rows(name):
    with open(os.path.join(RES, name), newline="", encoding="utf-8") as f:
        return [{k: (v.strip() or None) for k, v in r.items()} for r in csv.DictReader(f)]

def code(v): return v.upper().replace(" ", "_").replace("-", "_") if v else None

def build():
    cpq, sfdc, d360 = rows("cox-cpq-contacts.csv"), rows("cox-salesforce-contacts.csv"), rows("cox-data360-profiles.csv")
    contracts = rows("cox-cpq-contracts.csv")
    contacts = (
        [{"SourceID": r["cpq_contact_id"], "PublisherID": "CPQ", "CpqContactId": r["cpq_contact_id"],
          "FirstName": r["first_name"], "LastName": r["last_name"], "Email": r["email"], "Phone": r["phone"],
          "Title": r["title"], "CpqAccountId": r["cpq_account_id"], "DealerAccountName": r["account_name"],
          "City": r["city"], "State": r["state"], "SourceStatus": r["status"],
          "SourceLastModified": r["last_modified"]} for r in cpq]
        + [{"SourceID": r["sfdc_contact_id"], "PublisherID": "SALESFORCE", "SalesforceContactId": r["sfdc_contact_id"],
            "FirstName": r["first_name"], "LastName": r["last_name"], "Email": r["email"], "Phone": r["phone"],
            "Mobile": r["mobile"], "Title": r["title"], "SalesforceAccountId": r["sfdc_account_id"],
            "DealerAccountName": r["account_name"], "City": r["mailing_city"], "State": r["mailing_state"],
            "SourceStatus": r["status"], "SourceLastModified": r["last_modified"]} for r in sfdc]
        + [{"SourceID": r["unified_individual_id"], "PublisherID": "DATA360",
            "Data360IndividualId": r["unified_individual_id"], "FirstName": r["first_name"], "LastName": r["last_name"],
            "Email": r["email"], "Phone": r["phone"], "DealerAccountName": r["account_name"],
            "LastEngagementDate": r["last_engagement"]} for r in d360])
    cpq_ids = {r["cpq_contact_id"] for r in cpq}
    contract_recs = []
    for r in contracts:
        if r["signer_cpq_contact_id"] not in cpq_ids:
            sys.exit(f"contract {r['contract_number']}: signer {r['signer_cpq_contact_id']} not in the CPQ contacts")
        contract_recs.append({"ContractNumber": r["contract_number"], "CpqAccountId": r["cpq_account_id"],
                              "DealerAccountName": r["account_name"], "ProductFamily": r["product_family"],
                              "ContractType": code(r["contract_type"]), "ContractStatus": code(r["status"]),
                              "TermStart": r["term_start"], "TermEnd": r["term_end"],
                              "SignerCpqContactId": r["signer_cpq_contact_id"],
                              "SourceID_Signer": r["signer_cpq_contact_id"], "PublisherID_Signer": "CPQ"})
    return [("Contact", None, contacts), ("Contract", "CPQ", contract_recs)]

def req(url, tok, body=None):
    r = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None,
                               method="POST" if body is not None else "GET",
                               headers={"Content-Type": "application/json", "Accept": "application/json",
                                        **({"API-Key": tok[8:]} if tok.startswith("api-key:") else {"Authorization": f"Bearer {tok}"})})
    try:
        with urllib.request.urlopen(r, timeout=300) as resp:
            raw = resp.read().decode()
            return json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code} on {r.method} {url}\n{e.read().decode('utf-8', 'replace')[:2000]}")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True); ap.add_argument("--data-location", required=True)
    ap.add_argument("--token"); ap.add_argument("--api-key", help="use an API key instead of a bearer token")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(); base, dl = a.url.rstrip("/"), a.data_location
    if not (a.token or a.api_key): ap.error("--token or --api-key is required")
    if a.api_key: a.token = "api-key:" + a.api_key
    specs = build()
    lid = req(f"{base}/dm/api/rest/loads/{dl}", a.token, {"action": "CREATE_LOAD", "programName": "contact360-sample-data",
              "loadDescription": "Contact360 - Cox synthetic sample data (resources/*.csv)"})["loadId"]
    print(f"load {lid}")
    try:
        for ent, pub, recs in specs:
            body = {"action": "PERSIST_DATA",
                    "persistOptions": {"defaultPublisherId": pub or "CPQ",
                                       "optionsPerEntity": {ent: {"enrichers": [], "validations": [],
                                                                  "queryPotentialMatches": False}},
                                       "missingIdBehavior": "GENERATE",
                                       "persistMode": "NEVER" if a.dry_run else "ALWAYS",
                                       "responsePayload": "SUMMARY"},
                    "persistRecords": {ent: recs}}
            r = req(f"{base}/dm/api/rest/loads/{dl}/{lid}", a.token, body)
            print(f"  {ent:9} {len(recs):3} rec -> {r.get('status')} "
                  f"{json.dumps(r.get('persistSummary') or {}, separators=(',', ':'))[:200]}")
    except Exception:
        req(f"{base}/dm/api/rest/loads/{dl}/{lid}", a.token, {"action": "CANCEL"}); print("cancelled after error"); raise
    if a.dry_run:
        req(f"{base}/dm/api/rest/loads/{dl}/{lid}", a.token, {"action": "CANCEL"}); print("dry run: cancelled"); return
    req(f"{base}/dm/api/rest/loads/{dl}/{lid}", a.token, {"action": "SUBMIT", "jobName": "INGEST_ALL"})
    print("submitted INGEST_ALL")
    end = time.time() + 1800
    while True:
        st = req(f"{base}/dm/api/rest/loads/{dl}/{lid}", a.token)
        if str(st.get("loadStatus", "")).upper() in TERMINAL:
            print(f"load {lid}: batch {st.get('batchId')} {st.get('loadStatus')}"); break
        if time.time() > end: sys.exit("timeout")
        time.sleep(5)
    for ent, view in (("Contact", "SDWE"), ("Contract", "SAWE")):
        gd = req(f"{base}/dm/api/rest/count/{dl}/{ent}/GD", a.token).get("count")
        er = req(f"{base}/dm/api/rest/count/{dl}/{ent}/{view}", a.token).get("count")
        print(f"  {ent:9} golden={gd}  errors={er}")

if __name__ == "__main__":
    main()
