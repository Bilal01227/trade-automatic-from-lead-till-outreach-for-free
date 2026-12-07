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
