import requests

from hunter import markets


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        if isinstance(self.payload, requests.RequestException):
            raise self.payload

    def json(self):
        if isinstance(self.payload, ValueError):
            raise self.payload
        return self.payload


def test_fetch_polymarket_normalizes_payload(monkeypatch):
    monkeypatch.setattr(
        markets.requests,
        "get",
        lambda *args, **kwargs: FakeResponse(
            {
                "data": [
                    {"question": "Will São Paulo win?", "market_slug": "sao", "volume": "123.5"},
                    {"question": "", "market_slug": "empty"},
                    "bad",
                ],
            }
        ),
    )

    assert markets._fetch_polymarket() == [
        {
            "source": "polymarket",
            "title": "Will São Paulo win?",
            "url": "https://polymarket.com/event/sao",
            "volume": 123.5,
        }
    ]


def test_fetch_markets_handles_bad_payloads(monkeypatch):
    monkeypatch.setattr(markets.requests, "get", lambda *args, **kwargs: FakeResponse([]))
    assert markets._fetch_polymarket() == []

    monkeypatch.setattr(
        markets.requests,
        "get",
        lambda *args, **kwargs: FakeResponse(ValueError("bad json")),
    )
    assert markets._fetch_kalshi() == []


def test_match_to_markets_does_not_mutate_input_and_sorts_by_overlap_volume():
    flagged = [{"title": "Fed rate cut surprise", "id": "hidden-1"}]
    market_rows = [
        {"title": "Fed rate cut", "source": "a", "volume": 1},
        {"title": "Fed rate cut surprise", "source": "b", "volume": 0},
    ]

    enriched = markets.match_to_markets(flagged, market_rows)

    assert "market_matches" not in flagged[0]
    assert [m["source"] for m in enriched[0]["market_matches"]] == ["b", "a"]


def test_tokenize_handles_unicode_and_stopwords():
    assert markets._tokenize("Will São Paulo win the 2026 final?") == {
        "são",
        "paulo",
        "win",
        "2026",
        "final",
    }
