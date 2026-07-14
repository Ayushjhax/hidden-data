import argparse
import asyncio
import json
from pathlib import Path

from rich.console import Console
from rich.panel import Panel

from hunter.agent import analyze_unknown_platform
from hunter.detector import detect_hidden_items
from hunter.fingerprint import fingerprint_platform
from hunter.markets import fetch_all_markets, match_to_markets
from hunter.probes import probe_intercepted, probe_known_platform

console = Console()


async def hunt(
    url: str,
    verbose: bool = False,
    output: str | None = None,
    include_auth: bool = False,
):
    console.print(Panel(f"[bold cyan]hidden data hunter[/bold cyan]\ntarget: {url}"))

    # 1. fingerprint
    console.print("\n[yellow][ 1/5 ] fingerprinting platform...[/yellow]")
    fp = await fingerprint_platform(url, capture_auth_headers=include_auth)
    platform = fp["platform"]
    event_id = fp["event_id"]
    console.print(f"  platform   : [bold]{platform}[/bold]")
    console.print(f"  event_id   : [bold]{event_id or 'not found'}[/bold]")
    console.print(f"  intercepted: {len(fp['intercepted_requests'])} requests")
    console.print(f"  auth found : {bool(fp['auth_headers'])}")

    # 2. heuristic agent
    agent = None
    if platform == "unknown" or not event_id or verbose:
        console.print("\n[yellow][ 2/5 ] running heuristic agent...[/yellow]")
        agent = analyze_unknown_platform(url, fp["html"], fp["intercepted_requests"])
        if agent["platform"] != "unknown":
            platform = agent["platform"]
        if not event_id and agent.get("event_id"):
            event_id = agent["event_id"]
        console.print(f"  platform   : [bold]{agent['platform']}[/bold]")
        console.print(f"  event_id   : [bold]{agent.get('event_id') or 'not found'}[/bold]")
        console.print(f"  confidence : {agent['confidence']}%")
        console.print(f"  notes      : {agent.get('notes', '')}")
    else:
        console.print(f"\n[dim][ 2/5 ] platform known ({platform}) — skipping agent[/dim]")

    # 3. probe
    console.print("\n[yellow][ 3/5 ] probing endpoints...[/yellow]")
    results = []

    if event_id:
        base_url = (agent or {}).get("base_url") or fp["url"]
        auth = fp["auth_headers"] or (agent or {}).get("auth_headers", {})
        results += probe_known_platform(
            platform,
            event_id,
            base_url,
            auth,
            include_sensitive_headers=include_auth,
        )

    results += probe_intercepted(
        fp["intercepted_requests"],
        include_sensitive_headers=include_auth,
    )

    successful = [r for r in results if "data" in r]
    console.print(f"  probed   : {len(results)} endpoints")
    console.print(f"  returned : {len(successful)} with data")

    # 4. detect hidden
    console.print("\n[yellow][ 4/5 ] detecting hidden items...[/yellow]")
    flagged = detect_hidden_items(successful)
    console.print(f"  flagged  : [bold red]{len(flagged)}[/bold red] hidden items")

    # 5. market cross-reference
    console.print("\n[yellow][ 5/5 ] fetching prediction markets...[/yellow]")
    try:
        markets = fetch_all_markets()
        console.print(f"  loaded   : {len(markets)} markets")
        enriched = match_to_markets(flagged, markets)
    except Exception as e:
        console.print(f"  [red]market fetch failed: {e}[/red]")
        enriched = flagged
        for item in enriched:
            item["market_matches"] = []

    with_markets = [i for i in enriched if i.get("market_matches")]

    # results
    console.print("\n" + "=" * 60)
    console.print(
        f"[bold cyan]RESULTS — {len(flagged)} hidden items, "
        f"{len(with_markets)} with market matches[/bold cyan]"
    )
    console.print("=" * 60)

    if not enriched:
        console.print("\n[dim]no hidden items found. try --verbose to force the agent.[/dim]")
    else:
        for item in sorted(enriched, key=lambda x: -len(x.get("market_matches", []))):
            mmatches = item.get("market_matches", [])
            badge = "[bold green]ALPHA[/bold green]" if mmatches else "[red]HIDDEN[/red]"
            console.print(f"\n{badge}  {item['title']}")
            console.print(f"  id       : {item['id']}")
            console.print(f"  flags    : {json.dumps(item['hidden_fields'], default=str)}")
            console.print(f"  endpoint : {item['endpoint']}")
            console.print(f"  variant  : {item['variant']}")

            for m in mmatches[:3]:
                console.print(
                    f"\n  [bold green]>>> {m['source'].upper()}: {m['title']}[/bold green]"
                )
                console.print(f"      overlap : {', '.join(m['overlap_words'])}")
                console.print(f"      volume  : ${m.get('volume', 0):,.0f}")
                console.print(f"      url     : {m['url']}")

    if output:
        output_path = Path(output).expanduser()
        if output_path.exists() and output_path.is_dir():
            raise IsADirectoryError(f"output path is a directory: {output_path}")
        if output_path.parent != Path("."):
            output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(enriched, f, indent=2, default=str)
        console.print(f"\n[dim]saved -> {output_path}[/dim]")

    return enriched


def main():
    parser = argparse.ArgumentParser(
        description="hidden data hunter — prediction market alpha from event API leaks"
    )
    parser.add_argument("url", help="event/conference URL to probe")
    parser.add_argument(
        "--verbose", "-v", action="store_true", help="force heuristic agent even on known platforms"
    )
    parser.add_argument("--output", "-o", metavar="FILE", help="save results to JSON")
    parser.add_argument(
        "--include-auth", action="store_true", help="explicitly replay captured auth headers"
    )
    args = parser.parse_args()

    try:
        asyncio.run(
            hunt(
                args.url,
                verbose=args.verbose,
                output=args.output,
                include_auth=args.include_auth,
            )
        )
    except ValueError as exc:
        console.print(f"[red]error: {exc}[/red]")
        raise SystemExit(2) from exc


if __name__ == "__main__":
    main()
