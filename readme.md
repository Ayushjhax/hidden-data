# market pulse

News-attention signal for open prediction markets — built entirely on public data.

Most "alpha" tools try to find data a platform is hiding. This one doesn't. It watches how fast global news coverage is building around a topic, and flags when that's moving faster than the market price tied to it.

## How it works

1. Pull open markets from Polymarket + Kalshi (public market-listing APIs).
2. For each market, query GDELT's public news API for coverage volume on that topic over the last N days.
3. Score how the latest coverage compares to the recent baseline.
4. Rank markets by attention spike.

No scraping, no auth bypass, no browser automation — every request here is a plain call to a public, unauthenticated API.

## Install

```bash
pip install -r requirements.txt
```

## Run

```bash
python main.py
python main.py --min-volume 50000 --top 10
python main.py --limit 50 --top 20
```

| flag | default | what it does |
|---|---|---|
| `--min-volume` | `0` | skip markets below this volume |
| `--limit` | `30` | max markets to score (GDELT rate limit) |
| `--top` | `15` | how many results to print |

## Repo structure

```
market-pulse/
├── main.py           # CLI entry point
├── pulse/
│   ├── __init__.py
│   ├── markets.py    # Polymarket + Kalshi public listings
│   ├── news.py       # GDELT news-attention signal
│   └── matcher.py    # scores markets against that signal
└── requirements.txt
```

## Data sources

- **Polymarket** — public CLOB markets endpoint
- **Kalshi** — public markets endpoint
- **GDELT DOC 2.0** — public, no-key news volume/tone API

## Extending

- Swap the volume-ratio heuristic for embeddings-based similarity against actual article snippets instead of raw coverage volume.
- Add Jupiter's Prediction API (beta, needs a free key) for Solana-native markets.
- Fold in on-chain activity (public RPC) for crypto-specific markets.
- Schedule it (cron / GitHub Action) and diff against the last run instead of a static baseline.
- Wire up a Slack/Telegram alert for anything crossing a threshold you set.

## Notes

This is a signal, not a strategy — news attention and market price diverge for plenty of boring reasons. Not financial advice.

GDELT throttles aggressively, so keep `--limit` reasonable and don't remove the `sleep` in `matcher.py`.