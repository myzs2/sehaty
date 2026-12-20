# The medical library: 5,185 MedlinePlus chunks with their ready vectors (bge-base, 768 numbers each).
# Search = by meaning (embedded Qdrant) + by words (BM25), joined with RRF, then a cross-encoder rerank keeps the best 5.
# Everything is loaded on the first question, so importing this file is fast (tests, web start).

import json

import numpy
from qdrant_client import QdrantClient, models
from rank_bm25 import BM25Okapi

from infra import config

library = {}          # filled by load(): "chunks", "client", "bm25", "embed", "rerank"


def words_of(text):
    clean = ""
    for letter in text.lower():
        if letter.isalnum():
            clean = clean + letter
        else:
            clean = clean + " "
    return clean.split()


def load():
    if "chunks" in library:
        return
    from sentence_transformers import CrossEncoder, SentenceTransformer

    chunks = []
    file = open(config.CHUNKS_FILE, encoding="utf-8")
    for line in file:
        chunks.append(json.loads(line))
    file.close()
    vectors = numpy.load(config.VECTORS_FILE)

    if config.QDRANT_PATH == ":memory:":
        client = QdrantClient(location=":memory:")              # embedded, in RAM: rebuilt in a few seconds at start
    else:
        client = QdrantClient(path=config.QDRANT_PATH)           # embedded, saved in a folder
    if not client.collection_exists(config.COLLECTION):
        client.create_collection(config.COLLECTION,
                                 vectors_config=models.VectorParams(size=vectors.shape[1], distance=models.Distance.COSINE))
        ids = list(range(len(chunks)))
        client.upload_collection(config.COLLECTION, vectors=vectors, ids=ids, batch_size=512)

    tokenized = []
    for chunk in chunks:
        tokenized.append(words_of(chunk["title"] + " " + chunk["text"]))

    library["bm25"] = BM25Okapi(tokenized)
    library["client"] = client
    library["embed"] = SentenceTransformer(config.EMBED_MODEL, device=config.DEVICE)
    library["rerank"] = CrossEncoder(config.RERANK_MODEL, device=config.DEVICE, max_length=512)
    library["chunks"] = chunks


# Reciprocal Rank Fusion: a chunk high in either list gets a high total. 60 is the usual constant
def join_rankings(first, second):
    totals = {}
    for ranking in [first, second]:
        for place in range(len(ranking)):
            number = ranking[place]
            totals[number] = totals.get(number, 0.0) + 1.0 / (60 + place + 1)
    pairs = []
    for number in totals:
        pairs.append((totals[number], number))
    pairs.sort(reverse=True)
    numbers = []
    for pair in pairs:
        numbers.append(pair[1])
    return numbers


# returns the best chunks (copies), each with "score"; the highest first
def search(question, keywords):
    load()
    vector = library["embed"].encode(question, normalize_embeddings=True).tolist()
    result = library["client"].query_points(config.COLLECTION, query=vector, limit=config.CANDIDATES)
    by_meaning = []
    for point in result.points:
        by_meaning.append(point.id)

    scores = library["bm25"].get_scores(words_of(keywords + " " + question))
    by_words = list(numpy.argsort(scores)[::-1][:config.CANDIDATES])
    by_words_int = []
    for number in by_words:
        by_words_int.append(int(number))

    candidates = join_rankings(by_meaning, by_words_int)[:config.CANDIDATES]
    texts = []
    for number in candidates:
        texts.append(library["chunks"][number]["text"])
    ranked = library["rerank"].rank(keywords or question, texts, top_k=config.BEST_CHUNKS)

    best = []
    for item in ranked:
        chunk = dict(library["chunks"][candidates[item["corpus_id"]]])
        chunk["score"] = float(item["score"])
        best.append(chunk)
    return best


def has_answer(best):
    return len(best) > 0 and best[0]["score"] >= config.CUT_OFF
