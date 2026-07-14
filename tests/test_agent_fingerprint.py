import asyncio

import pytest
from bs4 import BeautifulSoup

from hunter.agent import analyze_unknown_platform
from hunter.fingerprint import _detect_from_html, _extract_event_id, fingerprint_platform


def test_analyze_unknown_platform_handles_malformed_intercepted_rows():
    result = analyze_unknown_platform(
        "https://example.com/events/alpha1234/agenda",
        "<script src='https://cdn.sched.com/app.js'></script>",
        [
            None,
            {"url": "https://api.example.com/v1/events/alpha1234/sessions?limit=20"},
            {"headers": {"Authorization": "Bearer x"}},
        ],
    )

    assert result["platform"] == "sched"
    assert result["event_id"] == "alpha1234"
    assert result["confidence"] >= 65


def test_fingerprint_helpers_extract_known_platform_ids():
    soup = BeautifulSoup("<script src='https://sessionize.com/app.js'></script>", "html.parser")

    assert _detect_from_html(soup, "https://example.com") == "sessionize"
    assert (
        _extract_event_id(
            "sessionize",
            "https://sessionize.com/view/AbC123/view/Sessions",
            [],
        )
        == "AbC123"
    )


def test_fingerprint_rejects_non_http_urls_before_playwright():
    with pytest.raises(ValueError, match="public http"):
        asyncio.run(fingerprint_platform("file:///tmp/event.html"))
