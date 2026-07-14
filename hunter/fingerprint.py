import asyncio
import re
from contextlib import suppress
from typing import Any

from bs4 import BeautifulSoup
from bs4.element import AttributeValueList
from playwright.async_api import async_playwright

from hunter.safety import is_safe_http_url, sanitize_request_headers

MAX_INTERCEPTED_REQUESTS = 200
MAX_CAPTURED_RESPONSES = 20
MAX_CAPTURED_JSON_CHARS = 500_000


PLATFORM_SIGNATURES = {
    "cvent": {
        "urls": ["cvent.com", "cventsites.com", "regonline.com", "core.cvent.com"],
        "scripts": ["cvent", "regonline"],
    },
    "swoogo": {
        "urls": ["swoogo.com"],
        "scripts": ["swoogo"],
    },
    "whova": {
        "urls": ["whova.com"],
        "scripts": ["whova"],
    },
    "eventsair": {
        "urls": ["eventsair.com", "eventsairhosted.com"],
        "scripts": ["eventsair"],
    },
    "sessionize": {
        "urls": ["sessionize.com"],
        "scripts": ["sessionize"],
    },
    "sched": {
        "urls": ["sched.com"],
        "scripts": ["sched"],
    },
    "bizzabo": {
        "urls": ["bizzabo.com"],
        "scripts": ["bizzabo"],
    },
    "hopin": {
        "urls": ["hopin.com"],
        "scripts": ["hopin"],
    },
    "eventbrite": {
        "urls": ["eventbrite.com"],
        "scripts": ["eventbrite"],
    },
    "luma": {
        "urls": ["lu.ma", "luma.events"],
        "scripts": ["luma"],
    },
    "hubilo": {
        "urls": ["hubilo.com"],
        "scripts": ["hubilo"],
    },
}

EVENT_ID_PATTERNS = {
    "cvent": [
        r"/event-([A-Za-z0-9\-]{30,})",
        r"/Event/([A-Za-z0-9\-]{10,})/",
    ],
    "swoogo": [
        r"swoogo\.com/([A-Za-z0-9\-_]+)",
    ],
    "whova": [
        r"/event/([A-Za-z0-9_]+)/",
        r"eventkey=([A-Za-z0-9_]+)",
    ],
    "eventsair": [
        r"/event[s]?/([A-Za-z0-9\-_]+)",
        r"eventId=([A-Za-z0-9\-_]+)",
    ],
    "sessionize": [
        r"/v2/([A-Za-z0-9]+)/view",
        r"sessionize\.com/(?:view|event)/([A-Za-z0-9]+)",
    ],
    "sched": [
        r"sched\.com/([A-Za-z0-9\-_]+)/",
    ],
    "bizzabo": [
        r"/events/([0-9]+)/",
        r"eventId=([0-9]+)",
    ],
    "luma": [
        r"lu\.ma/event/([A-Za-z0-9\-]+)",
        r"lu\.ma/([A-Za-z0-9\-]+)",
    ],
}


async def fingerprint_platform(url: str, *, capture_auth_headers: bool = False) -> dict:
    if not is_safe_http_url(url):
        raise ValueError("url must be a public http(s) URL")

    intercepted: list[dict[str, Any]] = []
    response_bodies: dict[str, str] = {}

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = None
        html = ""
        try:
            context = await browser.new_context(
                user_agent=(
                    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/122.0.0.0 Safari/537.36"
                ),
                viewport={"width": 1440, "height": 900},
            )
            page = await context.new_page()

            async def handle_request(request):
                if (
                    request.resource_type in ("xhr", "fetch")
                    and len(intercepted) < MAX_INTERCEPTED_REQUESTS
                    and is_safe_http_url(request.url)
                ):
                    intercepted.append(
                        {
                            "url": request.url,
                            "method": request.method,
                            "headers": sanitize_request_headers(
                                request.headers,
                                include_sensitive=capture_auth_headers,
                            ),
                            "post_data": request.post_data,
                        }
                    )

            async def handle_response(response):
                content_type = response.headers.get("content-type", "")
                if (
                    "json" in content_type
                    and response.status == 200
                    and len(response_bodies) < MAX_CAPTURED_RESPONSES
                    and is_safe_http_url(response.url)
                ):
                    with suppress(Exception):
                        body = await response.text()
                        if len(body) <= MAX_CAPTURED_JSON_CHARS:
                            response_bodies[response.url] = body

            page.on("request", handle_request)
            page.on("response", handle_response)

            try:
                await page.goto(url, wait_until="networkidle", timeout=30000)
            except Exception:
                with suppress(Exception):
                    await page.goto(url, wait_until="domcontentloaded", timeout=20000)
                    await asyncio.sleep(4)

            with suppress(Exception):
                html = await page.content()
        finally:
            if context:
                with suppress(Exception):
                    await context.close()
            with suppress(Exception):
                await browser.close()

    soup = BeautifulSoup(html, "html.parser")
    platform = _detect_from_html(soup, url)

    if platform == "unknown":
        platform = _detect_from_requests(intercepted)

    event_id = _extract_event_id(platform, url, intercepted)
    auth_headers = _extract_auth_headers(intercepted)

    return {
        "platform": platform,
        "event_id": event_id,
        "auth_headers": auth_headers,
        "intercepted_requests": intercepted,
        "response_bodies": response_bodies,
        "html": html,
        "url": url,
    }


def _detect_from_html(soup: BeautifulSoup, url: str) -> str:
    scripts = " ".join(_attr_to_text(s.get("src", "")) for s in soup.find_all("script"))
    links = " ".join(_attr_to_text(link.get("href", "")) for link in soup.find_all("link"))
    meta = " ".join(
        _attr_to_text(m.get("content", ""))
        for m in soup.find_all("meta")
        if _attr_to_text(m.get("name", "")).lower() in ("generator", "application-name")
    )
    combined = (scripts + links + meta + url).lower()

    for platform, sigs in PLATFORM_SIGNATURES.items():
        for sig in sigs["urls"] + sigs["scripts"]:
            if sig.lower() in combined:
                return platform
    return "unknown"


def _detect_from_requests(requests: list) -> str:
    for req in requests:
        req_url = str(req.get("url", "")).lower()
        for platform, sigs in PLATFORM_SIGNATURES.items():
            for sig in sigs["urls"]:
                if sig.lower() in req_url:
                    return platform
    return "unknown"


def _extract_event_id(platform: str, page_url: str, requests: list):
    if platform not in EVENT_ID_PATTERNS:
        return None

    patterns = EVENT_ID_PATTERNS[platform]
    candidates = [page_url] + [str(r.get("url", "")) for r in requests if isinstance(r, dict)]

    for candidate in candidates:
        for pattern in patterns:
            m = re.search(pattern, candidate, re.IGNORECASE)
            if m:
                val = m.group(1)
                if val.lower() not in ("api", "v1", "v2", "v3", "event", "events"):
                    return val
    return None


def _extract_auth_headers(requests: list) -> dict:
    auth_keys = {
        "authorization",
        "x-api-key",
        "x-auth-token",
        "x-access-token",
        "apikey",
        "api-key",
        "bearer",
        "token",
        "x-token",
    }
    found = {}
    for req in requests:
        for key, value in req.get("headers", {}).items():
            if key.lower() in auth_keys and key not in found:
                found[key] = value
    return found


def _attr_to_text(value: str | AttributeValueList | None) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, AttributeValueList):
        return " ".join(str(item) for item in value)
    return ""
