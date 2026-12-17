#!/usr/bin/env python3
"""DNS-pinned, redirect-safe HTTP fetching for public web pages."""
from __future__ import annotations

import http.client
import ipaddress
import socket
import ssl
from urllib.parse import urljoin, urlsplit, urlunsplit


class UnsafePublicURL(ValueError):
    """Raised when a URL could reach a local or non-public network."""


def _validated_host(url: str) -> tuple[str, str, int, str]:
    try:
        parsed = urlsplit(url)
        scheme = parsed.scheme.lower()
        if scheme not in {"http", "https"}:
            raise UnsafePublicURL("only HTTP and HTTPS URLs are allowed")
        if parsed.username is not None or parsed.password is not None:
            raise UnsafePublicURL("URL credentials are not allowed")
        host = parsed.hostname
        if not host:
            raise UnsafePublicURL("URL has no hostname")
        host = host.rstrip(".").lower()
        if host == "localhost" or host.endswith((".localhost", ".local", ".internal", ".lan")):
            raise UnsafePublicURL("local hostnames are not allowed")
        try:
            port = parsed.port or (443 if scheme == "https" else 80)
        except ValueError as exc:
            raise UnsafePublicURL("URL has an invalid port") from exc
        if not 1 <= port <= 65535:
            raise UnsafePublicURL("URL has an invalid port")
        path = urlunsplit(("", "", parsed.path or "/", parsed.query, ""))
        return scheme, host, port, path
    except UnsafePublicURL:
        raise
    except Exception as exc:
        raise UnsafePublicURL("invalid URL") from exc


def _resolve_public_addresses(host: str, port: int) -> list[str]:
    try:
        answers = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise UnsafePublicURL("hostname could not be resolved") from exc

    public: list[str] = []
    for answer in answers:
        raw = answer[4][0].split("%", 1)[0]
        try:
            address = ipaddress.ip_address(raw)
        except ValueError as exc:
            raise UnsafePublicURL("DNS returned an invalid address") from exc
        # Fail closed on mixed public/private DNS responses too.
        if not address.is_global:
            raise UnsafePublicURL("URL resolves to a non-public IP address")
        if raw not in public:
            public.append(raw)
    if not public:
        raise UnsafePublicURL("hostname has no public IP address")
    return public


class _PinnedHTTPConnection(http.client.HTTPConnection):
    def __init__(self, host: str, port: int, address: str, timeout: float):
        super().__init__(host, port, timeout=timeout)
        self.address = address

    def connect(self) -> None:
        self.sock = socket.create_connection(
            (self.address, self.port), self.timeout, self.source_address
        )


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, host: str, port: int, address: str, timeout: float):
        super().__init__(host, port, timeout=timeout, context=ssl.create_default_context())
        self.address = address

    def connect(self) -> None:
        raw = socket.create_connection(
            (self.address, self.port), self.timeout, self.source_address
        )
        if self._tunnel_host:
            self.sock = raw
            self._tunnel()
        self.sock = self._context.wrap_socket(raw, server_hostname=self.host)


def _request_once(url: str, timeout: float, max_bytes: int):
    scheme, host, port, path = _validated_host(url)
    addresses = _resolve_public_addresses(host, port)
    last_error = None
    host_header = f"[{host}]" if ":" in host else host
    if port not in (80, 443):
        host_header = f"{host_header}:{port}"

    for address in addresses:
        connection = (
            _PinnedHTTPSConnection(host, port, address, timeout)
            if scheme == "https"
            else _PinnedHTTPConnection(host, port, address, timeout)
        )
        try:
            connection.request("GET", path, headers={
                "Host": host_header,
                "User-Agent": "InfiniteIntelligence/1.0",
                "Accept": "text/html,text/plain,application/xhtml+xml,*/*;q=0.5",
                "Connection": "close",
            })
            response = connection.getresponse()
            body = response.read(max_bytes + 1)
            headers = {key.lower(): value for key, value in response.getheaders()}
            if len(body) > max_bytes:
                raise ValueError(f"response exceeded {max_bytes} bytes")
            return response.status, headers, body
        except Exception as exc:
            last_error = exc
        finally:
            connection.close()
    if last_error:
        raise last_error
    raise OSError("unable to connect to public host")


def fetch_public_url(url: str, *, timeout: float = 20,
                     max_bytes: int = 200_000, max_redirects: int = 5):
    """Fetch a public URL and pin each connection to its validated DNS IP.

    Redirects are resolved relative to the current URL, then independently
    revalidated. Proxy environment settings are intentionally ignored.
    Returns (status, headers, body, final_url).
    """
    if not isinstance(url, str) or not url.strip():
        raise UnsafePublicURL("URL must be non-empty text")
    current = url.strip()
    for count in range(max_redirects + 1):
        status, headers, body = _request_once(current, timeout, max_bytes)
        if status not in {301, 302, 303, 307, 308}:
            return status, headers, body, current
        location = headers.get("location")
        if not location:
            return status, headers, body, current
        if count >= max_redirects:
            raise ValueError("too many redirects")
        destination = urljoin(current, location)
        old_scheme = urlsplit(current).scheme.lower()
        new_scheme = urlsplit(destination).scheme.lower()
        if old_scheme == "https" and new_scheme != "https":
            raise UnsafePublicURL("HTTPS-to-HTTP redirects are not allowed")
        _validated_host(destination)
        current = destination
    raise ValueError("too many redirects")
