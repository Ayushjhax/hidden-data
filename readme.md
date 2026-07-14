# hidden data hunter

Find unpublished / hidden sessions, speakers, and exhibitors that event-platform
APIs leak — then cross-reference them against open prediction markets for
potential alpha.

A lot of conference and event sites run on hosted platforms (Cvent, Swoogo,
Whova, Sessionize, Bizzabo, …) whose front-end only renders the *published*
agenda, but whose backing API happily returns everything if you ask the same
endpoint the page asks — sometimes with a different query param
(`?include=all`, `?status=all`, `?showHidden=true`). Those draft/unpublished
records can contain titles, speakers, or topics that haven't been announced yet.
If a prediction market exists on that topic, you may have it before the market
does.

Everything here hits **the same public APIs the site's own browser calls** — no
auth bypass, no credential stuffing, no scraping behind a login. It only
replays captured auth headers if you explicitly opt in with `--include-auth`.

> ⚠️ This is a research / novelty tool. Leaked-but-unpublished data is often
> wrong, outdated, or deliberately seeded. Prediction markets price in news
> fast. **Not financial advice**, and check a target's terms of service before
> you probe it.

---

## How it works

The hunt is a 5-stage pipeline:

| stage | what happens |
|---|---|
| **1. fingerprint** | Launch a headless Chromium, load the event page, and intercept every XHR/fetch the page makes. Detect the underlying platform + extract the `event_id` from the script/URL signatures. |
| **2. heuristic agent** | If the platform is unknown (or `--verbose`), score the intercepted URLs to guess which one is the data API and extract a generic `event_id`. |
| **3. probe** | For known platforms, hit the documented API endpoints from `patterns.yaml`. For every intercepted API call, replay the original request **plus** a set of "show me everything" variants (`filter=all`, `include=all`, `showHidden=true`, larger pages, …). |
| **4. detect hidden** | Walk the returned JSON and flag any item whose fields look hidden — booleans like `showOnAgenda: false`, `published: false`, `hidden: true`, or status strings like `draft`, `unpublished`, `restricted`, `pending`, … |
| **5. market cross-ref** | Pull live Polymarket + Kalshi markets and tokenize-match each hidden item's title against them. Anything with overlap is tagged **ALPHA**; the rest are just **HIDDEN**. |

### Supported platforms

Known-platform probing is configured per-platform in [`hunter/patterns.yaml`](hunter/patterns.yaml):

`cvent` · `swoogo` · `whova` · `eventsair` · `sessionize` · `sched` · `bizzabo` · `hopin` · `eventbrite` · `luma` · `hubilo`

Unknown platforms still get stage 2 (heuristic agent) + stage 3 (intercepted-URL replay).

---

## Install

```bash
pip install -r requirements.txt
python -m playwright install chromium        # required for the fingerprint stage
```

Python 3.13. Runtime deps: `playwright`, `beautifulsoup4`, `requests`, `PyYAML`, `rich`.

Dev / QA (`requirements-dev.txt`): `pytest`, `pytest-cov`, `ruff`, `mypy`, `bandit`, `pip-audit`.

## Run

```bash
python main.py https://example-event.cvent.com/event/abc123
python main.py https://event.swoogo.com/myconf --verbose
python main.py https://lu.ma/abc123 -o out/run.json
python main.py https://conf.example.com --include-auth   # opt-in: replay captured tokens
```

| flag | default | what it does |
|---|---|---|
| `url` (positional) | — | event / conference URL to probe |
| `--verbose`, `-v` | off | force the heuristic agent even on known platforms |
| `--output`, `-o` | — | write the full results list to a JSON file |
| `--include-auth` | off | explicitly replay any captured auth/API-key headers when probing |

Results print to a `rich` console: each hidden item shows its title, id, the
hidden fields that triggered the flag, the endpoint + variant that returned it,
and up to 3 matching markets (source, overlap words, volume, url).

---

## Repo structure

```
hidden-data-hunter/
├── main.py                 # CLI entry point + 5-stage pipeline
├── hunter/
│   ├── __init__.py
│   ├── fingerprint.py      # Playwright fingerprint: platform + event_id + intercepts
│   ├── agent.py            # heuristic agent for unknown platforms (URL scoring)
│   ├── probes.py           # replay intercepted + known-platform endpoints w/ variants
│   ├── detector.py         # flag hidden items via boolean/string field heuristics
│   ├── markets.py          # Polymarket + Kalshi fetch + token-overlap matching
│   ├── safety.py           # SSRF guard (is_safe_http_url) + header sanitization
│   └── patterns.yaml       # per-platform endpoints, hidden flags, probe variants
├── tests/                  # pytest suite (fingerprint, probes, detector, markets, safety, …)
├── requirements.txt
├── requirements-dev.txt
└── pyproject.toml          # pytest / ruff / mypy / coverage config
```

`market-pulse/` is an earlier, unrelated experiment (a GDELT news-attention
signal) left in-tree for reference; it's excluded from lint/type/test config
and isn't part of the hunter pipeline.

## Safety guards

`hunter/safety.py` is the blast-shield around all outbound requests:

- **SSRF filter** — `is_safe_http_url()` rejects non-http(s), localhost,
  link-local, private, loopback, reserved, and unspecified IPs before any
  server-side request. This applies to both fingerprint intercepts and probes.
- **Header sanitization** — by default, auth/API-key/cookie/token headers are
  stripped from replayed requests. They're only included if you pass
  `--include-auth` (and even then, sensitive headers must be explicitly
  captured during fingerprinting via `capture_auth_headers`).
- **Boundaries** — caps on intercepted requests (200), captured responses (20),
  response size (1MB), intercepted probes (50), and flatten depth/fields, so a
  runaway response can't exhaust memory.

## Data sources

- **Event platform APIs** — whatever public endpoints the site's own front-end calls (observed via Playwright interception). No login, no scraping behind auth.
- **Polymarket** — public CLOB markets endpoint.
- **Kalshi** — public markets endpoint.

## Tests

```bash
pytest                  # full suite
pytest --cov=hunter     # with coverage
ruff check .            # lint
mypy hunter main.py     # types
bandit -r hunter        # security lint
```

## Extending

- Add a new platform to `patterns.yaml` (base URL + endpoint paths + hidden flags) and it flows through probing automatically.
- Improve market matching — swap token-overlap for embeddings against the market question, or weight by recency / volume.
- Wire on-chain data (public RPC) for crypto-specific events.
- Schedule it (cron / GitHub Action) and diff against the last run instead of a one-shot.
- Alert on threshold (Slack / Telegram / webhook) when an ALPHA match appears.
