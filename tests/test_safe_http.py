import socket

import pytest

from tradeflow.safe_http import _check_redirect, _resolve_public_ips, _validated_url


def test_url_validation_rejects_local_and_credential_urls():
    for url in (
        "file:///etc/passwd",
        "http://user:pass@example.com/",
        "http://127.0.0.1/",
        "http://example.com:8080/",
    ):
        with pytest.raises(ValueError):
            parsed, host, port = _validated_url(url)
            if host == "127.0.0.1":
                _resolve_public_ips(host, port)


def test_url_validation_accepts_standard_https():
    parsed, host, port = _validated_url("https://example.com/contact")
    assert parsed.scheme == "https"
    assert host == "example.com"
    assert port == 443


def test_dns_resolution_rejects_private_addresses(monkeypatch):
    def private_result(*args, **kwargs):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.5", 443))]

    monkeypatch.setattr(socket, "getaddrinfo", private_result)
    with pytest.raises(ValueError, match="non-public"):
        _resolve_public_ips("website.example", 443)


def test_redirects_must_stay_same_host_and_cannot_downgrade():
    assert _check_redirect("http://example.com/a", "/contact") == "http://example.com/contact"
    with pytest.raises(ValueError, match="Cross-host"):
        _check_redirect("https://example.com/", "https://other.example/")
    with pytest.raises(ValueError, match="HTTPS-to-HTTP"):
        _check_redirect("https://example.com/", "http://example.com/")
