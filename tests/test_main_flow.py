import asyncio
import json

import main as app_main


def test_hunt_uses_mocks_and_writes_output(monkeypatch, tmp_path):
    async def fake_fingerprint(url, *, capture_auth_headers=False):
        assert url == "https://event.example.com"
        assert capture_auth_headers is True
        return {
            "platform": "sessionize",
            "event_id": "abc123",
            "auth_headers": {"Authorization": "Bearer token"},
            "intercepted_requests": [{"url": "https://api.example.com/sessions", "headers": {}}],
            "html": "<html></html>",
            "url": url,
        }

    monkeypatch.setattr(app_main, "fingerprint_platform", fake_fingerprint)
    monkeypatch.setattr(
        app_main,
        "probe_known_platform",
        lambda platform, event_id, base_url, auth, include_sensitive_headers=False: [
            {
                "endpoint": "https://api.example.com/sessions",
                "variant": "known:sessions",
                "data": [{"id": "s1", "title": "Fed rate cut", "hidden": True}],
            }
        ],
    )
    monkeypatch.setattr(app_main, "probe_intercepted", lambda *args, **kwargs: [])
    monkeypatch.setattr(
        app_main,
        "fetch_all_markets",
        lambda: [{"source": "kalshi", "title": "Fed rate cut", "url": "https://k", "volume": 42}],
    )

    output = tmp_path / "results.json"
    result = asyncio.run(
        app_main.hunt(
            "https://event.example.com",
            output=str(output),
            include_auth=True,
        )
    )

    assert result[0]["market_matches"][0]["source"] == "kalshi"
    assert json.loads(output.read_text())[0]["id"] == "s1"
