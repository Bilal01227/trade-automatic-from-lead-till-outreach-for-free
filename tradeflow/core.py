import re
from urllib.parse import urlparse

def clean(value):
    if value is None:
        return ""
    try:
        import pandas as pd
        if pd.isna(value):
            return ""
    except (ImportError, TypeError, ValueError):
        pass
    return re.sub(r"\\s+", " ", str(value)).strip()

def email_ok(value):
    return bool(re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+", clean(value)))

def site(value):
    value=clean(value)
    if not value:
        return ""
    if not value.startswith(("http://","https://")):
        value="https://"+value
    parsed=urlparse(value)
    return "https://"+parsed.hostname.lower() if parsed.hostname and "." in parsed.hostname else ""

def score(lead):
    return min(100,15*bool(lead.get("company"))+25*email_ok(lead.get("email",""))+15*bool(lead.get("website"))+10*bool(lead.get("country"))+10*bool(lead.get("industry"))+10*bool(lead.get("product"))+10*bool(lead.get("contact"))+5*bool(lead.get("phone")))
