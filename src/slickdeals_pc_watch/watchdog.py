"""Warn when deal feed checks stop succeeding."""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

STALE_SECONDS = 15 * 60


def check_health(
    heartbeat_path: Path,
    marker_path: Path,
    now: int,
    send: Callable[[str], bool],
) -> str:
    try:
        last_success = int(heartbeat_path.read_text().strip())
    except (OSError, ValueError):
        last_success = None

    if last_success is not None and now - last_success < STALE_SECONDS:
        marker_path.unlink(missing_ok=True)
        return "healthy"

    marker = str(last_success)
    if marker_path.exists() and marker_path.read_text().strip() == marker:
        return "warning_already_sent"

    detail = (
        "No successful check is on record."
        if last_success is None
        else f"The last successful check was {(now - last_success) // 60} minutes ago."
    )
    message = (
        "Slickdeals PC checks have not succeeded for at least 15 minutes. "
        f"{detail} New deal alerts may be delayed or missed."
    )
    if not send(message):
        return "warning_failed"
    marker_path.parent.mkdir(parents=True, exist_ok=True)
    marker_path.write_text(marker + "\n")
    return "warning_sent"


def send_telegram(message: str) -> bool:
    token = os.environ["SLICKDEALS_TELEGRAM_TOKEN"]
    chat_id = os.environ["SLICKDEALS_TELEGRAM_CHAT_ID"]
    request = Request(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data=urlencode({"chat_id": chat_id, "text": message}).encode(),
    )
    try:
        with urlopen(request, timeout=20) as response:
            return bool(json.load(response).get("ok"))
    except (HTTPError, URLError, ValueError) as exc:
        print(f"Health warning delivery failed: {type(exc).__name__}", file=sys.stderr)
        return False


def main() -> int:
    if not os.environ.get("SLICKDEALS_TELEGRAM_TOKEN") or not os.environ.get("SLICKDEALS_TELEGRAM_CHAT_ID"):
        print("Telegram token or chat ID is not configured", file=sys.stderr)
        return 1
    state_dir = Path.home() / ".local/state/slickdeals-pc-watch"
    result = check_health(
        state_dir / "last-success.txt",
        state_dir / "health-warning.txt",
        int(time.time()),
        send_telegram,
    )
    print(result)
    return 1 if result == "warning_failed" else 0


if __name__ == "__main__":
    sys.exit(main())
