# The question limit that protects the free LLM quota on a public server.

from infra import config
from web import limits


def test_a_visitor_is_stopped_after_the_hourly_limit(monkeypatch):
    monkeypatch.setattr(config, "HOURLY_LIMIT_PER_VISITOR", 3)
    limits.asked_by_visitor.clear()
    for number in range(3):
        assert limits.check("1.2.3.4") == ""
    assert limits.check("1.2.3.4") != ""
    assert limits.check("5.6.7.8") == ""            # another visitor is not stopped


def test_the_server_stops_at_the_daily_limit(monkeypatch):
    monkeypatch.setattr(config, "DAILY_LIMIT", 2)
    limits.asked_by_visitor.clear()
    limits.asked_today["day"] = ""
    assert limits.check("a") == ""
    assert limits.check("b") == ""
    assert "daily" in limits.check("c")
