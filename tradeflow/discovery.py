"""Free, rate-limited business discovery from OpenStreetMap / Overpass.

OpenStreetMap data is © OpenStreetMap contributors and is available under ODbL.
This module deliberately avoids search-engine scraping, login bypasses, CAPTCHA
bypasses, and email guessing. It only extracts contact details explicitly
published on a business's own website, subject to robots.txt.
"""
from __future__ import annotations

import json
import re
import time
import urllib.parse
import urllib.request
import urllib.robotparser
from html.parser import HTMLParser
from typing import Any
from pathlib import Path

from tradeflow.safe_http import safe_get

USER_AGENT = "TradeFlow/1.0 (local B2B research tool; respectful public-data client)"
NOMINATIM = "https://nominatim.openstreetmap.org/search"
GEOCODE_CACHE = Path("data/geocode_cache.json")
OVERPASS = (
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
)
EMAIL_RE = re.compile(r"(?i)(?<![\w.+-])[\w.+-]{1,64}@[\w.-]+\.[a-z]{2,24}(?![\w.-])")
PHONE_RE = re.compile(r"(?<!\w)(?:\+\d{1,3}[\s().-]?)?(?:\(?\d{2,5}\)?[\s().-]?){2,5}\d{2,5}(?!\w)")
CONTACT_PATHS = ("/contact", "/contact-us", "/about", "/about-us")
_ROBOTS_CACHE: dict[str, urllib.robotparser.RobotFileParser | None] = {}
_LAST_SITE_REQUEST: dict[str, float] = {}

class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

class _TextParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.text = []
        self.links = []
    def handle_data(self, data):
        if data.strip():
            self.text.append(data.strip())
    def handle_starttag(self, tag, attrs):
        if tag == "a":
            a = dict(attrs)
            href = a.get("href", "")
            if href:
                self.links.append(href)

def _get(url: str, timeout: int = 20, headers: dict[str, str] | None = None) -> bytes:
    return safe_get(
        url,
        timeout=timeout,
        headers={"User-Agent": USER_AGENT, **(headers or {})},
        max_bytes=2_000_000,
    )

