import io
from urllib.parse import parse_qs

from slickdeals_pc_watch import cli
from slickdeals_pc_watch.monitor import Deal


def test_telegram_alert_is_a_deal_candidate_with_direct_link(monkeypatch) -> None:
    monkeypatch.setenv("SLICKDEALS_TELEGRAM_TOKEN", "test-token")
    monkeypatch.setenv("SLICKDEALS_TELEGRAM_CHAT_ID", "123")
    captured = {}

    def fake_urlopen(request, timeout):
        captured.update(parse_qs(request.data.decode()))
        return io.BytesIO(b'{"ok":true}')

    monkeypatch.setattr(cli, "urlopen", fake_urlopen)
    deal = Deal("thread-101", "Lenovo laptop $499", "https://slickdeals.net/f/101-example", "")

    assert cli.send_telegram(deal) is True
    assert captured["chat_id"] == ["123"]
    assert "Frontpage PC deal to review" in captured["text"][0]
    assert "Lenovo laptop $499" in captured["text"][0]
    assert deal.url in captured["text"][0]
    assert "San Diego" in captured["text"][0]
