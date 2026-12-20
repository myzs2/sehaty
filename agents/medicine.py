# Medicine-safety agent: checks the named medicines with the Egyptian medicine engine (interactions, allergies,
# diseases, pregnancy, age, foods) and compares a substitute with the prescribed medicine. Warnings come from data.

from core.models import AgentReport, Citation
from infra import medicines

MAX_WARNINGS = 5
SERIOUS = ["CONTRAINDICATED", "Major"]


NOT_AVAILABLE = "The medicine safety check is not available in this online version. Ask a pharmacist before mixing medicines."


def run(patient_input, plan):
    if not medicines.available():
        return AgentReport(agent="medicine", status="no_data", risk="medium", findings=[NOT_AVAILABLE])
    profile = patient_input.profile
    findings = []
    citations = []
    risk = "low"
    status = "ok"

    names = list(plan.medicines)
    if plan.prescribed is not None and len(names) >= 2:
        other = names[0]
        if other == plan.prescribed:
            other = names[1]
        compared = medicines.compare_substitute(plan.prescribed, other, profile)
        findings.append("SUBSTITUTE " + other + " instead of " + plan.prescribed + ": " + compared["message"])
        names = [other]

    result = medicines.check_medicines(names, profile, plan.foods)
    for product in result["products"]:
        findings.append("- " + product["written"] + " = " + product["name"] + " (active: " + ", ".join(product["ingredients"]) + ")")
    for item in result["choose"]:
        options = []
        for option in item["options"][:4]:
            options.append(option["name"])
        findings.append("- " + item["written"] + ": ASK which one: " + ", ".join(options))
        status = "needs_info"
    for name in result["not_found"]:
        findings.append("- " + str(name) + ": not found in the Egyptian medicine list, NOT checked")
        status = "needs_info"

    number = 0
    for warning in result["warnings"][:MAX_WARNINGS]:
        level = warning["level"] or "not rated"
        findings.append("WARNING [" + level + "] " + warning["title"] + ": " + warning["detail"])
        number = number + 1
        citations.append(Citation(number=100 + number, title=warning["title"], url=str(warning["source"])))
        if level in SERIOUS:
            risk = "high"
        elif risk == "low":
            risk = "medium"
    if len(result["warnings"]) == 0 and len(result["products"]) > 0 and status == "ok":
        findings.append("No known problem was found in what was checked.")
    for note in result["not_checked"][:4]:
        findings.append("NOT CHECKED: " + note)

    metrics = {"medicines_found": float(len(result["products"])), "warnings": float(len(result["warnings"]))}
    return AgentReport(agent="medicine", status=status, risk=risk, findings=findings, citations=citations, metrics=metrics)