def geocode(place: str) -> dict[str, Any]:
    # Persistent cache prevents repeat geocoding during scheduled discovery runs.
    key = place.strip().casefold()
    try:
        cache = json.loads(GEOCODE_CACHE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cache = {}
    if key in cache:
        return cache[key]
    url = NOMINATIM + "?" + urllib.parse.urlencode({
        "q": place, "format": "jsonv2", "limit": 1, "addressdetails": 1
    })
    data = json.loads(_get(url).decode("utf-8"))
    if not data:
        raise ValueError(f"Could not find a location for: {place}")
    item = data[0]
    result = {"lat": float(item["lat"]), "lon": float(item["lon"]),
              "display_name": item.get("display_name", place),
              "address": item.get("address", {})}
    GEOCODE_CACHE.parent.mkdir(parents=True, exist_ok=True)
    cache[key] = result
    GEOCODE_CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")
    return result

def _overpass_query(lat: float, lon: float, radius_m: int, limit: int) -> str:
    # Business-oriented OSM tags. Deliberately excludes broad residential/road data.
    selectors = [
        '["name"]["shop"]', '["name"]["office"]', '["name"]["craft"]',
        '["name"]["industrial"]', '["name"]["tourism"~"^(hotel|guest_house|hostel|attraction)$"]',
        '["name"]["amenity"~"^(marketplace|fuel|car_repair|car_rental|restaurant|cafe|bank|pharmacy|clinic|hospital)$"]'
    ]
    blocks = "\n".join(
        f'nwr(around:{radius_m},{lat},{lon}){selector};' for selector in selectors
    )
    return f'[out:json][timeout:35];({blocks});out center tags {limit};'

def discover(place: str, radius_m: int = 10000, limit: int = 100) -> tuple[dict, list[dict]]:
    if not 500 <= radius_m <= 50000:
        raise ValueError("Radius must be between 500 and 50,000 metres.")
    if not 1 <= limit <= 300:
        raise ValueError("Result limit must be between 1 and 300.")
    location = geocode(place)
    query = _overpass_query(location["lat"], location["lon"], radius_m, limit)
    payload = urllib.parse.urlencode({"data": query}).encode()
    last_error = None
    for endpoint in OVERPASS:
        try:
            req = urllib.request.Request(endpoint, data=payload, headers={
                "User-Agent": USER_AGENT, "Content-Type": "application/x-www-form-urlencoded"
            })
            opener = urllib.request.build_opener(_NoRedirectHandler)
            with opener.open(req, timeout=50) as response:
                raw = response.read(8_000_000)
            elements = json.loads(raw.decode("utf-8")).get("elements", [])
            break
        except Exception as exc:
            last_error = exc
            time.sleep(1.5)
    else:
        raise RuntimeError(f"OpenStreetMap Overpass is temporarily unavailable: {last_error}")

    country = location["address"].get("country", "")
    leads = []
    seen = set()
    for el in elements:
        tags = el.get("tags", {})
        name = tags.get("name", "").strip()
        if not name:
            continue
        website = tags.get("contact:website") or tags.get("website") or tags.get("url") or ""
        email = tags.get("contact:email") or tags.get("email") or ""
        phone = tags.get("contact:phone") or tags.get("phone") or ""
        category = next((tags.get(k) for k in ("shop", "office", "craft", "industrial", "amenity", "tourism") if tags.get(k)), "business")
        addr = ", ".join(x for x in [
            tags.get("addr:housenumber"), tags.get("addr:street"),
            tags.get("addr:city") or tags.get("addr:town") or tags.get("addr:village"),
            tags.get("addr:state"), tags.get("addr:country") or country
        ] if x)
        key = (name.casefold(), website.casefold() or addr.casefold())
        if key in seen:
            continue
        seen.add(key)
        leads.append({
            "company": name, "contact": "", "email": email, "phone": phone,
            "website": website, "country": tags.get("addr:country") or country,
            "industry": category.replace("_", " ").title(), "product": "",
            "source": "OpenStreetMap", "notes": f"OSM public business listing. {addr}".strip()
        })
        if len(leads) >= limit:
            break
    return location, leads

def _robots_allowed(root: str, target: str) -> bool:
    if root not in _ROBOTS_CACHE:
        robots_url = urllib.parse.urljoin(root, "/robots.txt")
        parser = urllib.robotparser.RobotFileParser()
        parser.set_url(robots_url)
        try:
            parser.parse(_get(robots_url, timeout=10).decode("utf-8", "replace").splitlines())
            _ROBOTS_CACHE[root] = parser
        except Exception:
            # Fail closed when robots policy cannot be checked.
            _ROBOTS_CACHE[root] = None
    parser = _ROBOTS_CACHE[root]
    return bool(parser and parser.can_fetch(USER_AGENT, target))

def extract_public_contacts(website: str) -> dict[str, str]:
    """Read a small number of same-domain public pages; no guessed addresses."""
    website = website.strip()
    if not website:
        return {}
    if not website.startswith(("https://", "http://")):
        website = "https://" + website
    parsed = urllib.parse.urlparse(website)
    if not parsed.hostname or "." not in parsed.hostname:
        return {}
    root = f"{parsed.scheme}://{parsed.netloc}"
    # A host is fetched no more than once every two seconds by this process.
    wait = 2.0 - (time.monotonic() - _LAST_SITE_REQUEST.get(root, 0.0))
    if wait > 0:
        time.sleep(wait)
    _LAST_SITE_REQUEST[root] = time.monotonic()
    found_emails, found_phones = [], []
    visited = set()
    for path in ("",) + CONTACT_PATHS:
        target = urllib.parse.urljoin(root, path)
        if target in visited or not _robots_allowed(root, target):
            continue
        visited.add(target)
        try:
            raw = _get(target, timeout=12, headers={"Accept": "text/html"})
            html = raw.decode("utf-8", "replace")
        except Exception:
            continue
        parser = _TextParser()
        try:
            parser.feed(html)
        except Exception:
            pass
        text = "\n".join(parser.text)
        for href in parser.links:
            if href.lower().startswith("mailto:"):
                found_emails.append(href[7:].split("?")[0].strip())
            elif href.lower().startswith("tel:"):
                found_phones.append(href[4:].strip())
        found_emails.extend(EMAIL_RE.findall(text))
        found_phones.extend(PHONE_RE.findall(text))
        # One-second pause between pages/domains to avoid hammering small sites.
        time.sleep(1.0)
    email = next((x.lower() for x in found_emails if EMAIL_RE.fullmatch(x.strip())), "")
    phone = next((re.sub(r"\s+", " ", x).strip() for x in found_phones if len(re.sub(r"\D", "", x)) >= 7), "")
    return {"email": email, "phone": phone}
