from types import SimpleNamespace

import pytest
import requests

from hunter import probes


class FakeResponse:
    def __init__(self, payload, *, status_code=200, content_type="application/json"):
        self._payload = payload
        self.status_code = status_code
        self.headers = {"content-type": content_type}
        self.text = payload if isinstance(payload, str) else '{"ok": true}'

    def json(self):
        if isinstance(self._payload, Exception):
            raise self._payload
        if isinstance(self._payload, str):
            return {"raw": self._payload}
        return self._payload


def test_probe_intercepted_skips_unsafe_and_strips_sensitive_headers(monkeypatch):
    calls = []

    def fake_get(url, headers, timeout):
        calls.append(SimpleNamespace(url=url, headers=headers, timeout=timeout))
        return FakeResponse({"items": [{"id": "1"}]})

    monkeypatch.setattr(probes.requests, "get", fake_get)

    intercepted = [
        {"url": "http://127.0.0.1/api/secrets", "headers": {"Authorization": "Bearer x"}},
        {"url": "https://cdn.example.com/app.js", "headers": {}},
        {
            "url": "https://api.example.com/events?page=2",
            "headers": {
                "Authorization": "Bearer x",
                "Cookie": "session=x",
                "Accept": "application/json",
            },
        },
    ]

    results = probes.probe_intercepted(intercepted)

    assert results
    assert all(call.url.startswith("https://api.example.com/events") for call in calls)
    assert all("Authorization" not in call.headers for call in calls)
    assert all("Cookie" not in call.headers for call in calls)
    assert all(call.headers["Accept"] == "application/json" for call in calls)


def test_probe_intercepted_keeps_sensitive_headers_only_when_opted_in(monkeypatch):
    calls = []

    def fake_get(url, headers, timeout):
        calls.append(headers)
        return FakeResponse({"items": []})

    monkeypatch.setattr(probes.requests, "get", fake_get)

    probes.probe_intercepted(
        [{"url": "https://api.example.com/events", "headers": {"Authorization": "Bearer x"}}],
        include_sensitive_headers=True,
    )

    assert calls
    assert calls[0]["Authorization"] == "Bearer x"


def test_fetch_rejects_bad_json_and_oversized_bodies(monkeypatch):
    monkeypatch.setattr(
        probes.requests,
        "get",
        lambda *args, **kwargs: FakeResponse(ValueError("bad json")),
    )
    assert probes._fetch("https://api.example.com/events", {}, "original") is None

    monkeypatch.setattr(
        probes.requests,
        "get",
        lambda *args, **kwargs: FakeResponse("{" + ("x" * 1_000_001), content_type="text/plain"),
    )
    assert probes._fetch("https://api.example.com/events", {}, "original") is None


def test_fetch_handles_request_exceptions(monkeypatch):
    def fake_get(*args, **kwargs):
        raise requests.Timeout("slow")

    monkeypatch.setattr(probes.requests, "get", fake_get)

    assert probes._fetch("https://api.example.com/events", {}, "original") is None


def test_known_platform_uses_origin_for_event_domain(monkeypatch):
    fetched = []

    def fake_fetch(url, headers, variant):
        fetched.append((url, headers, variant))
        return {"endpoint": url, "data": []}

    monkeypatch.setattr(probes, "_fetch", fake_fetch)

    probes.probe_known_platform(
        "eventsair",
        "event-123",
        "https://event.example.com/path/page?utm=1",
    )

    assert fetched
    assert fetched[0][0].startswith("https://event.example.com/api/event/")


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://api.example.com/events?page=2", "https://api.example.com/events"),
        ("http://localhost/events?page=2", None),
    ],
)
def test_generate_variants_removes_pagination_and_filters_unsafe(url, expected):
    variants = probes._generate_variants(url, ["status=all"])

    if expected is None:
        assert variants == []
    else:
        assert expected in variants
