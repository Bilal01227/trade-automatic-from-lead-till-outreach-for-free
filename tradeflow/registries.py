"""Official, free business registry connectors for TradeFlow.

The adapters normalize registry records into TradeFlow lead rows. Registry records
are not proof that a company wants to buy or sell; they are research leads.
"""
from __future__ import annotations

import base64
import json
import os
import re
import time
import urllib.parse
import urllib.request
from typing import Any

from tradeflow.core import clean

UA = "TradeFlow/1.0 (+https://github.com/Bilal01227/trade-automatic-from-lead-till-outreach-for-free)"
SEC_TICKERS = "https://www.sec.gov/files/company_tickers.json"
BRREG = "https://data.brreg.no/enhetsregisteret/api/enheter"
PRH = "https://avoindata.prh.fi/opendata-ytj-api/v3/companies"
GLEIF = "https://api.gleif.org/api/v1/lei-records"
COMPANIES_HOUSE = "https://api.company-information.service.gov.uk/search/companies"

def _get_json(url: str, headers: dict[str, str] | None = None, timeout: int = 25) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.loads(response.read(8_000_000).decode("utf-8"))

def _address(value: Any) -> str:
    if isinstance(value, dict):
        parts = []
        for key in ("address", "adresse", "addressLines", "streetAddress"):
            candidate = value.get(key)
            if isinstance(candidate, list):
                parts.extend(clean(x) for x in candidate if clean(x))
            elif clean(candidate):
                parts.append(clean(candidate))
        for key in ("street", "streetName", "buildingNumber", "postalCode", "postCode",
                    "addressLocality", "city", "postTown", "locality", "address_line_1", "address_line_2", "postal_code", "postnummer", "poststed", "land", "region", "country", "countryName"):
            item = value.get(key)
            if isinstance(item, list):
                parts.extend(clean(x) for x in item if clean(x))
            elif clean(item):
                parts.append(clean(item))
        if value.get("postOffices"):
            parts.extend(clean(x.get("city", "")) for x in value["postOffices"]
                         if isinstance(x, dict) and clean(x.get("city", "")))
        return ", ".join(dict.fromkeys(x for x in parts if x))
    if isinstance(value, list):
        return ", ".join(result for result in (_address(x) for x in value) if result)
    return clean(value)

def _row(company: str, country: str, source: str, **kwargs: Any) -> dict:
    return {
        "company": clean(company), "contact": "", "email": clean(kwargs.get("email", "")).lower(),
        "phone": clean(kwargs.get("phone", "")), "website": clean(kwargs.get("website", "")),
        "country": clean(country), "industry": clean(kwargs.get("industry", "")),
        "product": "", "source": source, "notes": clean(kwargs.get("notes", "")),
    }

def search_brreg(query: str, limit: int = 100) -> list[dict]:
    """Norway: Brønnøysund Register Centre open data, no key."""
    params = urllib.parse.urlencode({"navn": query, "size": min(limit, 100), "page": 0, "konkurs": "false"})
    data = _get_json(BRREG + "?" + params, {"Accept": "application/vnd.brreg.enhetsregisteret.enhet.v2+json"})
    entities = data.get("_embedded", {}).get("enheter", [])
    rows = []
    for x in entities[:limit]:
        address = x.get("forretningsadresse") or x.get("postadresse") or {}
        codes = x.get("naeringskode1") or {}
        rows.append(_row(
            x.get("navn", ""), "Norway", "Brønnøysund Register Centre",
            email=x.get("epostadresse", ""), phone=x.get("telefon", ""),
            website=x.get("hjemmeside", ""), industry=codes.get("beskrivelse", ""),
            notes="Norwegian organisation number: " + clean(x.get("organisasjonsnummer", "")) +
                  ". Business address: " + _address(address) +
                  ". Employees: " + clean(x.get("antallAnsatte", "")) +
                  ". Registry status must be checked before relying on this record."
        ))
    return rows

def search_prh(query: str, limit: int = 100) -> list[dict]:
    """Finland: PRH / Finnish Business Information System open data, no key."""
    params = urllib.parse.urlencode({"name": query, "page": 1})
    data = _get_json(PRH + "?" + params)
    companies = data.get("companies", data.get("results", []))
    rows = []
    for x in companies[:limit]:
        names = x.get("names") or []
        current_names = [n for n in names if isinstance(n, dict) and n.get("version") == 1]
        name = current_names[0].get("name", "") if current_names else (names[0].get("name", "") if names else "")
        business_id = x.get("businessId") or {}
        if isinstance(business_id, dict):
            business_id = business_id.get("value", "")
        address = x.get("addresses") or []
        main_line = x.get("mainBusinessLine") or {}
        descriptions = main_line.get("descriptions", []) if isinstance(main_line, dict) else []
        industry = next((d.get("description", "") for d in descriptions if d.get("languageCode") == "3"),
                        main_line.get("type", "") if isinstance(main_line, dict) else "")
        website = (x.get("website") or {}).get("url", "") if isinstance(x.get("website"), dict) else ""
        rows.append(_row(
            name, "Finland", "Finnish PRH Open Data", website=website, industry=industry,
            notes="Finnish Business ID: " + clean(business_id) +
                  ". Trade register status: " + clean(x.get("tradeRegisterStatus", "")) +
                  ". Business ID status: " + clean(x.get("status", "")) +
                  ". Registered address: " + _address(address) +
                  ". Source: Finnish Patent and Registration Office (PRH), CC BY 4.0."
        ))
    return rows

