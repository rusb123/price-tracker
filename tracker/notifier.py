"""Email notifications via smtplib when a price drops below threshold."""

import os
import smtplib
import ssl
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Optional


def _load_config() -> dict:
    """Load SMTP configuration from environment variables."""
    return {
        "host": os.environ.get("SMTP_HOST", "smtp.gmail.com"),
        "port": int(os.environ.get("SMTP_PORT", "587")),
        "user": os.environ.get("SMTP_USER", ""),
        "password": os.environ.get("SMTP_PASS", ""),
        "recipient": os.environ.get("NOTIFY_EMAIL", ""),
    }


def is_configured() -> bool:
    """Return True if all required SMTP env vars are set."""
    cfg = _load_config()
    return bool(cfg["user"] and cfg["password"] and cfg["recipient"])


def send_price_alert(
    product_name: str,
    product_url: str,
    current_price: float,
    threshold: float,
    currency: str = "USD",
    previous_price: Optional[float] = None,
) -> bool:
    """
    Send an email alert that a product's price has dropped below *threshold*.

    Returns True on success, False on failure.
    """
    cfg = _load_config()
    if not cfg["user"] or not cfg["password"] or not cfg["recipient"]:
        return False

    subject = f"Price Alert: {product_name} is now {currency} {current_price:.2f}"

    change_line = ""
    if previous_price is not None:
        delta = previous_price - current_price
        change_line = f"<p>Price dropped by <strong>{currency} {delta:.2f}</strong> (was {currency} {previous_price:.2f}).</p>"

    html_body = f"""
    <html>
      <body>
        <h2>Price Drop Alert!</h2>
        <p>Good news! <strong>{product_name}</strong> has dropped below your threshold.</p>
        <table style="border-collapse:collapse;">
          <tr><td style="padding:4px 12px;"><strong>Current price</strong></td>
              <td style="padding:4px 12px;">{currency} {current_price:.2f}</td></tr>
          <tr><td style="padding:4px 12px;"><strong>Your threshold</strong></td>
              <td style="padding:4px 12px;">{currency} {threshold:.2f}</td></tr>
        </table>
        {change_line}
        <p><a href="{product_url}">View product</a></p>
        <hr/>
        <small>Sent by Price Tracker</small>
      </body>
    </html>
    """

    text_body = (
        f"Price Alert: {product_name}\n"
        f"Current price : {currency} {current_price:.2f}\n"
        f"Your threshold: {currency} {threshold:.2f}\n"
        f"URL: {product_url}\n"
    )

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = cfg["user"]
    msg["To"] = cfg["recipient"]
    msg.attach(MIMEText(text_body, "plain"))
    msg.attach(MIMEText(html_body, "html"))

    context = ssl.create_default_context()
    try:
        with smtplib.SMTP(cfg["host"], cfg["port"], timeout=15) as server:
            server.ehlo()
            server.starttls(context=context)
            server.login(cfg["user"], cfg["password"])
            server.sendmail(cfg["user"], cfg["recipient"], msg.as_string())
        return True
    except Exception as exc:  # noqa: BLE001
        print(f"[notifier] Failed to send email: {exc}")
        return False
