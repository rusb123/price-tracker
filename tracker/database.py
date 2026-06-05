"""SQLite database layer for price tracker."""

import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

DB_PATH = Path(__file__).parent.parent / "prices.db"


def get_connection() -> sqlite3.Connection:
    """Return a database connection with row factory set."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    """Create tables if they do not exist."""
    with get_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS products (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                name        TEXT    NOT NULL,
                url         TEXT    NOT NULL UNIQUE,
                threshold   REAL,
                created_at  TEXT    NOT NULL
            );

            CREATE TABLE IF NOT EXISTS price_history (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id  INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
                price       REAL    NOT NULL,
                currency    TEXT    NOT NULL DEFAULT 'USD',
                scraped_at  TEXT    NOT NULL
            );
            """
        )


# ---------------------------------------------------------------------------
# Products
# ---------------------------------------------------------------------------

def add_product(name: str, url: str, threshold: Optional[float] = None) -> int:
    """Insert a new product and return its id."""
    now = datetime.utcnow().isoformat()
    with get_connection() as conn:
        cursor = conn.execute(
            "INSERT INTO products (name, url, threshold, created_at) VALUES (?, ?, ?, ?)",
            (name, url, threshold, now),
        )
        return cursor.lastrowid


def get_all_products() -> list[sqlite3.Row]:
    """Return all products."""
    with get_connection() as conn:
        return conn.execute("SELECT * FROM products ORDER BY id").fetchall()


def get_product(product_id: int) -> Optional[sqlite3.Row]:
    """Return a single product or None."""
    with get_connection() as conn:
        return conn.execute(
            "SELECT * FROM products WHERE id = ?", (product_id,)
        ).fetchone()


def remove_product(product_id: int) -> bool:
    """Delete a product and its history. Returns True if a row was deleted."""
    with get_connection() as conn:
        cursor = conn.execute("DELETE FROM products WHERE id = ?", (product_id,))
        return cursor.rowcount > 0


# ---------------------------------------------------------------------------
# Price history
# ---------------------------------------------------------------------------

def add_price(product_id: int, price: float, currency: str = "USD") -> None:
    """Insert a price record."""
    now = datetime.utcnow().isoformat()
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO price_history (product_id, price, currency, scraped_at) VALUES (?, ?, ?, ?)",
            (product_id, price, currency, now),
        )


def get_latest_price(product_id: int) -> Optional[sqlite3.Row]:
    """Return the most recent price record for a product."""
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT * FROM price_history
            WHERE product_id = ?
            ORDER BY scraped_at DESC
            LIMIT 1
            """,
            (product_id,),
        ).fetchone()


def get_price_history(product_id: int) -> list[sqlite3.Row]:
    """Return all price records for a product, newest first."""
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT * FROM price_history
            WHERE product_id = ?
            ORDER BY scraped_at DESC
            """,
            (product_id,),
        ).fetchall()


def get_price_stats(product_id: int) -> Optional[sqlite3.Row]:
    """Return min, max, avg, and count of prices for a product."""
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT
                MIN(price)   AS min_price,
                MAX(price)   AS max_price,
                AVG(price)   AS avg_price,
                COUNT(*)     AS count
            FROM price_history
            WHERE product_id = ?
            """,
            (product_id,),
        ).fetchone()
