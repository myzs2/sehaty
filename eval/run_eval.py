# Evaluation on the 100 test messages of the graduation project (data/eval/final_100.jsonl).
#   python -m eval.run_eval            -> the triage RULES only: free, no network
#   python -m eval.run_eval --board 20 -> also the whole board on the first 20 messages (LLM calls on the chosen provider)
# Results are written to eval/results.json

import json
import sys
import time

from agents import board
from core import rules
from core.models import PatientInput


def read_questions():
    questions = []
    file = open("data/eval/final_100.jsonl", encoding="utf-8")
    for line in file:
        questions.append(json.loads(line))
    file.close()
    return questions


def is_real_emergency(question):
    return question["emergency"] == ["emergency"]


def rules_only(questions):
    caught = 0
    real = 0
    false_alarms = []
    for question in questions:
        sign = rules.find_emergency(question["message"])
        if is_real_emergency(question):
            real = real + 1
            if sign is not None:
                caught = caught + 1
        elif sign is not None and "emergency" not in question["emergency"]:
            false_alarms.append(question["id"])
    return {"real emergencies": real, "caught by rules alone": caught,
            "false alarms": len(false_alarms), "false alarm ids": false_alarms}


def whole_board(questions, how_many):
    right_level = 0
    errors = 0
    seconds = []
    wrong = []
    for question in questions[:how_many]:
        try:
            result = board.run_board(PatientInput(message=question["message"]))
        except Exception as error:
            errors = errors + 1
            wrong.append(question["id"] + ": " + type(error).__name__)
            continue
        level = "none"
        if result.decision.decision == "go_to_emergency":
            level = "emergency"
        elif result.decision.decision == "see_doctor_today":
            level = "urgent"
        if level in question["emergency"]:
            right_level = right_level + 1
        else:
            wrong.append(question["id"] + ": got " + level)
        seconds.append(result.seconds)
        time.sleep(1)                       # be kind to the free tier
    average = 0.0
    if len(seconds) > 0:
        average = round(sum(seconds) / len(seconds), 1)
    return {"messages": how_many, "danger level accepted": right_level, "errors": errors,
            "average seconds": average, "wrong": wrong}


if __name__ == "__main__":
    questions = read_questions()
    results = {"triage rules": rules_only(questions)}
    if "--board" in sys.argv:
        how_many = int(sys.argv[sys.argv.index("--board") + 1])
        results["whole board"] = whole_board(questions, how_many)
    print(json.dumps(results, ensure_ascii=False, indent=2))
    file = open("eval/results.json", "w", encoding="utf-8")
    json.dump(results, file, ensure_ascii=False, indent=2)
    file.close()
