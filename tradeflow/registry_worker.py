"""Search official free business registries and save results to TradeFlow.

Examples:
  python -m tradeflow.registry_worker --provider "Norway — Brønnøysund" --query "industrial"
  python -m tradeflow.registry_worker --provider "Global — GLEIF" --query "logistics"
  python -m tradeflow.registry_worker --provider "United Kingdom — Companies House" --query "engineering"
"""
import argparse
import os
import sqlite3
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

from tradeflow.registries import PROVIDERS, search_registry
from tradeflow.core import clean, score, site

DB = Path("data/tradeflow.db")

def save(rows):
    DB.parent.mkdir(exist_ok=True)
    with sqlite3.connect(DB) as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS leads(
            id INTEGER PRIMARY KEY,company TEXT,contact TEXT,email TEXT,phone TEXT,website TEXT,
            domain TEXT,country TEXT,industry TEXT,product TEXT,source TEXT,notes TEXT,
            status TEXT DEFAULT 'New',score INTEGER DEFAULT 0,next_followup TEXT DEFAULT '',
            optout INTEGER DEFAULT 0,created TEXT)""")
        added = 0
        for raw in rows:
            r = {k: clean(raw.get(k, "")) for k in [
                "company","contact","email","phone","website","country","industry","product","source","notes"
            ]}
            r["email"] = r["email"].lower()
            r["website"] = site(r["website"])
            r["domain"] = urlparse(r["website"]).hostname if r["website"] else ""
            r["score"] = score(r)
            r["created"] = date.today().isoformat()
            duplicate = conn.execute(
                "SELECT 1 FROM leads WHERE lower(company)=lower(?) AND lower(country)=lower(?)",
                (r["company"], r["country"])
            ).fetchone()
            if duplicate:
                continue
            conn.execute(
                "INSERT INTO leads (company,contact,email,phone,website,domain,country,industry,product,source,notes,score,created) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (r["company"],r["contact"],r["email"],r["phone"],r["website"],r["domain"],
                 r["country"],r["industry"],r["product"],r["source"],r["notes"],r["score"],r["created"])
            )
            added += 1
        return added

def main():
    p = argparse.ArgumentParser(description="Search free official business registries")
    p.add_argument("--provider", required=True, choices=list(PROVIDERS))
    p.add_argument("--query", required=True)
    p.add_argument("--limit", type=int, default=50)
    p.add_argument("--api-key", default=os.getenv("COMPANIES_HOUSE_API_KEY", ""))
    p.add_argument("--sec-user-agent", default=os.getenv("SEC_USER_AGENT", ""))
    p.add_argument("--every-hours", type=float, default=0,
                   help="Repeat the same registry search at this interval; 0 runs once")
    args = p.parse_args()
    while True:
        try:
            rows = search_registry(args.provider, args.query, args.limit, args.api_key, args.sec_user_agent)
            added = save(rows)
            print(f"{args.provider}: found {len(rows)} records; saved {added} new leads.")
        except Exception as exc:
            print(f"Registry search failed: {exc}")
        if args.every_hours <= 0:
            break
        import time
        time.sleep(max(1, args.every_hours) * 3600)

if __name__ == "__main__":
    main()
