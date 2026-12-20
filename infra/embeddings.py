# Text -> vectors through the Gemini API (free tier). Used by the light version, which has no local model:
# the server stays small enough for a free host. The keys are read by infra/llm.py and never printed.

import time

import httpx
import numpy

from infra import llm

MODEL = "gemini-embedding-001"
SIZE = 768
URL = "https://generativelanguage.googleapis.com/v1beta/models/" + MODEL + ":batchEmbedContents"
BATCH = 100                     # the API takes at most 100 texts in one call


class EmbeddingError(Exception):
    pass


# with fewer than 3072 numbers Google asks us to normalise each vector (length 1), so cosine works
def normalize(vectors):
    lengths = numpy.linalg.norm(vectors, axis=1, keepdims=True)
    lengths[lengths == 0] = 1.0
    return vectors / lengths


# task: "RETRIEVAL_DOCUMENT" for the library chunks, "RETRIEVAL_QUERY" for a question
def embed_batch(texts, task, keys, start_key):
    requests = []
    for text in texts:
        requests.append({"model": "models/" + MODEL, "content": {"parts": [{"text": text}]},
                         "taskType": task, "outputDimensionality": SIZE})
    tries = 0
    key_number = start_key
    while tries < len(keys) * 4:
        key = keys[key_number % len(keys)]
        try:
            response = httpx.post(URL, json={"requests": requests}, headers={"x-goog-api-key": key}, timeout=60)
        except httpx.HTTPError:
            response = None
        if response is not None and response.status_code == 200:
            values = []
            for item in response.json()["embeddings"]:
                values.append(item["values"])
            return numpy.array(values, dtype=numpy.float32), key_number
        tries = tries + 1
        key_number = key_number + 1                        # a busy key -> the next key
        if tries % len(keys) == 0:
            time.sleep(20)                                 # every key is busy: wait for the minute limit
    raise EmbeddingError("Gemini embeddings failed")


def embed(texts, task):
    keys = llm.gemini_keys()
    if len(keys) == 0:
        raise EmbeddingError("no Gemini key: set GEMINI_API_KEY")
    parts = []
    key_number = 0
    for start in range(0, len(texts), BATCH):
        vectors, key_number = embed_batch(texts[start:start + BATCH], task, keys, key_number)
        parts.append(vectors)
    return normalize(numpy.concatenate(parts))


def embed_question(question):
    return embed([question], "RETRIEVAL_QUERY")[0]
