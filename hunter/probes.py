from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

import requests
import yaml

from hunter.safety import is_safe_http_url, sanitize_request_headers

MAX_RESPONSE_CHARS = 1_000_000
MAX_INTERCEPTED_PROBES = 50


def load_patterns() -> dict:
    p = Path(__file__).parent / "patterns.yaml"
    with open(p, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def probe_known_platform(
    platform: str,
    event_id: str,
    base_url: str,
    headers: dict | None = None,
    include_sensitive_headers: bool = False,
) -> list:
    patterns = load_patterns()
    if platform not in patterns.get("platforms", {}):
        return []

    config = patterns["platforms"][platform]
    results = []
    hdrs = sanitize_request_headers(
        headers,
        include_sensitive=include_sensitive_headers,
    )
    event_origin = _origin(base_url)

    for endpoint in config.get("endpoints", []):
        path = endpoint["path"]
        endpoint_type = endpoint.get("type", "unknown")

        path = path.replace("{event_id}", event_id or "")
        path = path.replace("{event_domain}", event_origin or "")
        path = path.replace("{event_slug}", event_id or "")

        if path.startswith("http"):
            full_url = path
        else:
            api_base = config["base_url"].replace("{event_domain}", event_origin or "")
            full_url = api_base + path

        if not event_id and "{event_id}" in full_url:
            continue

        result = _fetch(full_url, hdrs, f"known:{endpoint_type}")
        if result:
            results.append(result)

    return results


def probe_intercepted(
    intercepted: list,
    *,
    include_sensitive_headers: bool = False,
    max_requests: int = MAX_INTERCEPTED_PROBES,
) -> list:
    results = []
    seen = set()

    patterns = load_patterns()
    variant_params = patterns.get(
        "probe_variants",
        [
            "filter=all",
            "include=all",
            "status=all",
            "showHidden=true",
            "includeHidden=true",
            "published=all",
            "visibility=all",
            "limit=1000",
            "per_page=500",
        ],
    )

    api_calls = [
        r for r in intercepted if isinstance(r, dict) and _is_api_call(str(r.get("url", "")))
    ][: max(0, max_requests)]

    for req in api_calls:
        original_url = str(req["url"])
        headers = sanitize_request_headers(
            req.get("headers", {}),
            include_sensitive=include_sensitive_headers,
        )

        if original_url not in seen:
            seen.add(original_url)
            result = _fetch(original_url, headers, "original")
            if result:
                results.append(result)

        for variant_url in _generate_variants(original_url, variant_params):
            if variant_url in seen:
                continue
            seen.add(variant_url)
            result = _fetch(variant_url, headers, "variant")
            if result:
                results.append(result)

    return results


def _is_api_call(url: str) -> bool:
    if not is_safe_http_url(url):
        return False

    skip_exts = [
        ".js",
        ".css",
        ".png",
        ".jpg",
        ".jpeg",
        ".svg",
        ".woff",
        ".woff2",
        ".ico",
        ".gif",
        ".mp4",
        ".webp",
    ]
    skip_domains = [
        "google-analytics",
        "analytics",
        "segment",
        "hotjar",
        "sentry",
        "facebook",
        "twitter",
        "cdn.",
        "datadog",
        "intercom",
        "zendesk",
        "hubspot",
        "newrelic",
    ]
    parsed = urlparse(url)
    url_lower = url.lower()
    path_lower = parsed.path.lower()
    if any(path_lower.endswith(e) for e in skip_exts):
        return False
    if any(d in url_lower for d in skip_domains):
        return False
    return True


def _fetch(url: str, headers: dict, variant_type: str):
    if not is_safe_http_url(url):
        return None

    try:
        resp = requests.get(url, headers=headers, timeout=12)
        if resp.status_code == 200:
            content_type = resp.headers.get("content-type", "")
            text = resp.text.strip()
            if len(text) > MAX_RESPONSE_CHARS:
                return None
            if "json" in content_type or text.startswith(("{", "[")):
                try:
                    return {
                        "endpoint": url,
                        "variant": variant_type,
                        "data": resp.json(),
                        "status": resp.status_code,
                    }
                except ValueError:
                    pass
    except requests.RequestException:
        pass
    return None


def _generate_variants(url: str, variant_params: list) -> list:
    variants = []
    parsed = urlparse(url)
    original_params = parse_qsl(parsed.query, keep_blank_values=True)

    for param in variant_params:
        key, sep, value = str(param).partition("=")
        if not key:
            continue
        next_params = [(k, v) for k, v in original_params if k != key]
        next_params.append((key, value if sep else ""))
        variants.append(urlunparse(parsed._replace(query=urlencode(next_params))))

    pagination_keys = {"page", "offset", "skip", "from", "start"}
    stripped_params = [(k, v) for k, v in original_params if k not in pagination_keys]
    stripped = urlunparse(parsed._replace(query=urlencode(stripped_params)))
    if stripped != url and stripped not in variants:
        variants.append(stripped)

    return [variant for variant in variants if is_safe_http_url(variant)]


def _origin(url: str | None) -> str | None:
    if not url:
        return None
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return None
    return f"{parsed.scheme}://{parsed.netloc}"
