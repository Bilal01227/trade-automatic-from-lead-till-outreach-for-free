# TradeFlow — Free Lead-to-Outreach Automation

TradeFlow is a local-first B2B prospecting workspace that takes business leads from CSV import through cleaning, qualification, personalized outreach and follow-up tracking. It is designed to run without paid APIs or subscriptions.

## Features

- Import CSV and Excel lead lists with automatic column matching and manual mapping.
- Normalize websites and email addresses; deduplicate by email or company/domain.
- Score leads using transparent completeness and fit signals.
- Search, edit, segment and manage pipeline stages.
- Generate personalized first-touch, buyer enquiry and follow-up drafts.
- Export leads and campaign drafts to CSV.
- Track next follow-up dates and activity history.
- Optional SMTP sending through your own email provider, with explicit confirmation and a maximum 10-recipient batch.
- Local SQLite storage. No paid enrichment API, cloud database or external lead vendor is required.

## Run it

Requires Python 3.10 or newer.

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Open the local Streamlit address, normally http://localhost:8501. The database is created at data/tradeflow.db.

## Free internet-based lead discovery

TradeFlow includes an OpenStreetMap / Overpass discovery connector. In the app, open **Discover Leads**, enter a city or region, choose a radius and result limit, then save the results. It can optionally inspect the business's own public website for published contact details, but only where `robots.txt` allows the page. It does not guess email addresses or scrape search engines, LinkedIn, private directories, or sites that prohibit automated access.

For recurring local discovery, run this command and leave it running (or schedule it using Windows Task Scheduler / cron):

```bash
python -m tradeflow.worker --place "Houston, Texas, USA" --radius 15000 --limit 100 --every-hours 24 --enrich-websites
```

The worker deduplicates and saves directly into `data/tradeflow.db`. Replace the example location with your target market. OpenStreetMap coverage varies; this is not a complete worldwide directory. Attribute the data to [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). The public geocoder is subject to the [Nominatim usage policy](https://operations.osmfoundation.org/policies/nominatim/); TradeFlow caches geocoded places locally and makes one geocoding request per new place. Public data is not automatically permission to send marketing email; review applicable law and source terms. Email sending remains a separate, reviewed action.

## Official free registry search

Open **Discover Leads → Official business registries** to search:

- **Norway — Brønnøysund Register Centre:** open register API, no key. Search legal entities by name; records can include website, email, telephone, industry code and business address. Data is under Norway's NLOD 2.0 open-data licence.
- **Finland — PRH / Finnish Business Information System:** free daily-updated open data, no key. Basic company details are available; PRH notes that company emails and phone numbers are not supplied. Attribute PRH and follow CC BY 4.0 terms.
- **Global — GLEIF:** public Legal Entity Identifier records, no key. Covers LEI-registered entities only, not every company worldwide.
- **United Kingdom — Companies House:** requires a free API key from the official developer portal. Search results include company number, status, type and registered office.
- **United States — SEC EDGAR:** free public-company issuer index; requires an identifying User-Agent with a contact email. It covers SEC reporting issuers, not all US businesses.

You can also run searches from the terminal:

```bash
python -m tradeflow.registry_worker --provider "Norway — Brønnøysund" --query "industrial"
python -m tradeflow.registry_worker --provider "Finland — PRH" --query "machinery"
python -m tradeflow.registry_worker --provider "Global — GLEIF" --query "logistics"
python -m tradeflow.registry_worker --provider "United Kingdom — Companies House" --query "engineering"
python -m tradeflow.registry_worker --provider "United States — SEC EDGAR" --query "technology"

# Repeat a saved search once per day; leave running or use Task Scheduler/cron
python -m tradeflow.registry_worker --provider "Norway — Brønnøysund" --query "industrial" --every-hours 24
```

Add `--every-hours 24` to repeat a registry query daily while the process remains running. For Companies House, set `COMPANIES_HOUSE_API_KEY` in your environment. For SEC, set `SEC_USER_AGENT` to a value such as `TradeFlow/1.0 contact: you@example.com`. Do not put secrets into source control. Registry records are research starting points, not buying intent, verified contacts or permission to send marketing. The registry's own status and terms should be checked before use.

## Workflow

1. Find appropriate business prospects through public trade directories, exhibitor lists, business registries, referrals or your existing CRM. Export contacts you are entitled to use.
2. Import your CSV or Excel file and map columns.
3. Review records in Lead Desk, correct details and qualify prospects.
4. Generate personalized drafts in Campaign Studio and review each message.
5. Export drafts or optionally configure SMTP to send a small reviewed batch.
6. Track replies and follow-ups in Pipeline.

## Optional SMTP

Set these environment variables before launching Streamlit:

```bash
SMTP_HOST=smtp.example.com
SMTP_PORT=587
SMTP_USERNAME=you@example.com
SMTP_PASSWORD=your-app-password
SMTP_FROM=you@example.com
```

Use an app password where your provider supports it. Never commit credentials. SMTP sending is optional and disabled until all required variables are present. Test with your own address first and follow your provider's rate limits.

## Important limits and compliance

TradeFlow does not scrape private databases, bypass logins or CAPTCHAs, or claim that an email address is deliverable. Syntax validation is not inbox verification. Only contact business prospects when you have a lawful basis and are permitted by the source platform's terms. Respect privacy and anti-spam laws, include appropriate sender identification, and honor opt-outs. Opted-out contacts are excluded from campaign generation and sending.

## Data

Lead data stays in the local SQLite database. Back up data/tradeflow.db securely. The Settings page can permanently delete all local leads and activity.

## License

MIT License. Copyright (c) 2026 Bilal01227.
