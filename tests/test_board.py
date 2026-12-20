# The whole board with the "fake" LLM provider: no network and no money. The medicine engine and the lab ranges are
# real. The knowledge library is left out here (it loads 2 models); tests/test_knowledge.py covers it.

import pytest

from agents import board, reviewer
from core.models import AgentReport, Citation, PatientInput
from infra import config, llm, medicines


@pytest.fixture(autouse=True)
def fake_llm(monkeypatch):
    monkeypatch.setattr(config, "LLM_PROVIDER", "fake")
    llm.FAKE_REPLIES.clear()
    yield
    llm.FAKE_REPLIES.clear()


def plan_reply(**changes):
    plan = {"question_en": "q", "keywords": "k", "agents": [], "emergency": "none", "emergency_sign": None,
            "medicines": [], "prescribed": None, "foods": [], "labs": [], "reminder": None, "off_topic": False,
            "language": "ar"}
    plan.update(changes)
    return plan


def test_emergency_stops_before_any_llm_call():
    result = board.run_board(PatientInput(message="ابني بلع شريط كامل من البنادول"))   # no fake reply: an LLM call would fail
    assert result.decision.decision == "go_to_emergency"
    assert "123" in result.answer
    assert result.plan is None
    assert result.traces[0].speaker == "triage"


def test_llm_can_raise_the_danger_level():
    llm.FAKE_REPLIES["PLAN"] = plan_reply(emergency="urgent", emergency_sign="fever for 4 days", agents=["care"],
                                          reminder={"medicine": "Panadol", "times": ["08:00"]})
    llm.FAKE_REPLIES["ANSWER"] = {"answer": "روح للدكتور النهارده.", "quotes": []}
    result = board.run_board(PatientInput(message="سخن بقاله 4 أيام"))
    assert result.decision.decision == "see_doctor_today"
    assert result.decision.risk_level == "high"


@pytest.mark.skipif(not medicines.available(), reason="the medicine data is private and not in this copy")
def test_lab_and_medicine_run_together():
    llm.FAKE_REPLIES["PLAN"] = plan_reply(agents=["lab", "medicine"], medicines=["بروفين"],
                                          labs=[{"test": "A1C", "value": 6.1, "unit": None}])
    llm.FAKE_REPLIES["ANSWER"] = {"answer": "ok", "quotes": []}
    message = "التراكمي 6.1 وعايز آخد بروفين"
    profile = {"age_years": 60, "sex": "male", "medicines": ["Marevan"], "conditions": [], "allergies": []}
    result = board.run_board(PatientInput(message=message, profile=profile))
    agents = []
    for report in result.reports:
        agents.append(report.agent)
    assert sorted(agents) == ["lab", "medicine"]
    lab_report = result.reports[agents.index("lab")]
    assert "prediabetes" in lab_report.findings[0]
    medicine_report = result.reports[agents.index("medicine")]
    assert medicine_report.risk == "high"                       # ibuprofen with warfarin
    assert result.decision.needs_human_review


def test_off_topic():
    llm.FAKE_REPLIES["PLAN"] = plan_reply(off_topic=True)
    result = board.run_board(PatientInput(message="مين كسب الماتش امبارح؟"))
    assert result.decision.decision == "out_of_scope"


def test_provider_failure_gives_a_safe_reply():
    result = board.run_board(PatientInput(message="عندي كحة"))       # no fake reply = the provider fails
    assert "123" in result.answer
    assert result.traces[1].step_type == "error"


def test_reviewer_removes_a_made_up_quote():
    report = AgentReport(agent="knowledge", status="ok",
                         findings=["SOURCE [1] Cold (url):\nAntibiotics will not help with a cold."],
                         citations=[Citation(number=1, title="Cold", url="https://medlineplus.gov/commoncold.html")])
    quotes = [{"source": 1, "quote": "Antibiotics will not help with a cold."},
              {"source": 1, "quote": "Antibiotics cure every cold in two days."}]
    checked, bad = reviewer.check_quotes(quotes, [report])
    assert len(checked) == 1
    assert len(bad) == 1


def test_medicine_without_data_is_safe(monkeypatch):
    monkeypatch.setattr(medicines, "available", no_data)
    llm.FAKE_REPLIES["PLAN"] = plan_reply(agents=["medicine"], medicines=["Brufen"])
    llm.FAKE_REPLIES["ANSWER"] = {"answer": "ask a pharmacist", "quotes": []}
    result = board.run_board(PatientInput(message="Brufen with Marevan?"))
    assert result.reports[0].status == "no_data"
    assert result.decision.decision == "ask_more" or result.decision.decision == "answer_with_warning"


def no_data():
    return False
