from pulse import markets as pulse_markets
from pulse import matcher, news


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


def test_news_volume_timeline_handles_empty_query_without_network(monkeypatch):
    called = False

    def fake_get(*args, **kwargs):
        nonlocal called
        called = True

    monkeypatch.setattr(news.requests, "get", fake_get)

    assert news.news_volume_timeline("   ") == []
    assert called is False


def test_news_volume_timeline_validates_shape(monkeypatch):
    monkeypatch.setattr(
        news.requests,
        "get",
        lambda *args, **kwargs: FakeResponse({"timeline": []}),
    )
    assert news.news_volume_timeline("fed") == []

    monkeypatch.setattr(
        news.requests,
        "get",
        lambda *args, **kwargs: FakeResponse({"timeline": [{"data": [{"value": "2"}]}]}),
    )
    assert news.news_volume_timeline("fed") == [{"value": "2"}]


def test_attention_score_handles_bad_values_and_spikes():
    assert news.attention_score([{"value": "bad"}, {"value": 1}, {"value": 1}, {"value": 3}]) == {
        "spike": True,
        "ratio": 4.5,
    }


def test_scan_markets_is_deterministic_and_mocked(monkeypatch):
    monkeypatch.setattr(
        matcher,
        "news_volume_timeline",
        lambda query: [{"value": 1}, {"value": 1}, {"value": 1}, {"value": 3}],
    )

    results = matcher.scan_markets(
        [
            {"title": "Will Fed cut rates?", "volume": "100"},
            {"title": "", "volume": 200},
            {"title": "Low volume market", "volume": 1},
        ],
        min_volume=10,
        sleep_seconds=0,
    )

    assert len(results) == 1
    assert results[0]["keywords"] == "cut fed rates"
    assert results[0]["attention"]["spike"] is True


def test_pulse_markets_reuses_robust_tokenization():
    assert pulse_markets._tokenize("Will São Paulo win?") == {"são", "paulo", "win"}
