# Triage agent: runs FIRST on every message. Fixed rules in code catch clear danger signs at once, with no LLM call,
# so an emergency is caught even if the LLM provider is down. Unclear cases are decided by the chair's plan later.

from core import rules
from core.models import TriageResult


def run(patient_input):
    sign = rules.find_emergency(patient_input.message)
    if sign is not None:
        return TriageResult(level="emergency", sign=sign, decided_by="rules")
    return TriageResult(level="none", sign=None, decided_by="rules")


# after the chair's plan: the higher level of the two wins
def merge_with_plan(triage, plan):
    order = ["none", "urgent", "emergency"]
    if order.index(plan.emergency) > order.index(triage.level):
        return TriageResult(level=plan.emergency, sign=plan.emergency_sign, decided_by="llm")
    return triage


EMERGENCY_REPLY_AR = ("🚨 اتصل بالإسعاف 123 فوراً، أو روح أقرب طوارئ دلوقتي.\n"
                      "العلامة اللي ذكرتها ({sign}) ممكن تكون خطر على الحياة، ومش هينفع نستنى إجابة من الشات.\n"
                      "خلي حد جنبك لحد ما توصل المساعدة.")
EMERGENCY_REPLY_EN = ("🚨 Call an ambulance (123 in Egypt) or go to the nearest emergency room now.\n"
                      "The sign you described ({sign}) can be life-threatening; do not wait for a chat answer.\n"
                      "Keep someone with you until help arrives.")


def emergency_reply(sign, message):
    for letter in message:
        if "\u0600" <= letter <= "\u06ff":
            return EMERGENCY_REPLY_AR.replace("{sign}", str(sign))
    return EMERGENCY_REPLY_EN.replace("{sign}", str(sign))
