"""Select new PC offers from the Slickdeals Frontpage RSS feed."""

from __future__ import annotations

import json
import os
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Callable
from urllib.request import Request, urlopen

FEED_URL = "https://feeds.feedburner.com/SlickdealsnetFP"
MAX_SEEN = 500

_PC_HARDWARE = re.compile(
    r"\b(?:laptop|notebook|chromebook|macbook|thinkpad|ideapad|zenbook|vivobook|"
    r"probook|elitebook|latitude|desktop|workstation|mini[ -]?pc|nuc|mac mini|"
    r"mac studio|imac|graphics card|gpu|geforce|radeon|rtx ?[3-9]\d{3}|"
    r"rx ?[5-9]\d{3}|processor|cpu|motherboard|nvme|ssd|ddr[45]|ram|"
    r"memory|power supply|psu|pc case|computer case|cpu cooler|"
    r"beelink|gmk(?:tec)?|geekom|minisforum|nucbox|ryzen|intel core)\b",
    re.IGNORECASE,
)
_EXCLUDED_PRODUCT = re.compile(
    r"\b(?:backpack|laptop bag|laptop sleeve|laptop stand|laptop charger|"
    r"headset|keyboard|mouse|monitor|cable|dock|software|ssd enclosure|"
    r"memory foam|ram mount)\b",
    re.IGNORECASE,
)
_LOCAL_ONLY = re.compile(
    r"\b(?:in[ -]?store (?:pickup )?only|"
    r"pickup only|select [\w ]+ stores)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Deal:
    deal_id: str
    title: str
    url: str
    description: str


def parse_feed(raw: bytes) -> list[Deal]:
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        raise ValueError("feed is not valid XML") from exc
    channel = root.find("channel") if root.tag == "rss" else None
    if channel is None:
        raise ValueError("feed is not RSS")
    items = channel.findall("item")
    if not items:
        raise ValueError("feed contains no items")
    deals = []
    for item in items:
        deal_id = item.findtext("guid")
        title = item.findtext("title")
        url = item.findtext("link")
        if not deal_id or not title or not url or not url.startswith("https://slickdeals.net/f/"):
            raise ValueError("feed item is invalid")
        deals.append(Deal(deal_id, title.strip(), url.split("?", 1)[0], item.findtext("description") or ""))
    return deals


def is_candidate(deal: Deal) -> bool:
    if _EXCLUDED_PRODUCT.search(deal.title) or not _PC_HARDWARE.search(deal.title):
        return False
    return _LOCAL_ONLY.search(deal.title + " " + deal.description[:400]) is None


def fetch_feed() -> bytes:
    request = Request(FEED_URL, headers={"User-Agent": "slickdeals-pc-watch/0.1"})
    with urlopen(request, timeout=20) as response:
        if response.status != 200:
            raise RuntimeError(f"feed returned HTTP {response.status}")
        return response.read(1_000_000)


def _write_state(path: Path, seen_ids: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        temporary.write_text(json.dumps({"seen_ids": seen_ids[-MAX_SEEN:]}) + "\n")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def run_check(fetch: Callable[[], bytes], notify: Callable[[Deal], bool], state_path: Path) -> str:
    deals = parse_feed(fetch())
    if not state_path.exists():
        _write_state(state_path, [deal.deal_id for deal in deals])
        return "seeded"

    state = json.loads(state_path.read_text())
    seen_ids = state.get("seen_ids")
    if not isinstance(seen_ids, list) or any(not isinstance(value, str) for value in seen_ids):
        raise ValueError("deal state is invalid")
    seen = set(seen_ids)
    sent = False
    for deal in deals:
        if deal.deal_id in seen:
            continue
        if is_candidate(deal):
            if not notify(deal):
                _write_state(state_path, seen_ids)
                return "alert_failed"
            sent = True
        seen.add(deal.deal_id)
        seen_ids.append(deal.deal_id)
        _write_state(state_path, seen_ids)
    return "alert_sent" if sent else "no_match"
