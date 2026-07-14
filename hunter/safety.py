import ipaddress
from collections.abc import Mapping
from urllib.parse import urlparse

BLOCKED_HOSTNAMES = {
    "localhost",
    "localhost.localdomain",
    "metadata.google.internal",
}

DROPPED_REQUEST_HEADERS = {
    "accept-encoding",
    "connection",
    "content-length",
    "host",
    "origin",
    "proxy-authorization",
    "referer",
    "set-cookie",
}

SENSITIVE_REQUEST_HEADERS = {
    "apikey",
    "api-key",
    "authorization",
    "cookie",
    "token",
    "x-api-key",
    "x-auth-token",
    "x-access-token",
    "x-csrf-token",
    "x-token",
}


def is_safe_http_url(url: str) -> bool:
    """Allow only public-looking HTTP(S) URLs before server-side requests."""
    try:
        parsed = urlparse(str(url))
    except Exception:
        return False

    if parsed.scheme not in {"http", "https"}:
        return False
    if not parsed.netloc or not parsed.hostname:
        return False

    hostname = parsed.hostname.strip().lower().rstrip(".")
    if hostname in BLOCKED_HOSTNAMES:
        return False
    if hostname.endswith((".localhost", ".local")):
        return False

    try:
        ip = ipaddress.ip_address(hostname.strip("[]"))
    except ValueError:
        return True

    return not any(
        (
            ip.is_private,
            ip.is_loopback,
            ip.is_link_local,
            ip.is_multicast,
            ip.is_reserved,
            ip.is_unspecified,
        )
    )


def sanitize_request_headers(
    headers: Mapping[str, object] | None,
    *,
    include_sensitive: bool = False,
) -> dict[str, str]:
    safe_headers: dict[str, str] = {}
    if not headers:
        return safe_headers

    for key, value in headers.items():
        if value is None:
            continue

        name = str(key).strip()
        lower_name = name.lower()
        if lower_name in DROPPED_REQUEST_HEADERS:
            continue
        if not include_sensitive and (
            lower_name in SENSITIVE_REQUEST_HEADERS
            or lower_name.endswith("token")
            or lower_name.endswith("-secret")
        ):
            continue

        safe_headers[name] = str(value)

    return safe_headers
