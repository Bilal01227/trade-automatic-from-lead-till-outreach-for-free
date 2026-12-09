"""Run recurring local lead discovery without a paid service.

Example:
  python -m tradeflow.worker --place "Houston, Texas" --radius 15000 --limit 100 --every-hours 24
Keep this process running (or use your OS task scheduler). It stores leads in data/tradeflow.db.
"""
import argparse
import sqlite3
import time
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

from tradeflow.discovery import discover, extract_public_contacts
from tradeflow.core import clean, email_ok, score, site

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
            exists = conn.execute(
                "SELECT 1 FROM leads WHERE (email<>'' AND lower(email)=?) OR (email='' AND domain<>'' AND domain=? AND lower(company)=lower(?))",
                (r["email"], r["domain"], r["company"])
            ).fetchone()
            if exists:
                continue
            conn.execute(
                "INSERT INTO leads (company,contact,email,phone,website,domain,country,industry,product,source,notes,score,created) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (r["company"],r["contact"],r["email"],r["phone"],r["website"],r["domain"],
                 r["country"],r["industry"],r["product"],r["source"],r["notes"],r["score"],r["created"])
            )
            added += 1
        return added

def run(place, radius, limit, enrich):
    location, rows = discover(place, radius, limit)
    if enrich:
        for row in rows:
            if row.get("website") and not row.get("email"):
                try:
                    row.update({k: v for k, v in extract_public_contacts(row["website"]).items() if v})
                except Exception:
                    pass
    count = save(rows)
    print(f"{location['display_name']}: discovered {len(rows)}, added {count} new leads.")

def main():
    p = argparse.ArgumentParser(description="Free OpenStreetMap B2B lead discovery worker")
    p.add_argument("--place", required=True, help="City, region or place name")
    p.add_argument("--radius", type=int, default=10000, help="Search radius in metres (500–50000)")
    p.add_argument("--limit", type=int, default=100, help="Maximum leads per scan (1–300)")
    p.add_argument("--every-hours", type=float, default=0, help="Repeat interval; 0 runs once")
    p.add_argument("--enrich-websites", action="store_true", help="Extract publicly posted contacts where robots.txt allows")
    args = p.parse_args()
    while True:
        try:
            run(args.place, args.radius, args.limit, args.enrich_websites)
        except Exception as exc:
            print(f"Discovery error: {exc}")
        if args.every_hours <= 0:
            break
        time.sleep(max(1, args.every_hours) * 3600)

if __name__ == "__main__":
    main()
