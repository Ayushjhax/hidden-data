import argparse

from pulse.markets import fetch_all_markets
from pulse.matcher import scan_markets
from rich.console import Console
from rich.panel import Panel

console = Console()


def run(min_volume: float, limit: int, top: int):
    console.print(
        Panel("[bold cyan]market pulse[/bold cyan]\nnews attention vs open prediction markets")
    )

    console.print("\n[yellow]fetching open markets (polymarket + kalshi)...[/yellow]")
    markets = fetch_all_markets()
    console.print(f"  loaded: {len(markets)} markets")

    if not markets:
        console.print("[red]no markets fetched — check your markets.py / API keys[/red]")
        return

    console.print(f"\n[yellow]scoring news attention for top {limit} by volume...[/yellow]")
    scored = scan_markets(markets, min_volume=min_volume, limit=limit)

    console.print("\n" + "=" * 60)
    console.print("[bold cyan]RESULTS — ranked by news-attention spike[/bold cyan]")
    console.print("=" * 60)

    for m in scored[:top]:
        flag = (
            "[bold green]SPIKING[/bold green]" if m["attention"]["spike"] else "[dim]steady[/dim]"
        )
        console.print(f"\n{flag}  {m['title']}")
        console.print(f"  source    : {m['source']}")
        console.print(f"  volume    : ${m.get('volume', 0):,.0f}")
        console.print(f"  attention : {m['attention']['ratio']}x baseline coverage")
        console.print(f"  keywords  : {m['keywords']}")
        console.print(f"  url       : {m['url']}")


def main():
    parser = argparse.ArgumentParser(
        description="market pulse — news attention vs open prediction markets"
    )
    parser.add_argument("--min-volume", type=float, default=0)
    parser.add_argument(
        "--limit", type=int, default=30, help="max markets to score (GDELT rate limit)"
    )
    parser.add_argument("--top", type=int, default=15)
    args = parser.parse_args()
    run(args.min_volume, args.limit, args.top)


if __name__ == "__main__":
    main()
