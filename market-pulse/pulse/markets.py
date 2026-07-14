import re
from typing import Any

import requests

POLYMARKET_CLOB = "https://clob.polymarket.com/markets"
KALSHI_API = "https://trading-api.kalshi.com/v2/markets"

STOPWORDS = {
    "the",
    "a",
    "an",
    "in",
    "at",
    "of",
    "to",
    "is",
    "will",
    "be",
    "and",
    "or",
    "for",
    "on",
    "with",
    "by",
    "as",
    "this",
    "that",
    "from",
    "are",
    "was",
    "has",
    "have",
    "had",
    "not",
    "but",
    "its",
    "it",
    "he",
    "she",
    "they",
    "we",
    "you",
    "i",
    "do",
    "does",
    "did",
    "who",
    "what",
    "when",
    "where",
    "which",
    "how",
    "all",
    "any",
}


def fetch_all_markets() -> list:
    markets = []
    markets += _fetch_polymarket()
    markets += _fetch_kalshi()
    return markets


def _fetch_polymarket(limit: int = 500) -> list:
    try:
        params: dict[str, str | int] = {"limit": limit, "active": "true"}
        resp = requests.get(
            POLYMARKET_CLOB,
            params=params,
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
    except (requests.RequestException, ValueError, TypeError):
        return []

    raw = data.get("data", []) if isinstance(data, dict) else []
    if not isinstance(raw, list):
        return []

    return [
        {
            "source": "polymarket",
            "title": str(m.get("question", "")),
            "url": f"https://polymarket.com/event/{m.get('market_slug', '')}",
            "volume": _to_number(m.get("volume", 0)),
        }
        for m in raw
        if isinstance(m, dict) and m.get("question")
    ]


def _fetch_kalshi(limit: int = 200) -> list:
    try:
        params: dict[str, str | int] = {"limit": limit, "status": "open"}
        resp = requests.get(
            KALSHI_API,
            params=params,
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
    except (requests.RequestException, ValueError, TypeError):
        return []

    raw = data.get("markets", []) if isinstance(data, dict) else []
    if not isinstance(raw, list):
        return []

    return [
        {
            "source": "kalshi",
            "title": str(m.get("title", "") or m.get("market_name", "")),
            "url": f"https://kalshi.com/markets/{m.get('ticker', '')}",
            "volume": _to_number(m.get("volume", 0)),
        }
        for m in raw
        if isinstance(m, dict) and (m.get("title") or m.get("market_name"))
    ]


def match_to_markets(flagged_items: list, markets: list | None = None) -> list:
    if markets is None:
        markets = fetch_all_markets()

    enriched = []
    for item in flagged_items:
        matches = _find_matches(item.get("title", ""), markets)
        enriched.append({**item, "market_matches": matches})

    return enriched


def _find_matches(title: str, markets: list, min_overlap: int = 2) -> list:
    title_words = _tokenize(title)
    matches = []

    for market in markets:
        if not isinstance(market, dict):
            continue
        market_words = _tokenize(market.get("title", ""))
        overlap = title_words & market_words
        if len(overlap) >= min_overlap:
            matches.append(
                {
                    **market,
                    "overlap_words": sorted(overlap),
                    "overlap_count": len(overlap),
                }
            )

    return sorted(
        matches,
        key=lambda m: (m["overlap_count"], _to_number(m.get("volume", 0))),
        reverse=True,
    )


def _tokenize(text: object) -> set:
    words = re.findall(r"\w+", str(text).casefold(), flags=re.UNICODE)
    return {word for word in words if word not in STOPWORDS and len(word) > 2}


def _to_number(value: Any) -> float:
    if not isinstance(value, (str, int, float)):
        return 0.0
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0