def search_gleif(query: str, limit: int = 100) -> list[dict]:
    """International: GLEIF Legal Entity Identifier public register, no key."""
    params = urllib.parse.urlencode({
        "filter[entity.legalName]": query, "page[number]": 1, "page[size]": min(limit, 200)
    })
    data = _get_json(GLEIF + "?" + params, {"Accept": "application/vnd.api+json"})
    rows = []
    for item in data.get("data", [])[:limit]:
        attr = item.get("attributes", {})
        entity = attr.get("entity", {})
        legal = entity.get("legalName", {})
        address = entity.get("legalAddress") or {}
        rows.append(_row(
            legal.get("name", ""), entity.get("jurisdiction", ""), "GLEIF Global LEI Register",
            notes="Legal Entity Identifier: " + clean(item.get("id", "")) +
                  ". Entity status: " + clean(entity.get("status", "")) +
                  ". Registration status: " + clean(attr.get("registration", {}).get("status", "")) +
                  ". Legal address: " + _address(address) +
                  ". LEI coverage includes entities that have an LEI; it is not a complete company register."
        ))
    return rows

def search_companies_house(query: str, limit: int = 100, api_key: str = "") -> list[dict]:
    """UK: Companies House public API. Requires a free user-created API key."""
    key = api_key or os.getenv("COMPANIES_HOUSE_API_KEY", "")
    if not key:
        raise ValueError("Companies House requires a free API key. Add COMPANIES_HOUSE_API_KEY in your environment.")
    params = urllib.parse.urlencode({"q": query, "items_per_page": min(limit, 100), "start_index": 0})
    token = base64.b64encode((key + ":").encode()).decode()
    data = _get_json(COMPANIES_HOUSE + "?" + params, {"Authorization": "Basic " + token})
    rows = []
    for x in data.get("items", [])[:limit]:
        address = x.get("address", {})
        rows.append(_row(
            x.get("title", ""), "United Kingdom", "UK Companies House",
            industry=", ".join(x.get("sic_codes", []) or []),
            notes="Company number: " + clean(x.get("company_number", "")) +
                  ". Status: " + clean(x.get("company_status", "")) +
                  ". Company type: " + clean(x.get("company_type", "")) +
                  ". Registered office: " + _address(address) +
                  ". Registry profile: https://find-and-update.company-information.service.gov.uk/company/" +
                  urllib.parse.quote(clean(x.get("company_number", "")))
        ))
    return rows

def search_sec(query: str, limit: int = 100, user_agent: str = "") -> list[dict]:
    """US: SEC's free public-company ticker/CIK index. Not a full US business registry."""
    contact_ua = user_agent or os.getenv("SEC_USER_AGENT", "")
    if not re.search(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", contact_ua):
        raise ValueError("SEC requires an identifying User-Agent with a contact email. Set SEC_USER_AGENT='TradeFlow/1.0 contact: you@example.com'.")
    data = _get_json(SEC_TICKERS, {"User-Agent": contact_ua})
    q = query.casefold()
    rows = []
    for x in data.values():
        name = clean(x.get("title", ""))
        if q not in name.casefold():
            continue
        cik = str(x.get("cik_str", "")).zfill(10)
        rows.append(_row(
            name, "United States", "SEC EDGAR Public Issuer Index",
            notes="SEC Central Index Key (CIK): " + cik +
                  ". Ticker: " + clean(x.get("ticker", "")) +
                  ". Exchange: " + clean(x.get("exchange", "")) +
                  ". SEC issuer records cover reporting entities, not all US businesses. " +
                  "Research filings: https://www.sec.gov/edgar/browse/?CIK=" + cik
        ))
        if len(rows) >= limit:
            break
    return rows

PROVIDERS = {
    "Norway — Brønnøysund": search_brreg,
    "Finland — PRH": search_prh,
    "Global — GLEIF": search_gleif,
    "United Kingdom — Companies House": search_companies_house,
    "United States — SEC EDGAR": search_sec,
}

def search_registry(provider: str, query: str, limit: int = 100,
                    api_key: str = "", user_agent: str = "") -> list[dict]:
    if not query.strip():
        raise ValueError("Enter a company name or search term.")
    if not 1 <= limit <= 100:
        raise ValueError("Choose between 1 and 100 results.")
    if provider == "United Kingdom — Companies House":
        return search_companies_house(query, limit, api_key)
    if provider == "United States — SEC EDGAR":
        return search_sec(query, limit, user_agent)
    try:
        fn = PROVIDERS[provider]
    except KeyError:
        raise ValueError("Unknown registry provider.")
    return fn(query, limit)
