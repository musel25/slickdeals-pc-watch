"""Run one deal feed check for cron."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .monitor import Deal, fetch_feed, run_check


def send_telegram(deal: Deal) -> bool:
    token = os.environ["SLICKDEALS_TELEGRAM_TOKEN"]
    chat_id = os.environ["SLICKDEALS_TELEGRAM_CHAT_ID"]
    message = (
        "Slickdeals Frontpage PC deal to review:\n"
        f"{deal.title}\n{deal.url}\n"
        "Check the final price and delivery to San Diego before buying."
    )
    request = Request(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data=urlencode({"chat_id": chat_id, "text": message}).encode(),
    )
    try:
        with urlopen(request, timeout=20) as response:
            return bool(json.load(response).get("ok"))
    except (HTTPError, URLError, ValueError) as exc:
        print(f"Telegram delivery failed: {type(exc).__name__}", file=sys.stderr)
        return False


def main() -> int:
    if not os.environ.get("SLICKDEALS_TELEGRAM_TOKEN") or not os.environ.get("SLICKDEALS_TELEGRAM_CHAT_ID"):
        print("Telegram token or chat ID is not configured", file=sys.stderr)
        return 1
    state_path = Path.home() / ".local/state/slickdeals-pc-watch/state.json"
    try:
        result = run_check(fetch_feed, send_telegram, state_path)
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"Deal check failed: {exc}", file=sys.stderr)
        return 1
    print(result)
    return 1 if result == "alert_failed" else 0
