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
