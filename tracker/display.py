"""Rich-powered display helpers for the price tracker CLI."""

import sqlite3
from typing import Optional

from rich import box
from rich.console import Console
from rich.table import Table
from rich.text import Text

console = Console()


def _fmt_price(price: Optional[float], currency: str = "") -> str:
    if price is None:
        return "-"
    symbol = f"{currency} " if currency else ""
    return f"{symbol}{price:,.2f}"


def show_products(
    products: list[sqlite3.Row],
    stats_fn,      # callable(product_id) -> sqlite3.Row with min/max/avg/count
    latest_fn,     # callable(product_id) -> sqlite3.Row | None
) -> None:
    """Display all tracked products in a rich table."""
    table = Table(
        title="Tracked Products",
        box=box.ROUNDED,
        show_lines=True,
        highlight=True,
    )
    table.add_column("ID", style="cyan", justify="right", no_wrap=True)
    table.add_column("Name", style="bold white")
    table.add_column("Threshold", justify="right")
    table.add_column("Latest", justify="right")
    table.add_column("Min", justify="right", style="green")
    table.add_column("Max", justify="right", style="red")
    table.add_column("Checks", justify="right")
    table.add_column("URL", no_wrap=False, max_width=50)

    if not products:
        console.print("[yellow]No products tracked yet. Use 'add' to get started.[/yellow]")
        return

    for product in products:
        stats = stats_fn(product["id"])
        latest = latest_fn(product["id"])
        currency = latest["currency"] if latest else "USD"

        threshold_str = _fmt_price(product["threshold"], currency) if product["threshold"] else "[dim]-[/dim]"
        latest_str = _fmt_price(latest["price"] if latest else None, currency)
        min_str = _fmt_price(stats["min_price"] if stats else None, currency)
        max_str = _fmt_price(stats["max_price"] if stats else None, currency)
        count_str = str(stats["count"]) if stats and stats["count"] else "0"

        # Highlight latest price if below threshold
        if latest and product["threshold"] and latest["price"] <= product["threshold"]:
            latest_text = Text(latest_str, style="bold green")
        else:
            latest_text = Text(latest_str)

        table.add_row(
            str(product["id"]),
            product["name"],
            threshold_str,
            latest_text,
            min_str,
            max_str,
            count_str,
            product["url"],
        )

    console.print(table)


def show_price_history(product: sqlite3.Row, history: list[sqlite3.Row]) -> None:
    """Display price history for a single product."""
    console.print(f"\n[bold cyan]Price history for:[/bold cyan] [bold]{product['name']}[/bold]")
    console.print(f"[dim]{product['url']}[/dim]\n")

    if not history:
        console.print("[yellow]No price history recorded yet.[/yellow]")
        return

    table = Table(box=box.SIMPLE_HEAD, show_lines=False)
    table.add_column("#", style="dim", justify="right")
    table.add_column("Price", justify="right", style="bold")
    table.add_column("Currency", justify="center")
    table.add_column("Scraped At (UTC)")

    prev_price: Optional[float] = None
    for i, row in enumerate(history, start=1):
        price = row["price"]
        if prev_price is not None:
            if price < prev_price:
                price_cell = Text(f"{price:,.2f}", style="green")
            elif price > prev_price:
                price_cell = Text(f"{price:,.2f}", style="red")
            else:
                price_cell = Text(f"{price:,.2f}")
        else:
            price_cell = Text(f"{price:,.2f}", style="bold")

        table.add_row(
            str(i),
            price_cell,
            row["currency"],
            row["scraped_at"],
        )
        prev_price = price

    console.print(table)


def show_check_result(
    product_name: str,
    price: Optional[float],
    currency: str,
    threshold: Optional[float],
    alerted: bool,
    error: Optional[str] = None,
) -> None:
    """Print a single-line result for a check operation."""
    if error:
        console.print(f"  [red]ERROR[/red]  [bold]{product_name}[/bold] — {error}")
        return

    if price is None:
        console.print(f"  [yellow]SKIP[/yellow]   [bold]{product_name}[/bold] — price not found")
        return

    price_str = _fmt_price(price, currency)
    below = threshold is not None and price <= threshold

    if below:
        label = "[bold green]BELOW[/bold green]"
    else:
        label = "[blue]  OK [/blue]"

    alert_note = " [bold green][ALERT SENT][/bold green]" if alerted else ""
    threshold_note = f" (threshold: {_fmt_price(threshold, currency)})" if threshold else ""

    console.print(f"  {label}  [bold]{product_name}[/bold] — {price_str}{threshold_note}{alert_note}")


def show_success(message: str) -> None:
    console.print(f"[green]{message}[/green]")


def show_error(message: str) -> None:
    console.print(f"[red]Error:[/red] {message}")


def show_info(message: str) -> None:
    console.print(f"[dim]{message}[/dim]")
