# The medical library: 5,185 MedlinePlus chunks with ready vectors (768 numbers each).
# Search = by meaning (embedded Qdrant) + by words (BM25), joined with RRF (Reciprocal Rank Fusion).
# Two modes (config.SEARCH_MODE), the agents never know which one runs:
#   "local"  : bge-base vectors + a MiniLM cross-encoder rerank on this machine. Best quality, needs ~2 GB RAM.
#   "gemini" : Gemini embeddings through the API, no rerank model. Light: fits a free 512 MB server.
# Everything is loaded on the first question, so importing this file is fast (tests, web start).

import json

import numpy
from qdrant_client import QdrantClient, models
from rank_bm25 import BM25Okapi

from infra import config

library = {}          # filled by load(): "chunks", "client", "bm25", and in local mode "embed", "rerank"


def words_of(text):
    clean = ""
    for letter in text.lower():
        if letter.isalnum():
            clean = clean + letter
        else:
            clean = clean + " "
    return clean.split()


def read_chunks():
    chunks = []
    file = open(config.CHUNKS_FILE, encoding="utf-8")
    for line in file:
        chunks.append(json.loads(line))
    file.close()
    return chunks


def make_qdrant(vectors):
    if config.QDRANT_PATH == ":memory:":
        client = QdrantClient(location=":memory:")              # embedded, in RAM: rebuilt in a few seconds at start
    else:
        client = QdrantClient(path=config.QDRANT_PATH)           # embedded, saved in a folder
    if not client.collection_exists(config.COLLECTION):
        client.create_collection(config.COLLECTION,
                                 vectors_config=models.VectorParams(size=vectors.shape[1], distance=models.Distance.COSINE))
        ids = list(range(len(vectors)))
        client.upload_collection(config.COLLECTION, vectors=vectors, ids=ids, batch_size=512)
    return client


def load():
    if "chunks" in library:
        return
    chunks = read_chunks()
    if config.SEARCH_MODE == "gemini":
        vectors = numpy.load(config.GEMINI_VECTORS_FILE)
    else:
        from sentence_transformers import CrossEncoder, SentenceTransformer       # only the local mode needs torch
        vectors = numpy.load(config.VECTORS_FILE)
        library["embed"] = SentenceTransformer(config.EMBED_MODEL, device=config.DEVICE)
        library["rerank"] = CrossEncoder(config.RERANK_MODEL, device=config.DEVICE, max_length=512)

    tokenized = []
    for chunk in chunks:
        tokenized.append(words_of(chunk["title"] + " " + chunk["text"]))
    library["bm25"] = BM25Okapi(tokenized)
    library["client"] = make_qdrant(vectors)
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


def question_vector(question):
    if config.SEARCH_MODE == "gemini":
        from infra import embeddings
        return embeddings.embed_question(question).tolist()
    return library["embed"].encode(question, normalize_embeddings=True).tolist()


# returns the best chunks (copies), each with "score"; the highest first
def search(question, keywords):
    load()
    result = library["client"].query_points(config.COLLECTION, query=question_vector(question), limit=config.CANDIDATES)
    by_meaning = []
    similarity = {}
    for point in result.points:
        by_meaning.append(point.id)
        similarity[point.id] = point.score

    scores = library["bm25"].get_scores(words_of(keywords + " " + question))
    by_words = []
    for number in numpy.argsort(scores)[::-1][:config.CANDIDATES]:
        by_words.append(int(number))

    candidates = join_rankings(by_meaning, by_words)[:config.CANDIDATES]
    if config.SEARCH_MODE == "gemini":
        return best_by_fusion(candidates, similarity)
    return best_by_rerank(candidates, keywords or question)


def best_by_rerank(candidates, keywords):
    texts = []
    for number in candidates:
        texts.append(library["chunks"][number]["text"])
    ranked = library["rerank"].rank(keywords, texts, top_k=config.BEST_CHUNKS)
    best = []
    for item in ranked:
        chunk = dict(library["chunks"][candidates[item["corpus_id"]]])
        chunk["score"] = float(item["score"])
        best.append(chunk)
    return best


# light mode: the fused order, and the meaning similarity (cosine, 0..1) as the score. A chunk found only by words
# gets 0, so it never passes the cut-off alone
def best_by_fusion(candidates, similarity):
    best = []
    for number in candidates[:config.BEST_CHUNKS]:
        chunk = dict(library["chunks"][number])
        chunk["score"] = float(similarity.get(number, 0.0))
        best.append(chunk)
    return best


def cut_off():
    if config.SEARCH_MODE == "gemini":
        return config.GEMINI_CUT_OFF
    return config.CUT_OFF


def has_answer(best):
    highest = -100.0
    for chunk in best:
        if chunk["score"] > highest:
            highest = chunk["score"]
    return len(best) > 0 and highest >= cut_off()
