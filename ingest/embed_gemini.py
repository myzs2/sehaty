# Build the light version's vectors once: every library chunk -> 768 numbers from Gemini (free tier).
# Run from the project folder:  python -m ingest.embed_gemini
# Writes data/knowledge/medlineplus_gemini.npy (same order as medlineplus.jsonl). It saves every 500 chunks, so a
# stopped run goes on from where it stopped.

import json
import os

import numpy

from infra import config, embeddings

PART_FILE = config.GEMINI_VECTORS_FILE + ".part.npy"
STEP = 500


def read_texts():
    texts = []
    file = open(config.CHUNKS_FILE, encoding="utf-8")
    for line in file:
        chunk = json.loads(line)
        texts.append(chunk["text"])
    file.close()
    return texts


if __name__ == "__main__":
    texts = read_texts()
    done = numpy.zeros((0, embeddings.SIZE), dtype=numpy.float32)
    if os.path.exists(PART_FILE):
        done = numpy.load(PART_FILE)
    print("chunks:", len(texts), "already done:", len(done))
    while len(done) < len(texts):
        part = embeddings.embed(texts[len(done):len(done) + STEP], "RETRIEVAL_DOCUMENT")
        done = numpy.concatenate([done, part])
        numpy.save(PART_FILE, done)
        print("done:", len(done), flush=True)
    numpy.save(config.GEMINI_VECTORS_FILE, done)
    os.remove(PART_FILE)
    print("saved", config.GEMINI_VECTORS_FILE, done.shape)
