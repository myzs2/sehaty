# The data contracts (core/models.py) and the business rules (core/rules.py). No network, no models.

import pytest
from pydantic import ValidationError

from core import rules
from core.models import AgentReport, BoardResult, FinalDecision, PatientInput, Plan, TriageResult


def test_input_needs_a_message():
    with pytest.raises(ValidationError):
        PatientInput(message="")


def test_input_rejects_a_wrong_age():
    with pytest.raises(ValidationError):
        PatientInput(message="hi", profile={"age_years": 300})


def test_plan_rejects_an_unknown_agent():
    with pytest.raises(ValidationError):
        Plan(question_en="q", agents=["surgeon"])


def test_result_has_its_own_lists_and_run_id():
    decision = FinalDecision(decision="answer", risk_level="low", needs_human_review=False, summary="ok")
    first = BoardResult(input=PatientInput(message="a"), answer="x", decision=decision)
    second = BoardResult(input=PatientInput(message="b"), answer="y", decision=decision)
    first.traces.append("changed")
    assert second.traces == []                      # default_factory: every result gets a new list
    assert first.run_id != second.run_id


@pytest.mark.parametrize("message", [
    "الحقني بابا مش قادر يتنفس ووشه مايل",
    "ابني بلع شريط كامل من البنادول",
    "My father has chest pain and is sweating a lot",
    "عقرب لدغ ابني في رجله",
])
def test_clear_emergencies_are_caught_by_rules(message):
    assert rules.find_emergency(message) is not None


@pytest.mark.parametrize("message", [
    "ايه علامات الجلطة؟",
    "What are the signs of a seizure?",
    "عندي صداع خفيف من امبارح",
    "ينفع آخد بروفين مع الكونكور؟",
])
def test_no_false_alarm_on_questions(message):
    assert rules.find_emergency(message) is None


def test_emergency_decision_is_critical_and_reviewed():
    triage = TriageResult(level="emergency", sign="seizure", decided_by="rules")
    decision = rules.decide(triage, None, [], [])
    assert decision.decision == "go_to_emergency"
    assert decision.risk_level == "critical"
    assert decision.needs_human_review


def test_serious_medicine_warning_needs_review():
    triage = TriageResult(level="none", decided_by="rules")
    report = AgentReport(agent="medicine", status="ok", risk="high", findings=["WARNING [Major] x"])
    decision = rules.decide(triage, Plan(question_en="q"), [report], [])
    assert decision.decision == "answer_with_warning"
    assert decision.needs_human_review


def test_unproven_quote_needs_review():
    triage = TriageResult(level="none", decided_by="rules")
    report = AgentReport(agent="knowledge", status="ok", findings=["SOURCE [1] x"])
    decision = rules.decide(triage, Plan(question_en="q"), [report], [{"source": 1, "quote": "made up"}])
    assert decision.risk_level == "low"
    assert decision.needs_human_review
