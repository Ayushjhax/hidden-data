import time
from typing import Any

from pulse.markets import _tokenize
from pulse.news import attention_score, news_volume_timeline


def scan_markets(
    markets: list,
    min_volume: float = 0,
    limit: int = 30,
    sleep_seconds: float = 1.2,
) -> list:
    candidates = [
        m for m in markets if isinstance(m, dict) and _to_number(m.get("volume", 0)) >= min_volume
    ]
    candidates = sorted(candidates, key=lambda m: -_to_number(m.get("volume", 0)))[:limit]

    results = []
    for i, market in enumerate(candidates):
        title = str(market.get("title", ""))
        keywords = " ".join(sorted(_tokenize(title))[:6])
        if not keywords:
            continue
        print(f"  [{i + 1}/{len(candidates)}] scoring: {title[:60]}...")
        timeline = news_volume_timeline(keywords)
        results.append(
            {
                **market,
                "keywords": keywords,
                "attention": attention_score(timeline),
            }
        )
        if sleep_seconds > 0:
            time.sleep(sleep_seconds)

    return sorted(results, key=lambda r: -r["attention"]["ratio"])


def _to_number(value: Any) -> float:
    if not isinstance(value, (str, int, float)):
        return 0.0
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0
