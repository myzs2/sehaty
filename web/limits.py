# Protect the free LLM quota on a public server: each visitor (IP address) may ask a few questions per hour,
# and the whole server a fixed number per day. Kept in memory: a restart starts the counts again.

import time

from infra import config

asked_by_visitor = {}        # ip -> list of times (seconds) of the questions in the last hour
asked_today = {"day": "", "count": 0}


def today():
    return time.strftime("%Y-%m-%d", time.gmtime())


# returns "" when the question may go on, otherwise the reason in English
def check(ip):
    now = time.time()
    if asked_today["day"] != today():
        asked_today["day"] = today()
        asked_today["count"] = 0
    if asked_today["count"] >= config.DAILY_LIMIT:
        return "The daily limit of this free demo is reached. Please try again tomorrow."

    recent = []
    for moment in asked_by_visitor.get(ip, []):
        if now - moment < 3600:
            recent.append(moment)
    if len(recent) >= config.HOURLY_LIMIT_PER_VISITOR:
        asked_by_visitor[ip] = recent
        return "You asked many questions in the last hour. Please try again later."

    recent.append(now)
    asked_by_visitor[ip] = recent
    asked_today["count"] = asked_today["count"] + 1
    return ""
