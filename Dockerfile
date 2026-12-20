# Sehaty: one image for local Docker and for a Hugging Face Space (port 7860).
# No key is inside the image: give GEMINI_API_KEY (or OPENROUTER_API_KEY) when the container starts.
FROM python:3.11-slim

RUN useradd -m -u 1000 user
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir torch==2.16.0 --index-url https://download.pytorch.org/whl/cpu \
 && pip install --no-cache-dir -r requirements.txt

# download the two public models at build time, so the first question is fast
ENV HF_HOME=/app/.hf_cache
RUN python -c "from sentence_transformers import SentenceTransformer, CrossEncoder; SentenceTransformer('BAAI/bge-base-en-v1.5'); CrossEncoder('cross-encoder/ms-marco-MiniLM-L12-v2')"

COPY core core
COPY agents agents
COPY infra infra
COPY web web
COPY data/knowledge data/knowledge
COPY tests tests
COPY pytest.ini .
RUN mkdir -p data/runtime && chown -R user /app
USER user

ENV LLM_PROVIDER=gemini PORT=7860
EXPOSE 7860
CMD ["sh", "-c", "uvicorn web.api:app --host 0.0.0.0 --port ${PORT}"]
