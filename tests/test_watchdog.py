from slickdeals_pc_watch.watchdog import check_health


def test_warns_once_after_three_missed_checks(tmp_path) -> None:
    heartbeat = tmp_path / "last-success.txt"
    marker = tmp_path / "warning.txt"
    heartbeat.write_text("1000\n")
    messages = []

    def send(message: str) -> bool:
        messages.append(message)
        return True

    assert check_health(heartbeat, marker, 1899, send) == "healthy"
    assert check_health(heartbeat, marker, 1900, send) == "warning_sent"
    assert check_health(heartbeat, marker, 2500, send) == "warning_already_sent"
    assert len(messages) == 1

    heartbeat.write_text("2600\n")
    assert check_health(heartbeat, marker, 2601, send) == "healthy"
    assert check_health(heartbeat, marker, 3500, send) == "warning_sent"
    assert len(messages) == 2


def test_failed_warning_retries(tmp_path) -> None:
    heartbeat = tmp_path / "last-success.txt"
    marker = tmp_path / "warning.txt"
    heartbeat.write_text("1000\n")

    assert check_health(heartbeat, marker, 1900, lambda _: False) == "warning_failed"
    assert not marker.exists()
    assert check_health(heartbeat, marker, 1901, lambda _: True) == "warning_sent"
