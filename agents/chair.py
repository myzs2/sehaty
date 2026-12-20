# The chair (supervisor): plans which specialists work, then writes the final reply from their reports.
# It never invents medical facts: the reply may only use what the reports contain.

import json
import os

from core.models import Plan
from infra import llm

PROMPTS_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "prompts")


def read_prompt(name):
    file = open(os.path.join(PROMPTS_FOLDER, name + ".txt"), encoding="utf-8")
    text = file.read()
    file.close()
    return text


def profile_text(profile):
    return json.dumps(profile.model_dump(exclude_none=True), ensure_ascii=False)


def make_plan(patient_input):
    prompt = read_prompt("plan")
    prompt = prompt.replace("{{PROFILE}}", profile_text(patient_input.profile))
    prompt = prompt.replace("{{MESSAGE}}", patient_input.message)
    reply = llm.ask_llm(prompt)
    reply.pop("_seconds", None)
    plan = Plan.model_validate(reply)                 # a wrong shape from the model stops here

    # the code fixes what the model sometimes forgets
    if len(plan.medicines) == 0 and "medicine" in plan.agents:
        plan.agents.remove("medicine")
    if len(plan.labs) == 0 and "lab" in plan.agents:
        plan.agents.remove("lab")
    if len(plan.labs) > 0 and "lab" not in plan.agents:
        plan.agents.append("lab")
    if plan.reminder is not None and "care" not in plan.agents:
        plan.agents.append("care")
    if plan.reminder is None and "care" in plan.agents:
        plan.agents.remove("care")
    if not plan.off_topic and len(plan.agents) == 0:
        plan.agents.append("knowledge")
    return plan


def reports_text(reports):
    parts = []
    for report in reports:
        part = "## " + report.agent.upper() + " (status: " + report.status + ", risk: " + report.risk + ")\n"
        part = part + "\n".join(report.findings)
        parts.append(part)
    return "\n\n".join(parts)


# returns (answer text, list of {"source": n, "quote": "..."})
def write_answer(patient_input, plan, reports, triage):
    prompt = read_prompt("answer")
    prompt = prompt.replace("{{LANGUAGE}}", plan.language)
    prompt = prompt.replace("{{EMERGENCY}}", triage.level)
    prompt = prompt.replace("{{MESSAGE}}", patient_input.message)
    prompt = prompt.replace("{{PROFILE}}", profile_text(patient_input.profile))
    prompt = prompt.replace("{{REPORTS}}", reports_text(reports))
    reply = llm.ask_llm(prompt)
    quotes = reply.get("quotes", [])
    if not isinstance(quotes, list):
        quotes = []
    return str(reply.get("answer", "")), quotes


OFF_TOPIC_AR = "أنا مساعد صحي، أقدر أساعدك في الأسئلة الطبية والأدوية والتحاليل. اسألني عن أي حاجة تخص صحتك."
OFF_TOPIC_EN = "I am a health assistant. I can help with medical questions, medicines and lab results."


def off_topic_reply(plan):
    if plan.language == "en":
        return OFF_TOPIC_EN
    return OFF_TOPIC_AR
