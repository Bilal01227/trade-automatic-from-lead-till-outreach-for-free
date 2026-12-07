from tradeflow.core import clean, email_ok, site, score

def test_email_syntax():
    assert email_ok("sales@example.com")
    assert not email_ok("bad-email")
    assert not email_ok("sales@example")

def test_website_normalization():
    assert site("example.com") == "https://example.com"
    assert site("") == ""

def test_score():
    assert score({"company":"Acme"}) > 0
    lead={"company":"Acme","contact":"Alex","email":"a@acme.com","phone":"123","website":"https://acme.com","country":"US","industry":"Machinery","product":"Pumps"}
    assert score(lead) == 100

def test_clean():
    assert clean("  ACME   Trading  ") == "ACME Trading"
    assert clean(None) == ""


def test_osm_query_is_bounded_and_business_focused():
    from tradeflow.discovery import _overpass_query
    query = _overpass_query(29.7, -95.4, 10000, 100)
    assert "[out:json]" in query
    assert "around:10000,29.7,-95.4" in query
    assert '["name"]["shop"]' in query
    assert "out center tags 100" in query


def test_registry_provider_validation():
    from tradeflow.registries import search_registry
    import pytest
    with pytest.raises(ValueError):
        search_registry("not-a-provider", "widgets")

def test_registry_search_requires_query():
    from tradeflow.registries import search_registry
    import pytest
    with pytest.raises(ValueError):
        search_registry("Global — GLEIF", "  ")

def test_registry_address_normalization():
    from tradeflow.registries import _address
    assert "London" in _address({"addressLocality": "London", "postalCode": "SW1A"})


def test_registry_address_handles_nested_address_lines():
    from tradeflow.registries import _address
    result = _address({"addressLines": ["10 Downing Street"], "city": "London", "country": "GB"})
    assert "10 Downing Street" in result
    assert "London" in result
    assert "GB" in result

def test_registry_providers_are_listed():
    from tradeflow.registries import PROVIDERS
    assert "Norway — Brønnøysund" in PROVIDERS
    assert "Finland — PRH" in PROVIDERS
    assert "Global — GLEIF" in PROVIDERS
    assert "United Kingdom — Companies House" in PROVIDERS
    assert "United States — SEC EDGAR" in PROVIDERS
