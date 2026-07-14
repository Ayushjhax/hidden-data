from typing import Any

import requests

GDELT_DOC_API = "https://api.gdeltproject.org/api/v2/doc/doc"


def news_volume_timeline(query: str, timespan: str = "7d") -> list:
    """Public, no-auth. % of global news coverage mentioning `query` over time."""
    if not str(query).strip():
        return []

    try:
        resp = requests.get(
            GDELT_DOC_API,
            params={
                "query": query,
                "mode": "TimelineVol",
                "format": "json",
                "timespan": timespan,
            },
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()
    except (requests.RequestException, ValueError, TypeError) as e:
        print(f"  [warn] GDELT failed for '{query}': {e}")
        return []

    timeline = data.get("timeline", []) if isinstance(data, dict) else []
    if not timeline or not isinstance(timeline[0], dict):
        return []
    points = timeline[0].get("data", [])
    return points if isinstance(points, list) else []


def attention_score(timeline: list) -> dict:
    """Latest point vs average of the rest. >=1.5x = spiking."""
    values = [_to_number(pt.get("value", 0)) for pt in timeline if isinstance(pt, dict)]
    if len(values) < 4:
        return {"spike": False, "ratio": 0}
    baseline = sum(values[:-1]) / max(len(values[:-1]), 1)
    ratio = (values[-1] / baseline) if baseline else 0
    return {"spike": ratio >= 1.5, "ratio": round(ratio, 2)}


def _to_number(value: Any) -> float:
    if not isinstance(value, (str, int, float)):
        return 0.0
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0
