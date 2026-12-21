"""Build a deterministic, reviewable evidence pack from public SEC Companyfacts."""
import argparse
import datetime as dt
import hashlib
import json
import re
import time
import urllib.request
from pathlib import Path

ISSUERS = {"NVDA": 1045810, "AAPL": 320193, "MSFT": 789019}
TAGS = {"eps": "EarningsPerShareDiluted", "income": "NetIncomeLoss",
        "revenue": "RevenueFromContractWithCustomerExcludingAssessedTax",
        "cash": "NetCashProvidedByUsedInOperatingActivities",
        "capex": "PaymentsToAcquirePropertyPlantAndEquipment"}
DAY = dt.date.fromisoformat

def extract(company, ticker, cutoff):
    if int(company["cik"]) != ISSUERS[ticker]:
        raise ValueError("CIK mismatch")
    for metric, tag in TAGS.items():
        unit = "USD/shares" if metric == "eps" else "USD"
        for item in company["facts"]["us-gaap"].get(tag, {}).get("units", {}).get(unit, []):
            if item["form"] not in ("10-K", "10-K/A") or not item.get("start"):
                continue
            start, end, filed = map(DAY, (item["start"], item["end"], item["filed"]))
            if not (2023 <= end.year <= 2026 and end <= filed <= cutoff and 345 <= (end-start).days <= 380):
                continue
            if not re.fullmatch(r"\d{10}-\d{2}-\d{6}", item["accn"]):
                raise ValueError("Bad accession")
            yield {"ticker": ticker, "metric": metric, "unit": unit, **{
                k: item[k] for k in ("form", "accn", "start", "end", "filed", "val")}}

def download(cik):
    url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
    req = urllib.request.Request(url, headers={
        "User-Agent": "Filing Lens Research edara.narendranath@gmail.com",
        "Accept": "application/json"})
    time.sleep(1.2)
    with urllib.request.urlopen(req, timeout=40) as resp:
        raw = resp.read()
    return json.loads(raw), {"source": url, "sha256": hashlib.sha256(raw).hexdigest()}

def build(cutoff):
    provenance, facts = {}, []
    for ticker, cik in ISSUERS.items():
        company, provenance[ticker] = download(cik)
        rows = list(extract(company, ticker, cutoff))
        if not rows:
            raise ValueError(f"Empty issuer {ticker}")
        facts.extend(rows)
        print(ticker, len(rows), sorted({f["metric"] for f in rows}))
    facts = [json.loads(s) for s in sorted({json.dumps(f,sort_keys=True) for f in facts})]
    return dict(asOf=cutoff.isoformat(), issuers=ISSUERS, tags=TAGS, sources=provenance, facts=facts)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--through", type=DAY, default=DAY("2026-11-30"))
    parser.add_argument("--output", type=Path, default=Path("candidate.json"))
    args = parser.parse_args()
    data = build(args.through)
    args.output.write_text(json.dumps(data, separators=(",", ":"), allow_nan=False)+"\n")
    print("Facts", len(data["facts"]))
