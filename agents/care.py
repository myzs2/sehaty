# Care agent: turns a reminder request into a clear schedule. Nothing is stored on the server: the page keeps the
# profile and reminders in the user's own browser (privacy by design).

from core.models import AgentReport

DEFAULT_TIMES = ["09:00"]


def run(patient_input, plan):
    reminder = plan.reminder
    if reminder is None:
        return AgentReport(agent="care", status="no_data", findings=["No reminder was asked for."])
    times = list(reminder.times)
    if len(times) == 0:
        times = DEFAULT_TIMES
    line = "REMINDER: " + reminder.medicine + " at " + ", ".join(times)
    if reminder.days is not None:
        line = line + " for " + str(reminder.days) + " days"
    findings = [line, "The page saves this reminder in the user's browser only."]
    if reminder.medicine not in patient_input.profile.medicines:
        findings.append("Offer to add " + reminder.medicine + " to the profile, so the medicine check knows it.")
    return AgentReport(agent="care", status="ok", findings=findings, metrics={"times": float(len(times))})
