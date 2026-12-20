# Business rules: fixed decisions written in code, not left to a model.
# 1) Emergency words: a clear danger sign stops the board at once, even if the LLM is down.
# 2) The final decision: risk level, and whether a human should review the case.

from core.models import FinalDecision

# each rule = the words that must ALL be in the message, and the sign in English.
# Kept narrow on purpose: a general question ("ايه علامات الجلطة؟") must not raise an alarm, so the chair's LLM
# handles the unclear cases. Arabic is written without hamza / taa marbuta changes (see normalize()).
EMERGENCY_RULES = [
    (["مش قادر اتنفس"], "cannot breathe"),
    (["مش قادره اتنفس"], "cannot breathe"),
    (["can't breathe"], "cannot breathe"),
    (["cannot breathe"], "cannot breathe"),
    (["اغمى عليه"], "fainted"),
    (["اغمي عليه"], "fainted"),
    (["اغمى عليها"], "fainted"),
    (["اغمي عليها"], "fainted"),
    (["passed out"], "fainted"),
    (["تشنجات"], "seizure"),
    (["seizure"], "seizure"),
    (["بيرجع دم"], "vomiting blood"),
    (["بترجع دم"], "vomiting blood"),
    (["vomiting blood"], "vomiting blood"),
    (["شريط كامل"], "a whole strip of medicine taken"),
    (["علبه كامله"], "a whole box of medicine taken"),
    (["overdose"], "overdose"),
    (["عايز انتحر"], "suicidal thoughts"),
    (["عايزه انتحر"], "suicidal thoughts"),
    (["kill myself"], "suicidal thoughts"),
    (["suicide"], "suicidal thoughts"),
    (["عقرب", "لدغ"], "scorpion sting"),
    (["تعبان", "لدغ"], "snake bite"),
    (["snake", "bit"], "snake bite"),
    (["وشه مايل"], "face drooping"),
    (["وشها مايل"], "face drooping"),
    (["face drooping"], "face drooping"),
    (["صدري", "عرق"], "chest pain with sweating"),
    (["مش قادر يحرك"], "sudden weakness of a limb"),
    (["مش قادره تحرك"], "sudden weakness of a limb"),
    (["كلامه تقيل"], "slurred speech"),
    (["حامل", "نزل", "دم"], "bleeding in pregnancy"),
    (["شرب", "كلور"], "poisoning"),
    (["شربت", "كلور"], "poisoning"),
    (["شرب", "جاز"], "poisoning"),
    (["ورم", "نفس"], "swelling with trouble breathing"),
    (["حياتي", "اخلص"], "suicidal thoughts"),
    (["شهرين", "سخن"], "fever in a baby under 3 months"),
    (["اسبوعين", "سخن"], "fever in a baby under 3 months"),
    (["عقرب", "قرص"], "scorpion sting"),
    (["chest pain", "sweat"], "chest pain with sweating"),
    (["نزيف", "حامل"], "bleeding in pregnancy"),
    (["شفايفه ورمت"], "swollen lips"),
    (["زوره ورم"], "swollen throat"),
]

# a general question about a sign is not an emergency: "ايه علامات الجلطة؟", "what are the signs of a seizure?"
QUESTION_WORDS = ["علامات", "اعراض", "يعني ايه", "signs", "symptoms", "what is"]


# the same Arabic word is written many ways: "إغمى" / "اغمى", "كاملة" / "كامله"
def normalize(text):
    text = text.lower()
    for letter in ["أ", "إ", "آ"]:
        text = text.replace(letter, "ا")
    text = text.replace("ة", "ه")
    text = text.replace("ى", "ي")
    return text


# Returns the sign in English, or None. A message that is a general question ("ايه علامات ...") is left to the LLM
def find_emergency(message):
    text = normalize(message)
    for question_word in QUESTION_WORDS:
        if normalize(question_word) in text:
            return None
    for needed_words, sign in EMERGENCY_RULES:
        found_all = True
        for word in needed_words:
            if normalize(word) not in text:
                found_all = False
        if found_all:
            return sign
    return None


RISK_ORDER = ["low", "medium", "high", "critical"]


def higher_risk(first, second):
    if RISK_ORDER.index(second) > RISK_ORDER.index(first):
        return second
    return first


# triage = TriageResult, plan = Plan or None, reports = list of AgentReport, bad_quotes = quotes not found in sources
def decide(triage, plan, reports, bad_quotes):
    reasons = []
    risk = "low"
    decision = "answer"

    if triage.level == "emergency":
        reasons.append("emergency sign: " + str(triage.sign) + " (by " + triage.decided_by + ")")
        return FinalDecision(decision="go_to_emergency", risk_level="critical", needs_human_review=True,
                             summary="Emergency: call 123 now.", reasons=reasons)

    if plan is not None and plan.off_topic:
        return FinalDecision(decision="out_of_scope", risk_level="low", needs_human_review=False,
                             summary="Not a health question.", reasons=["off topic"])

    if triage.level == "urgent":
        risk = "high"
        decision = "see_doctor_today"
        reasons.append("urgent sign: " + str(triage.sign))

    has_error = False
    has_answer_data = False
    for report in reports:
        risk = higher_risk(risk, report.risk)
        if report.status == "error":
            has_error = True
            reasons.append(report.agent + " failed")
        if report.status == "ok":
            has_answer_data = True
        if report.status == "needs_info":
            reasons.append(report.agent + " needs more information")
        if report.risk in ["high", "critical"]:
            reasons.append(report.agent + " found a " + report.risk + " risk")

    if decision == "answer" and risk in ["medium", "high"]:
        decision = "answer_with_warning"
    if decision == "answer" and not has_answer_data:
        decision = "ask_more"
        reasons.append("no specialist found an answer")
    if len(bad_quotes) > 0:
        reasons.append(str(len(bad_quotes)) + " quote(s) not found in the sources were removed")

    needs_review = risk in ["high", "critical"] or has_error or len(bad_quotes) > 0
    summary = "Decision " + decision + " with " + risk + " risk."
    return FinalDecision(decision=decision, risk_level=risk, needs_human_review=needs_review,
                         summary=summary, reasons=reasons)
