import re
from urllib.parse import urlparse

API_POSITIVE_SIGNALS = [
    (r"/api/", 10),
    (r"/v\d/", 8),
    (r"/v\d\.\d/", 8),
    (r"\.json", 7),
    (r"format=json", 7),
    (r"/graphql", 6),
    (r"/rest/", 6),
    (r"session", 5),
    (r"agenda", 5),
    (r"speaker", 5),
    (r"program", 4),
    (r"schedule", 4),
    (r"event", 3),
    (r"abstract", 3),
    (r"limit=", 2),
    (r"per_page=", 2),
]

API_NEGATIVE_SIGNALS = [
    (r"analytics", -15),
    (r"tracking", -15),
    (r"google-analytics", -20),
    (r"segment\.com", -20),
    (r"hotjar", -20),
    (r"sentry", -15),
    (r"facebook", -15),
    (r"twitter", -10),
    (r"cdn\.", -10),
    (r"\.css", -20),
    (r"\.js$", -20),
    (r"\.woff", -20),
    (r"\.png", -20),
    (r"\.jpg", -20),
    (r"\.svg", -20),
    (r"\.ico", -20),
]

GENERIC_EVENT_ID_PATTERNS = [
    r"/event[s]?/([A-Za-z0-9\-_]{4,60})/",
    r"/event[s]?/([A-Za-z0-9\-_]{4,60})\?",
    r"event[_-]?id=([A-Za-z0-9\-_]{4,60})",
    r"eventId=([A-Za-z0-9\-_]{4,60})",
    r"eventkey=([A-Za-z0-9\-_]{4,60})",
    r"/e/([A-Za-z0-9\-_]{6,60})/",
    r"/([A-Za-z0-9\-]{8,60})/sessions?",
    r"/([A-Za-z0-9\-]{8,60})/agenda",
    r"/([A-Za-z0-9\-]{8,60})/speakers?",
]

AUTH_HEADER_NAMES = {
    "authorization",
    "x-api-key",
    "x-auth-token",
    "x-access-token",
    "apikey",
    "api-key",
    "x-token",
    "token",
}


def analyze_unknown_platform(url: str, html: str, intercepted: list) -> dict:
    scored = []
    for req in intercepted or []:
        if not isinstance(req, dict):
            continue
        req_url = str(req.get("url", ""))
        score = _score_url(req_url)
        if score > 0:
            scored.append((score, req))
    scored.sort(key=lambda x: -x[0])

    top_endpoints = [req["url"] for _, req in scored[:10]]
    event_id = _extract_event_id([url] + top_endpoints)
    auth_headers = _extract_auth_headers(intercepted)

    base_url = None
    if top_endpoints:
        parsed = urlparse(top_endpoints[0])
        base_url = f"{parsed.scheme}://{parsed.netloc}"

    platform = _detect_platform(url, intercepted, html)
    confidence = _compute_confidence(platform, event_id, auth_headers, top_endpoints)

    return {
        "platform": platform,
        "event_id": event_id,
        "base_url": base_url,
        "api_endpoints": top_endpoints,
        "auth_headers": auth_headers,
        "confidence": confidence,
        "notes": _build_notes(scored, event_id, auth_headers),
    }


def _score_url(url: str) -> int:
    score = 0
    url_lower = str(url).lower()
    for pattern, weight in API_POSITIVE_SIGNALS:
        if re.search(pattern, url_lower):
            score += weight
    for pattern, weight in API_NEGATIVE_SIGNALS:
        if re.search(pattern, url_lower):
            score += weight
    return score


def _extract_event_id(candidates: list):
    skip = {"api", "v1", "v2", "v3", "event", "events", "session", "agenda"}
    for candidate in candidates:
        for pattern in GENERIC_EVENT_ID_PATTERNS:
            m = re.search(pattern, candidate, re.IGNORECASE)
            if m:
                val = m.group(1)
                if val.lower() not in skip:
                    return val
    return None


def _extract_auth_headers(intercepted: list) -> dict:
    found = {}
    for req in intercepted or []:
        if not isinstance(req, dict):
            continue
        for key, value in req.get("headers", {}).items():
            if key.lower() in AUTH_HEADER_NAMES and key not in found:
                found[key] = value
    return found


def _detect_platform(url: str, intercepted: list, html: str) -> str:
    from bs4 import BeautifulSoup

    from hunter.fingerprint import _detect_from_html, _detect_from_requests

    soup = BeautifulSoup(html or "", "html.parser")
    platform = _detect_from_html(soup, url)
    if platform == "unknown":
        platform = _detect_from_requests(intercepted)
    return platform


def _compute_confidence(platform, event_id, auth, endpoints) -> int:
    score = 0
    if platform != "unknown":
        score += 40
    if event_id:
        score += 25
    if auth:
        score += 15
    if len(endpoints) >= 3:
        score += 20
    elif len(endpoints) >= 1:
        score += 10
    return min(score, 100)


def _build_notes(scored, event_id, auth) -> str:
    parts = []
    if scored:
        parts.append(f"top candidate: {scored[0][1]['url'][:80]} (score: {scored[0][0]})")
    if not event_id:
        parts.append("no event_id found — probing intercepted URLs directly")
    if not auth:
        parts.append("no auth headers — likely public api")
    return " | ".join(parts) if parts else "heuristic analysis complete"
