"""Public-only HTTP client for TradeFlow website enrichment.

Connections are pinned to a DNS-validated public IP to prevent private-network
access and DNS-rebinding between validation and connect. Redirects are limited
to the same hostname and HTTPS downgrades are rejected.
"""
from __future__ import annotations

import http.client
import ipaddress
import socket
import ssl
import urllib.error
from urllib.parse import urljoin, urlsplit, urlunsplit

DEFAULT_MAX_BYTES = 2_000_000
MAX_REDIRECTS = 3


def _normal_host(value: str) -> str:
    host = value.rstrip(".").lower()
    if not host or "%" in host:
        raise ValueError("URL host is invalid")
    try:
        return str(ipaddress.ip_address(host))
    except ValueError:
        try:
            return host.encode("idna").decode("ascii")
        except UnicodeError as exc:
            raise ValueError("URL hostname is invalid") from exc


def _validated_url(url: str):
    try:
        parsed = urlsplit(url)
        port = parsed.port
    except ValueError as exc:
        raise ValueError("URL is malformed") from exc
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Only absolute HTTP(S) URLs are permitted")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("Credentials in URLs are not permitted")
    if parsed.fragment:
        parsed = parsed._replace(fragment="")
    host = _normal_host(parsed.hostname)
    port = port or (443 if parsed.scheme == "https" else 80)
    if port not in {80, 443}:
        raise ValueError("Only standard HTTP and HTTPS ports are permitted")
    if (parsed.scheme == "https" and port != 443) or (parsed.scheme == "http" and port != 80):
        raise ValueError("URL scheme and port do not match")
    return parsed, host, port


def _resolve_public_ips(host: str, port: int) -> list[str]:
    try:
        literal = ipaddress.ip_address(host)
        addresses = [str(literal)]
    except ValueError:
        try:
            records = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        except OSError as exc:
            raise ValueError(f"Could not resolve public website host: {host}") from exc
        addresses = sorted({record[4][0] for record in records})
    if not addresses:
        raise ValueError(f"No address records found for website host: {host}")
    parsed_addresses = [ipaddress.ip_address(value) for value in addresses]
    if any(not address.is_global for address in parsed_addresses):
        raise ValueError("Website host resolves to a non-public IP address; request blocked")
    return addresses


class _PinnedHTTPConnection(http.client.HTTPConnection):
    def __init__(self, host: str, port: int, ip: str, timeout: int):
        super().__init__(host, port, timeout=timeout)
        self._pinned_ip = ip

    def connect(self) -> None:
        self.sock = socket.create_connection((self._pinned_ip, self.port), self.timeout)


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, host: str, port: int, ip: str, timeout: int, context: ssl.SSLContext):
        super().__init__(host, port, timeout=timeout, context=context)
        self._pinned_ip = ip

    def connect(self) -> None:
        raw_socket = socket.create_connection((self._pinned_ip, self.port), self.timeout)
        self.sock = self._context.wrap_socket(raw_socket, server_hostname=self.host)


def _connection(host: str, port: int, ip: str, timeout: int):
    if port == 443:
        return _PinnedHTTPSConnection(host, port, ip, timeout, ssl.create_default_context())
    return _PinnedHTTPConnection(host, port, ip, timeout)


def _check_redirect(current_url: str, next_url: str) -> str:
    current, current_host, _ = _validated_url(current_url)
    target_url = urljoin(current_url, next_url)
    target, target_host, _ = _validated_url(target_url)
    if current_host != target_host:
        raise ValueError("Cross-host website redirects are not followed")
    if current.scheme == "https" and target.scheme != "https":
        raise ValueError("HTTPS-to-HTTP redirects are blocked")
    return urlunsplit(target)


def safe_get(
    url: str,
    *,
    timeout: int = 20,
    headers: dict[str, str] | None = None,
    max_bytes: int = DEFAULT_MAX_BYTES,
) -> bytes:
    """GET a public URL without proxies, unsafe redirects, or unbounded reads."""
    if not 1 <= max_bytes <= 10_000_000:
        raise ValueError("max_bytes must be between 1 byte and 10 MB")
    current_url = url
    for redirect_count in range(MAX_REDIRECTS + 1):
        parsed, host, port = _validated_url(current_url)
        ips = _resolve_public_ips(host, port)
        path = urlunsplit(("", "", parsed.path or "/", parsed.query, ""))
        request_headers = {"User-Agent": "TradeFlow/1.0 (public website contact lookup)"}
        request_headers.update({k: v for k, v in (headers or {}).items() if k.lower() != "host"})
        host_header = f"[{host}]" if ":" in host else host
        request_headers["Host"] = host_header
        connection = None
        response = None
        last_error: OSError | None = None
        try:
            for ip in ips:
                try:
                    connection = _connection(host, port, ip, timeout)
                    connection.request("GET", path, headers=request_headers)
                    response = connection.getresponse()
                    break
                except OSError as exc:
                    last_error = exc
                    if connection is not None:
                        connection.close()
                    connection = None
            if response is None:
                raise urllib.error.URLError(last_error or "No reachable public address")
            if response.status in {301, 302, 303, 307, 308}:
                location = response.getheader("Location")
                if not location:
                    raise ValueError("Redirect response did not include a Location header")
                if redirect_count >= MAX_REDIRECTS:
                    raise ValueError("Website exceeded the redirect limit")
                current_url = _check_redirect(current_url, location)
                continue
            if response.status < 200 or response.status >= 300:
                raise urllib.error.HTTPError(
                    current_url, response.status, response.reason, response.headers, None
                )
            length = response.getheader("Content-Length")
            if length and int(length) > max_bytes:
                raise ValueError("Website response exceeds the configured size limit")
            payload = response.read(max_bytes + 1)
            if len(payload) > max_bytes:
                raise ValueError("Website response exceeds the configured size limit")
            return payload
        finally:
            if connection is not None:
                connection.close()
    raise ValueError("Website redirect limit exceeded")
