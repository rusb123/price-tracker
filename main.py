"""Price Tracker CLI entry point."""

import sys
from typing import Optional

import click
from rich.console import Console

from tracker import database as db
from tracker import display
from tracker import notifier
from tracker.scraper import scrape_price

console = Console()


def _ensure_db() -> None:
    db.init_db()


# ---------------------------------------------------------------------------
# CLI group
# ---------------------------------------------------------------------------

@click.group()
def cli() -> None:
    """Price Tracker — monitor product prices and get notified on drops."""
    _ensure_db()


# ---------------------------------------------------------------------------
# add
# ---------------------------------------------------------------------------

@cli.command()
@click.argument("url")
@click.argument("name")
@click.option(
    "--threshold",
    "-t",
    default=None,
    type=float,
    help="Alert when price drops at or below this value.",
)
def add(url: str, name: str, threshold: Optional[float]) -> None:
    """Add a product URL to track.

    \b
    Examples:
      python main.py add https://example.com/product "My Widget" --threshold 49.99
    """
    try:
        product_id = db.add_product(name=name, url=url, threshold=threshold)
    except Exception as exc:
        if "UNIQUE constraint failed" in str(exc):
            display.show_error(f"URL already tracked: {url}")
        else:
            display.show_error(str(exc))
        sys.exit(1)

    display.show_success(f"Added '{name}' (ID: {product_id})")
    if threshold is not None:
        display.show_info(f"Alert threshold: {threshold:,.2f}")

    # Do an initial price check
    console.print("\n[dim]Fetching initial price...[/dim]")
    _check_single(product_id, name, url, threshold, verbose=True)


# ---------------------------------------------------------------------------
# check
# ---------------------------------------------------------------------------

@cli.command()
@click.option(
    "--id",
    "product_id",
    default=None,
    type=int,
    help="Check a single product by ID instead of all.",
)
def check(product_id: Optional[int]) -> None:
    """Fetch current prices for all (or one) tracked products."""
    if product_id is not None:
        product = db.get_product(product_id)
        if product is None:
            display.show_error(f"No product found with ID {product_id}.")
            sys.exit(1)
        products = [product]
    else:
        products = db.get_all_products()

    if not products:
        display.show_info("No products are being tracked. Use 'add' to add one.")
        return

    console.print(f"\nChecking [bold]{len(products)}[/bold] product(s)...\n")

    for product in products:
        _check_single(
            product["id"],
            product["name"],
            product["url"],
            product["threshold"],
            verbose=True,
        )

    console.print()


def _check_single(
    product_id: int,
    name: str,
    url: str,
    threshold: Optional[float],
    verbose: bool = False,
) -> None:
    """Shared logic: scrape, store, notify."""
    try:
        price, currency = scrape_price(url)
    except Exception as exc:
        display.show_check_result(name, None, "", threshold, False, error=str(exc))
        return

    if price is None:
        display.show_check_result(name, None, currency, threshold, False)
        return

    db.add_price(product_id, price, currency)

    alerted = False
    if threshold is not None and price <= threshold:
        if notifier.is_configured():
            # Get previous price for context
            history = db.get_price_history(product_id)
            prev_price = history[1]["price"] if len(history) > 1 else None
            sent = notifier.send_price_alert(
                product_name=name,
                product_url=url,
                current_price=price,
                threshold=threshold,
                currency=currency,
                previous_price=prev_price,
            )
            alerted = sent
        else:
            # Not configured — still flag it visually
            alerted = False

    display.show_check_result(name, price, currency, threshold, alerted)


# ---------------------------------------------------------------------------
# list
# ---------------------------------------------------------------------------

@cli.command(name="list")
def list_products() -> None:
    """List all tracked products with price statistics."""
    products = db.get_all_products()
    display.show_products(
        products,
        stats_fn=db.get_price_stats,
        latest_fn=db.get_latest_price,
    )


# ---------------------------------------------------------------------------
# history
# ---------------------------------------------------------------------------

@cli.command()
@click.argument("product_id", type=int)
def history(product_id: int) -> None:
    """Show price history table for a product.

    \b
    Example:
      python main.py history 1
    """
    product = db.get_product(product_id)
    if product is None:
        display.show_error(f"No product found with ID {product_id}.")
        sys.exit(1)

    rows = db.get_price_history(product_id)
    display.show_price_history(product, rows)


# ---------------------------------------------------------------------------
# remove
# ---------------------------------------------------------------------------

@cli.command()
@click.argument("product_id", type=int)
@click.option("--yes", "-y", is_flag=True, help="Skip confirmation prompt.")
def remove(product_id: int, yes: bool) -> None:
    """Remove a product and all its price history.

    \b
    Example:
      python main.py remove 1
    """
    product = db.get_product(product_id)
    if product is None:
        display.show_error(f"No product found with ID {product_id}.")
        sys.exit(1)

    if not yes:
        click.confirm(
            f"Remove '{product['name']}' (ID: {product_id}) and all its history?",
            abort=True,
        )

    db.remove_product(product_id)
    display.show_success(f"Removed '{product['name']}' (ID: {product_id}).")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    cli()
