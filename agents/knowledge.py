# Knowledge agent: finds the MedlinePlus chunks that answer the question, with their links.

from core.models import AgentReport, Citation
from infra import config, knowledge


def run(patient_input, plan):
    best = knowledge.search(plan.question_en, plan.keywords)
    metrics = {"chunks": float(len(best))}
    if len(best) > 0:
        metrics["best_score"] = round(best[0]["score"], 3)
    if not knowledge.has_answer(best):
        return AgentReport(agent="knowledge", status="no_data",
                           findings=["The library has no page about this question."], metrics=metrics)

    findings = []
    citations = []
    number = 0
    for chunk in best:
        if chunk["score"] < config.CUT_OFF:            # a weak chunk is dropped, even among the best 5
            continue
        number = number + 1
        findings.append("SOURCE [" + str(number) + "] " + chunk["header"] + " (" + chunk["url"] + "):\n" + chunk["text"])
        citations.append(Citation(number=number, title=chunk["header"], url=chunk["url"]))
    return AgentReport(agent="knowledge", status="ok", findings=findings, citations=citations, metrics=metrics)
