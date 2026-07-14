from concurrent.futures import ThreadPoolExecutor

from hunter import probes
from hunter.detector import detect_hidden_items


class FakeResponse:
    status_code = 200
    headers = {"content-type": "application/json"}
    text = '{"items": [{"id": "1", "hidden": true}]}'

    def json(self):
        return {"items": [{"id": "1", "hidden": True}]}


def test_detector_handles_large_payload_without_crashing():
    payload = {
        "sessions": [
            {
                "id": f"session-{i}",
                "title": f"Hidden session {i}",
                "metadata": {"status": "draft" if i % 2 == 0 else "published"},
            }
            for i in range(5_000)
        ]
    }

    flagged = detect_hidden_items([{"endpoint": "https://api.example.com/events", "data": payload}])

    assert len(flagged) == 2_500


def test_probe_intercepted_is_stable_under_concurrent_local_calls(monkeypatch):
    monkeypatch.setattr(probes.requests, "get", lambda *args, **kwargs: FakeResponse())
    intercepted = [
        {
            "url": "https://api.example.com/events?page=1",
            "headers": {"Accept": "application/json", "Authorization": "Bearer x"},
        }
    ]

    def run_once():
        return probes.probe_intercepted(intercepted, max_requests=1)

    with ThreadPoolExecutor(max_workers=16) as pool:
        results = list(pool.map(lambda _: run_once(), range(100)))

    assert all(result for result in results)
    assert all("Authorization" not in item["endpoint"] for result in results for item in result)
