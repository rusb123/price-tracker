"""Web scraper that extracts prices from product pages."""

import re
from typing import Optional, Tuple

import httpx
from bs4 import BeautifulSoup

# ---------------------------------------------------------------------------
# Selectors tried in order (selector, attribute-or-None-for-text)
# ---------------------------------------------------------------------------
PRICE_SELECTORS: list[Tuple[str, Optional[str]]] = [
    # Open Graph / meta tags
    ('meta[property="og:price:amount"]', "content"),
    ('meta[property="product:price:amount"]', "content"),
    ('meta[name="twitter:data1"]', "content"),
    # Schema.org / microdata
    ('[itemprop="price"]', "content"),
    ('[itemprop="price"]', None),
    # Generic data attributes
    ('[data-price]', "data-price"),
    ('[data-product-price]', "data-product-price"),
    ('[data-sale-price]', "data-sale-price"),
    # Common class / id patterns
    ("#price", None),
    (".price", None),
    (".product-price", None),
    (".offer-price", None),
    (".sale-price", None),
    (".current-price", None),
    (".now-price", None),
    (".final-price", None),
    (".price-box .price", None),
    (".price__current", None),
    (".price-current", None),
    (".price-value", None),
    ('[class*="price"]', None),
    # Amazon-style
    (".a-price .a-offscreen", None),
    ("#priceblock_ourprice", None),
    ("#priceblock_dealprice", None),
    (".a-price-whole", None),
    # Shopify-style
    (".product__price", None),
    (".price--sale", None),
]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

# Matches numbers like 1,299.99 or 1.299,99 or 299 or $29.99
PRICE_RE = re.compile(r"[\$€£¥₹]?\s*([\d]{1,3}(?:[,.\s][\d]{2,3})*(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?)")


def _clean_price(raw: str) -> Optional[float]:
    """Extract a float from a messy price string."""
    raw = raw.strip()
    match = PRICE_RE.search(raw)
    if not match:
        return None
    number_str = match.group(1)
    # Handle European comma-as-decimal: 1.299,99 -> 1299.99
    if "," in number_str and "." in number_str:
        if number_str.rfind(",") > number_str.rfind("."):
            # European: 1.299,99
            number_str = number_str.replace(".", "").replace(",", ".")
        else:
            # US: 1,299.99
            number_str = number_str.replace(",", "")
    elif "," in number_str:
        # Could be thousands separator (1,299) or decimal (1,99)
        parts = number_str.split(",")
        if len(parts) == 2 and len(parts[1]) <= 2:
            number_str = number_str.replace(",", ".")
        else:
            number_str = number_str.replace(",", "")
    try:
        value = float(number_str)
        if value <= 0 or value > 10_000_000:
            return None
        return value
    except ValueError:
        return None


def _parse_price(soup: BeautifulSoup) -> Optional[float]:
    """Try each selector in order and return first valid price."""
    for selector, attr in PRICE_SELECTORS:
        try:
            elements = soup.select(selector)
        except Exception:
            continue
        for el in elements:
            if attr:
                raw = el.get(attr, "")
            else:
                raw = el.get_text(separator=" ")
            if not raw:
                continue
            price = _clean_price(str(raw))
            if price is not None:
                return price
    return None


def scrape_price(url: str, timeout: int = 15) -> Tuple[Optional[float], str]:
    """
    Fetch *url* and return (price, currency).

    Returns (None, '') if no price could be found.
    Raises httpx.HTTPError on network/HTTP failure.
    """
    with httpx.Client(headers=HEADERS, follow_redirects=True, timeout=timeout) as client:
        response = client.get(url)
        response.raise_for_status()

    soup = BeautifulSoup(response.text, "lxml")

    # Detect currency from meta tags
    currency = "USD"
    currency_meta = soup.select_one('meta[property="og:price:currency"]') or \
                    soup.select_one('meta[property="product:price:currency"]') or \
                    soup.select_one('[itemprop="priceCurrency"]')
    if currency_meta:
        raw_currency = currency_meta.get("content") or currency_meta.get_text()
        if raw_currency:
            currency = raw_currency.strip().upper()[:3]

    price = _parse_price(soup)
    return price, currency
