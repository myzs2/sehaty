# LLM providers. The agents call only ask_llm(prompt) and get a dictionary back.
# To switch provider, change LLM_PROVIDER: no agent changes. Keys are read here and never printed or saved.

import contextvars
import json
import os
import time

import httpx

from infra import config

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/"
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"


class LLMError(Exception):
    pass


# "name=value" lines -> the value of one name. Used for the private files on the owner's laptop
def read_value(path, name):
    if not os.path.exists(path):
        return ""
    file = open(path, encoding="utf-8")
    value = ""
    for line in file:
        line = line.strip()
        if line.startswith(name + "=") or line.startswith(name + " ="):
            value = line.split("=", 1)[1].strip().strip('"').strip("'")
    file.close()
    return value


# The visitor's own Gemini key for THIS request (from the page). A ContextVar keeps one value per request, also in
# the threads where LangGraph runs the specialists, so two visitors never see each other's key. Never saved.
visitor_key = contextvars.ContextVar("visitor_key", default="")


def gemini_keys():
    if visitor_key.get() != "":
        return [visitor_key.get()]                   # the visitor pays with their own free quota
    keys = []
    from_env = os.environ.get("GEMINI_API_KEY", "")
    for key in from_env.split(","):
        if key.strip() != "":
            keys.append(key.strip())
    if len(keys) == 0:
        for number in range(1, 6):
            key = read_value(config.GEMINI_ENV_FILE, "gemini_key" + str(number))
            if key != "":
                keys.append(key)
    return keys


def openrouter_key():
    key = os.environ.get("OPENROUTER_API_KEY", "")
    if key == "":
        key = read_value(config.OPENROUTER_KEY_FILE, config.OPENROUTER_KEY_NAME)
    return key


# the model sometimes wraps JSON in ```json ... ```
def text_to_dict(text):
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.startswith("json"):
            text = text[4:]
    return json.loads(text)


def ask_gemini(prompt):
    keys = gemini_keys()
    if len(keys) == 0:
        raise LLMError("no Gemini key: set GEMINI_API_KEY")
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0, "responseMimeType": "application/json",
                             "thinkingConfig": {"thinkingLevel": "minimal"}},      # little thinking: about 1 second
    }
    last_error = ""
    for model in config.GEMINI_MODELS:
        for key in keys:                                  # a busy key (429) -> the next key
            try:
                response = httpx.post(GEMINI_URL + model.strip() + ":generateContent", json=body,
                                      headers={"x-goog-api-key": key}, timeout=40)
            except httpx.HTTPError as error:
                last_error = type(error).__name__
                continue
            if response.status_code == 200:
                parts = response.json()["candidates"][0]["content"]["parts"]
                text = ""
                for part in parts:
                    if "text" in part and not part.get("thought", False):
                        text = text + part["text"]
                return text_to_dict(text)
            last_error = model + " answered " + str(response.status_code)
            if response.status_code in [404, 503]:
                break                                     # this model is missing or busy: try the next model
    raise LLMError("Gemini failed: " + last_error)


def read_spend():
    if not os.path.exists(config.SPEND_FILE):
        return 0.0
    file = open(config.SPEND_FILE, encoding="utf-8")
    spend = json.load(file)
    file.close()
    return spend["total_usd"]


def add_spend(cost):
    os.makedirs(os.path.dirname(config.SPEND_FILE), exist_ok=True)
    total = read_spend() + cost
    file = open(config.SPEND_FILE, "w", encoding="utf-8")
    json.dump({"total_usd": round(total, 6)}, file)
    file.close()


def ask_openrouter(prompt):
    if read_spend() >= config.OPENROUTER_LIMIT_USD:
        raise LLMError("the paid limit of $" + str(config.OPENROUTER_LIMIT_USD) + " is used")
    key = openrouter_key()
    if key == "":
        raise LLMError("no OpenRouter key: set OPENROUTER_API_KEY")
    body = {
        "model": config.OPENROUTER_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0,
        "max_tokens": 2000,
        "response_format": {"type": "json_object"},
        "usage": {"include": True},                       # OpenRouter returns the cost of this call
    }
    response = httpx.post(OPENROUTER_URL, json=body, headers={"Authorization": "Bearer " + key}, timeout=60)
    if response.status_code != 200:
        raise LLMError("OpenRouter answered " + str(response.status_code))
    data = response.json()
    add_spend(data.get("usage", {}).get("cost", 0.0))
    return text_to_dict(data["choices"][0]["message"]["content"])


# tests: no network. A test puts the answers it wants here: FAKE_REPLIES["PLAN"] = {...}
FAKE_REPLIES = {}


FAKE_SEEN_KEYS = []          # tests check which key a call would have used


def ask_fake(prompt):
    FAKE_SEEN_KEYS.append(visitor_key.get())
    for marker in FAKE_REPLIES:
        if "#" + marker + "#" in prompt:
            return FAKE_REPLIES[marker]
    raise LLMError("no fake reply for this prompt")


def ask_llm(prompt):
    start = time.time()
    if config.LLM_PROVIDER == "fake":
        reply = ask_fake(prompt)
    elif config.LLM_PROVIDER == "openrouter":
        reply = ask_openrouter(prompt)
    else:
        reply = ask_gemini(prompt)
    reply["_seconds"] = round(time.time() - start, 2)
    return reply
