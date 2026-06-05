# Price Tracker

A command-line tool to track product prices from any website and get email notifications when prices drop below a threshold.

## Installation

```bash
pip install -r requirements.txt
```

## Usage

### Add a product to track
```bash
python main.py add <url> <name> --threshold 1000
```

### Check all prices now
```bash
python main.py check
```

### List all tracked products
```bash
python main.py list
```

### Show price history for a product
```bash
python main.py history <product_id>
```

### Remove a product
```bash
python main.py remove <product_id>
```

## Email Notifications

To enable email notifications, set these environment variables:

```bash
export SMTP_HOST=smtp.gmail.com
export SMTP_PORT=587
export SMTP_USER=your@email.com
export SMTP_PASS=your_app_password
export NOTIFY_EMAIL=recipient@email.com
```

Or create a `.env` file with the same variables.

## How It Works

The scraper tries multiple common price selectors in order:
1. `meta[property="og:price:amount"]`
2. `meta[property="product:price:amount"]`
3. `[data-price]`
4. `[itemprop="price"]`
5. `.price`, `#price`, `.product-price`, `.offer-price`
6. Common e-commerce patterns

Prices are stored in a local SQLite database (`prices.db`).
