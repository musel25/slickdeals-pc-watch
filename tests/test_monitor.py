import json
import xml.etree.ElementTree as ET

import pytest

from slickdeals_pc_watch.monitor import is_candidate, parse_feed, run_check


def feed(*rows: tuple[str, str]) -> bytes:
    rss = ET.Element("rss")
    channel = ET.SubElement(rss, "channel")
    for deal_id, title in rows:
        item = ET.SubElement(channel, "item")
        ET.SubElement(item, "guid").text = deal_id
        ET.SubElement(item, "title").text = title
        ET.SubElement(item, "link").text = f"https://slickdeals.net/f/{deal_id}-example?utm_source=rss"
        ET.SubElement(item, "description").text = "US online offer"
    return ET.tostring(rss)


def test_parse_frontpage_feed_and_clean_link() -> None:
    deals = parse_feed(feed(("thread-101", "Lenovo laptop $499")))
    assert deals[0].deal_id == "thread-101"
    assert deals[0].title == "Lenovo laptop $499"
    assert deals[0].url == "https://slickdeals.net/f/thread-101-example"


@pytest.mark.parametrize(
    "title",
    [
        "Lenovo ThinkPad laptop $699 + Free Shipping",
        "Beelink mini PC 32GB $399",
        "Gaming desktop with RTX 5070 $999",
        "Samsung 2TB NVMe SSD $120",
        "AMD Radeon RX 9070 graphics card $500",
        "Corsair 850W ATX power supply $85",
        "Beelink SER9 32GB 1TB $599",
        "GMKtec NucBox K8 Plus 32GB $450",
        "AMD Ryzen 7 9800X3D $349",
        "Open-Box ASUS laptop $499 + Free Shipping YMMV",
    ],
)
def test_relevant_pc_hardware(title: str) -> None:
    assert is_candidate(parse_feed(feed(("id", title)))[0]) is True


@pytest.mark.parametrize(
    "title",
    [
        "Laptop backpack $20",
        "Gaming headset $50",
        "USB-C cable $12",
        "Tax software for PC $20",
        "27-inch monitor $160",
        "Select Micro Center Stores: gaming desktop $999",
        "Gaming laptop $699 In-Store Pickup Only",
    ],
)
def test_excludes_unrelated_or_local_only_offers(title: str) -> None:
    assert is_candidate(parse_feed(feed(("id", title)))[0]) is False


def test_seed_existing_feed_then_alert_new_matching_deal_once(tmp_path) -> None:
    state = tmp_path / "state.json"
    sent = []
    initial = feed(("old", "Lenovo laptop $600"))
    updated = feed(("new", "Beelink mini PC $399"), ("old", "Lenovo laptop $600"))

    assert run_check(lambda: initial, lambda deal: sent.append(deal) or True, state) == "seeded"
    assert run_check(lambda: updated, lambda deal: sent.append(deal) or True, state) == "alert_sent"
    assert run_check(lambda: updated, lambda deal: sent.append(deal) or True, state) == "no_match"
    assert [deal.deal_id for deal in sent] == ["new"]


def test_delivery_failure_retries_without_duplicate(tmp_path) -> None:
    state = tmp_path / "state.json"
    run_check(lambda: feed(("old", "USB-C cable $12")), lambda _: True, state)
    updated = feed(("new", "2TB NVMe SSD $120"), ("old", "USB-C cable $12"))

    assert run_check(lambda: updated, lambda _: False, state) == "alert_failed"
    assert "new" not in json.loads(state.read_text())["seen_ids"]
    assert run_check(lambda: updated, lambda _: True, state) == "alert_sent"


def test_bad_feed_does_not_replace_state(tmp_path) -> None:
    state = tmp_path / "state.json"
    run_check(lambda: feed(("old", "Laptop $500")), lambda _: True, state)
    before = state.read_text()
    with pytest.raises(ValueError, match="feed"):
        run_check(lambda: b"<html>blocked</html>", lambda _: True, state)
    assert state.read_text() == before
