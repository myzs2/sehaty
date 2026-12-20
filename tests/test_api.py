# The web layer: the visitor's own key, and what happens without any key. Fake LLM, no network.

import pytest
from fastapi.testclient import TestClient

from infra import config, llm
from web import api, limits

client = TestClient(api.app)

PLAN = {"question_en": "q", "keywords": "k", "agents": ["lab", "care"], "emergency": "none", "emergency_sign": None,
        "medicines": [], "prescribed": None, "foods": [], "labs": [{"test": "A1C", "value": 6.1, "unit": None}],
        "reminder": {"medicine": "Glucophage", "times": ["08:00"]}, "off_topic": False, "language": "en"}


@pytest.fixture(autouse=True)
def fake_llm(monkeypatch):
    monkeypatch.setattr(config, "LLM_PROVIDER", "fake")
    llm.FAKE_REPLIES.clear()
    llm.FAKE_REPLIES["PLAN"] = PLAN
    llm.FAKE_REPLIES["ANSWER"] = {"answer": "ok", "quotes": []}
    llm.FAKE_SEEN_KEYS.clear()
    limits.asked_by_visitor.clear()
    yield
    llm.FAKE_REPLIES.clear()


def test_the_visitor_key_is_used_for_every_call_and_then_forgotten():
    response = client.post("/api/ask", json={"message": "A1C 6.1, remind me"}, headers={"X-Gemini-Key": "visitor-1"})
    assert response.status_code == 200
    assert llm.FAKE_SEEN_KEYS == ["visitor-1", "visitor-1"]          # the plan and the answer
    assert llm.visitor_key.get() == ""                                # nothing is left for the next request


def test_without_any_key_the_page_asks_for_one(monkeypatch):
    monkeypatch.setattr(config, "LLM_PROVIDER", "gemini")
    monkeypatch.setattr(llm, "gemini_keys", no_keys)
    response = client.post("/api/ask", json={"message": "hi"})
    assert response.status_code == 401


def test_the_shared_key_is_limited(monkeypatch):
    monkeypatch.setattr(config, "HOURLY_LIMIT_PER_VISITOR", 1)
    assert client.post("/api/ask", json={"message": "A1C 6.1"}).status_code == 200
    assert client.post("/api/ask", json={"message": "A1C 6.1"}).status_code == 429
    own = client.post("/api/ask", json={"message": "A1C 6.1"}, headers={"X-Gemini-Key": "visitor-2"})
    assert own.status_code == 200                                     # a visitor with their own key is not limited


def no_keys():
    return []
