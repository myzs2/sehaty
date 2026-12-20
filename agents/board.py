# The board: the LangGraph that connects the agents.
#
#   triage --(clear emergency)--> emergency --> reviewer
#      |
#      v
#   chair_plan --(off topic)--> off_topic --> reviewer
#      |
#      +--> knowledge --+
#      +--> medicine  --+--> chair_answer --> reviewer --> END
#      +--> lab       --+
#      +--> care      --+
#
# The specialists chosen by the chair run in parallel. "reports" and "traces" are lists that LangGraph joins
# (operator.add) when several agents write to them in the same step.

import operator
import time
from typing import Annotated, Any, TypedDict

from langgraph.graph import END, START, StateGraph

from agents import care, chair, knowledge, lab, medicine, reviewer, triage
from core.models import AgentReport, BoardResult, StepTrace

SPECIALISTS = {"knowledge": knowledge, "medicine": medicine, "lab": lab, "care": care}


class BoardState(TypedDict, total=False):        # TypedDict is the shape LangGraph asks for
    patient_input: Any
    triage: Any
    plan: Any
    reports: Annotated[list, operator.add]
    traces: Annotated[list, operator.add]
    answer: str
    quotes: list
    result: Any


def trace(speaker, step_type, content, start):
    return StepTrace(speaker=speaker, step_type=step_type, content=content, seconds=round(time.time() - start, 2))


def triage_node(state):
    start = time.time()
    result = triage.run(state["patient_input"])
    text = "level " + result.level
    if result.sign:
        text = text + ": " + result.sign
    return {"triage": result, "traces": [trace("triage", "check", text + " (rules)", start)]}


def after_triage(state):
    if state["triage"].level == "emergency":
        return "emergency"
    return "chair_plan"


def emergency_node(state):
    start = time.time()
    answer = triage.emergency_reply(state["triage"].sign, state["patient_input"].message)
    return {"answer": answer, "quotes": [], "traces": [trace("chair", "answer", "fixed emergency reply, no LLM", start)]}


def chair_plan_node(state):
    start = time.time()
    try:
        plan = chair.make_plan(state["patient_input"])
    except Exception as error:
        message = "plan failed: " + type(error).__name__ + ": " + str(error)[:150]
        return {"plan": None, "traces": [trace("chair", "error", message, start)]}
    merged = triage.merge_with_plan(state["triage"], plan)
    text = "agents " + ", ".join(plan.agents) + "; danger " + plan.emergency
    return {"plan": plan, "triage": merged, "traces": [trace("chair", "route", text, start)]}


def after_plan(state):
    plan = state.get("plan")
    if plan is None:
        return ["failed"]
    if plan.off_topic:
        return ["off_topic"]
    return list(plan.agents)


def failed_node(state):
    answer = "حصلت مشكلة مؤقتة في الخدمة، جرب تاني بعد شوية. لو الحالة خطيرة اتصل بالإسعاف 123."
    return {"answer": answer, "quotes": []}


def off_topic_node(state):
    return {"answer": chair.off_topic_reply(state["plan"]), "quotes": []}


# one function makes the node of each specialist
def make_specialist_node(name):
    module = SPECIALISTS[name]

    def node(state):
        start = time.time()
        try:
            report = module.run(state["patient_input"], state["plan"])
        except Exception as error:
            report = AgentReport(agent=name, status="error", findings=["This check failed: " + type(error).__name__])
        text = report.status + ", risk " + report.risk + ", " + str(len(report.findings)) + " findings"
        return {"reports": [report], "traces": [trace(name, "tool", text, start)]}

    return node


def chair_answer_node(state):
    start = time.time()
    reports = state.get("reports", [])
    try:
        answer, quotes = chair.write_answer(state["patient_input"], state["plan"], reports, state["triage"])
    except Exception as error:
        lines = []
        for report in reports:
            for finding in report.findings:
                if not finding.startswith("SOURCE"):
                    lines.append(finding)
        answer = "مقدرتش أكتب الرد دلوقتي. دي نتايج الفحص من غير شرح:\n" + "\n".join(lines)
        return {"answer": answer, "quotes": [], "traces": [trace("chair", "error", "answer failed: " + type(error).__name__, start)]}
    if state["triage"].level == "emergency" and "123" not in answer:
        answer = triage.emergency_reply(state["triage"].sign, state["patient_input"].message) + "\n\n" + answer
    return {"answer": answer, "quotes": quotes, "traces": [trace("chair", "answer", str(len(quotes)) + " quotes given", start)]}


def reviewer_node(state):
    start = time.time()
    reports = state.get("reports", [])
    citations, bad, decision = reviewer.run(state["triage"], state.get("plan"), reports, state.get("quotes", []),
                                             state["answer"])
    text = decision.decision + ", risk " + decision.risk_level + ", review " + str(decision.needs_human_review)
    if len(bad) > 0:
        text = text + ", removed " + str(len(bad)) + " unproven quote(s)"
    traces = state.get("traces", []) + [trace("reviewer", "decision", text, start)]
    result = BoardResult(input=state["patient_input"], plan=state.get("plan"), reports=reports, answer=state["answer"],
                         citations=citations, decision=decision, traces=traces)
    return {"result": result}


def build():
    graph = StateGraph(BoardState)
    graph.add_node("triage", triage_node)
    graph.add_node("emergency", emergency_node)
    graph.add_node("chair_plan", chair_plan_node)
    graph.add_node("failed", failed_node)
    graph.add_node("off_topic", off_topic_node)
    for name in SPECIALISTS:
        graph.add_node(name, make_specialist_node(name))
    graph.add_node("chair_answer", chair_answer_node)
    graph.add_node("reviewer", reviewer_node)

    graph.add_edge(START, "triage")
    graph.add_conditional_edges("triage", after_triage, ["emergency", "chair_plan"])
    graph.add_edge("emergency", "reviewer")
    choices = ["failed", "off_topic"] + list(SPECIALISTS)
    graph.add_conditional_edges("chair_plan", after_plan, choices)
    graph.add_edge("failed", "reviewer")
    graph.add_edge("off_topic", "reviewer")
    for name in SPECIALISTS:
        graph.add_edge(name, "chair_answer")
    graph.add_edge("chair_answer", "reviewer")
    graph.add_edge("reviewer", END)
    return graph.compile()


board = None


# the one function the web layer calls: PatientInput -> BoardResult
def run_board(patient_input):
    global board
    if board is None:
        board = build()
    start = time.time()
    state = board.invoke({"patient_input": patient_input, "reports": [], "traces": []})
    result = state["result"]
    result.seconds = round(time.time() - start, 2)
    return result
