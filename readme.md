# hidden-data-hunter

Finds unpublished sessions, speakers, and exhibitors that event-platform APIs return, then matches them against open prediction markets.

Conference platforms (Cvent, Swoogo, Whova, Sessionize, etc.) render only published items in the frontend. The backing API returns everything if you send the same request with a different parameter (`include=all`, `status=all`, `showHidden=true`). This tool does that and flags records marked hidden, draft, unpublished, or restricted.

It only calls the same endpoints the site's own frontend calls. No login, no scraping behind auth. Auth headers are stripped from replayed requests unless `--include-auth` is passed.

## Pipeline

1. `fingerprint` — headless Chromium loads the page, intercepts every XHR/fetch, detects the platform and extracts the event id.
2. `agent` — if the platform is unknown, scores intercepted URLs to find the data API and extract a generic event id.
3. `probe` — replays the documented endpoints (`patterns.yaml`) for known platforms, and replays every intercepted API call plus "show everything" variants.
4. `detect` — walks the JSON and flags items where boolean fields (`showOnAgenda`, `published`, `hidden`) or status strings (`draft`, `unpublished`, `restricted`, `pending`) indicate hidden.
5. `markets` — fetches live Polymarket and Kalshi markets and matches each hidden item by token overlap on the title.

## Platforms

Known-platform probing is configured in `hunter/patterns.yaml`: cvent, swoogo, whova, eventsair, sessionize, sched, bizzabo, hopin, eventbrite, luma, hubilo. Unknown platforms get stages 2 and 3.

## Install

```bash
pip install -r requirements.txt
python -m playwright install chromium
```

Python 3.13. Runtime: playwright, beautifulsoup4, requests, PyYAML, rich.

## Run

```bash
python main.py https://example-event.cvent.com/event/abc123
python main.py https://event.swoogo.com/myconf --verbose
python main.py https://lu.ma/abc123 -o out/run.json
python main.py https://conf.example.com --include-auth
```

| argument | description |
|---|---|
| `url` | event or conference URL to probe |
| `--verbose`, `-v` | force the heuristic agent even on known platforms |
| `--output`, `-o` | write results to a JSON file |
| `--include-auth` | replay captured auth or API-key headers when probing |

## Layout

```
main.py                 CLI entry point, runs the 5-stage pipeline
hunter/
  fingerprint.py        Playwright fingerprint, platform detection, event id extraction
  agent.py              heuristic agent for unknown platforms
  probes.py             replay intercepted and known-platform endpoints with variants
  detector.py           flag hidden items by boolean and string field heuristics
  markets.py            Polymarket and Kalshi fetch, token-overlap matching
  safety.py             SSRF filter and header sanitization
  patterns.yaml         per-platform endpoints, hidden flags, probe variants
tests/                  pytest suite
```

`market-pulse/` is an earlier unrelated experiment, left in-tree. It is excluded from the lint, type, and test config and is not part of this tool.

## Safety

`hunter/safety.py` applies to every outbound request.

- `is_safe_http_url` rejects non-http(s), localhost, link-local, private, loopback, reserved, and unspecified IPs before any request.
- `sanitize_request_headers` strips auth, API-key, cookie, and token headers unless `--include-auth` is set.
- Caps: 200 intercepted requests, 20 captured responses, 1MB response size, 50 intercepted probes, bounded flatten depth and field count.

## Data sources

- Event platform APIs observed via Playwright interception. No login.
- Polymarket public CLOB markets endpoint.
- Kalshi public markets endpoint.

## Tests

```bash
pytest
pytest --cov=hunter
ruff check .
mypy hunter main.py
bandit -r hunter
```
