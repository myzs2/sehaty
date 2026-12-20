# Settings in one place. Each one can be changed with an environment variable (Docker, Hugging Face),
# so the code never changes between the laptop and the server.

import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def setting(name, default):
    return os.environ.get(name, default)


# ---- LLM provider: "gemini" (free), "openrouter" (paid) or "fake" (tests, no network) ----
LLM_PROVIDER = setting("LLM_PROVIDER", "gemini")
GEMINI_MODELS = setting("GEMINI_MODELS", "gemini-3.5-flash-lite,gemini-3.5-flash").split(",")
OPENROUTER_MODEL = setting("OPENROUTER_MODEL", "google/gemini-3.5-flash-lite")
OPENROUTER_LIMIT_USD = float(setting("OPENROUTER_LIMIT_USD", "0.25"))     # never spend more than this in total
SPEND_FILE = os.path.join(ROOT, "data", "runtime", "spend.json")

# keys: an environment variable first (servers), then the private files on the owner's laptop (outside the project)
GEMINI_ENV_FILE = setting("GEMINI_ENV_FILE", "D:/rag_system/.env")
OPENROUTER_KEY_FILE = setting("OPENROUTER_KEY_FILE", "D:/rag_system/apis.txt")
OPENROUTER_KEY_NAME = "openrouterkey_AI_tests"

# ---- knowledge library ----
CHUNKS_FILE = os.path.join(ROOT, "data", "knowledge", "medlineplus.jsonl")
VECTORS_FILE = os.path.join(ROOT, "data", "knowledge", "medlineplus.npy")
GEMINI_VECTORS_FILE = os.path.join(ROOT, "data", "knowledge", "medlineplus_gemini.npy")

# "local" = bge-base + cross-encoder on this machine (best, needs ~2 GB RAM)
# "gemini" = Gemini embeddings, no local model (light: fits a free 512 MB server)
SEARCH_MODE = setting("SEARCH_MODE", "local")
LAB_RANGES_FILE = os.path.join(ROOT, "data", "knowledge", "lab_ranges.csv")
QDRANT_PATH = setting("QDRANT_PATH", ":memory:")          # embedded Qdrant: inside this program, no server
COLLECTION = "sehaty_board"
EMBED_MODEL = "BAAI/bge-base-en-v1.5"
RERANK_MODEL = "cross-encoder/ms-marco-MiniLM-L12-v2"
DEVICE = setting("DEVICE", "cpu")
CANDIDATES = 30
BEST_CHUNKS = 5
CUT_OFF = -3.0                  # local mode: cross-encoder score
GEMINI_CUT_OFF = float(setting("GEMINI_CUT_OFF", "0.70"))      # gemini mode: cosine similarity, measured in RESULTS.md

# ---- medicine engine (a copy of the graduation project's engine) ----
DRUG_ENGINE_FOLDER = os.path.join(ROOT, "infra", "drug_engine")

# ---- web ----
PORT = int(setting("PORT", "7860"))
HOURLY_LIMIT_PER_VISITOR = int(setting("HOURLY_LIMIT_PER_VISITOR", "15"))    # protects the free LLM quota
DAILY_LIMIT = int(setting("DAILY_LIMIT", "300"))
