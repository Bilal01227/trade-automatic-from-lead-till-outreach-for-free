# TradeFlow — Free Lead-to-Outreach Workspace

A local-first, zero-paid-API B2B prospecting workspace. Import trade leads from CSV, clean and deduplicate them, score and segment prospects, generate personalized outreach, manage follow-ups, and optionally send compliant emails through your own SMTP account.

## What it does

- **Import** CSV/XLSX-exported lead lists with flexible column mapping and safe deduplication.
- **Clean** company names, websites, domains, emails, countries, and contact fields.
- **Qualify** leads with transparent fit signals and a configurable 0–100 score.
- **Segment** by country, industry, status, score, and campaign.
- **Personalize** first-touch and follow-up messages with company/contact fields.
- **Track** pipeline stages, notes, next follow-up dates, and opt-outs in local SQLite.
- **Export** filtered leads and outreach drafts to CSV.
- **Optional email sending** using your own SMTP credentials. No paid API is required. Sending is disabled until configured and requires a deliberate confirmation.

## Important boundaries

TradeFlow does not scrape behind logins, bypass CAPTCHAs, harvest private data, or claim that an email address is deliverable merely because its syntax is valid. Import contacts you are entitled to contact and follow applicable privacy, anti-spam, and trade-platform terms. Honor opt-outs immediately. The app defaults to draft-first outreach; SMTP sending is optional.

## Run locally

Python 3.10+ is recommended.

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Open the local URL printed by Streamlit (normally http://localhost:8501). Data is stored in `data/tradeflow.db` on your machine.

## Workflow

1. Find B2B prospects using public trade directories, exhibitor lists, business registries, referrals, or your existing CRM. Export only information you are permitted to use.
2. Import the CSV in **Lead Import**. Map columns if the headers are unusual.
3. Review **Lead Desk**, correct missing data, set industry/country, and qualify prospects.
4. Open **Campaign Studio**, choose a segment and template, then generate drafts.
5. Review every message. Export drafts or use SMTP after configuring it and confirming compliance.
6. Track replies and schedule follow-ups in **Pipeline**.

## CSV format

The importer recognizes common headers such as `company`, `company_name`, `business`, `name`, `contact`, `first_name`, `last_name`, `email`, `email_address`, `website`, `domain`, `country`, `industry`, `product`, `source`, and `notes`. Unknown headers can be mapped manually.

## SMTP (optional)

Set environment variables before launching the app:

```bash
# Example only — use credentials/app-password from your mail provider.
SMTP_HOST=smtp.example.com
SMTP_PORT=587
SMTP_USERNAME=you@example.com
SMTP_PASSWORD=your-app-password
SMTP_FROM=you@example.com
SMTP_USE_TLS=true
```

Never commit credentials. Use a dedicated sender identity, test with your own address first, keep volume low, and follow your provider's sending limits. TradeFlow does not send automatically on import. A user must select recipients and confirm each send batch in the UI.

## Data and privacy

All lead data remains in the local SQLite database unless you export it or configure your own SMTP delivery. Back up `data/tradeflow.db` securely. Use **Settings → Delete local database** only when you intentionally want to erase the local lead store.

## Project structure

- `app.py` — Streamlit interface and workflow
- `tradeflow/db.py` — SQLite storage and migrations
- `tradeflow/logic.py` — normalization, scoring, templates, CSV utilities
- `tradeflow/mailer.py` — optional SMTP delivery
- `tests/` — core logic tests

## License

MIT. See `LICENSE`.