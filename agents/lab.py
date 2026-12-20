# Lab agent: puts each lab number in its MedlinePlus range. The comparison is code, not the model.

from core.models import AgentReport, Citation
from infra import labs

NORMAL_WORDS = ["normal", "desirable", "optimal", "good", "best"]


def run(patient_input, plan):
    findings = []
    citations = []
    risk = "low"
    status = "ok"
    for lab in plan.labs:
        result = labs.check_lab(lab, patient_input.profile, patient_input.message)
        line = "- " + result["test"] + " = " + str(result["value"])
        if result["unit"]:
            line = line + " " + result["unit"]
        if not result["sure"]:
            findings.append(line + ": NUMBER NOT CLEAR, ask the user to write it in digits")
            status = "needs_info"
            continue
        if result["meaning"] == "":
            findings.append(line + ": NO RANGE in our data; ask for the range printed on the lab paper")
            status = "needs_info"
            continue
        findings.append(line + ": " + result["meaning"] + " (MedlinePlus range)")
        citations.append(Citation(number=200 + len(citations) + 1, title=result["test"] + " range", url=result["url"]))
        is_normal = False
        for word in NORMAL_WORDS:
            if word in result["meaning"].lower():
                is_normal = True
        if not is_normal:
            risk = "medium"
    return AgentReport(agent="lab", status=status, risk=risk, findings=findings, citations=citations,
                       metrics={"labs": float(len(plan.labs))})
