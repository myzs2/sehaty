# Sehaty, light version: for a free 512 MB server (Render). No local model: Gemini does the embeddings.
# No key is inside the image: give GEMINI_API_KEY when the container starts.
FROM python:3.11-slim

RUN useradd -m -u 1000 user
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY core core
COPY agents agents
COPY infra infra
COPY web web
COPY data/knowledge/medlineplus.jsonl data/knowledge/medlineplus_gemini.npy data/knowledge/lab_ranges.csv data/knowledge/
RUN mkdir -p data/runtime && chown -R user /app
USER user

ENV LLM_PROVIDER=gemini SEARCH_MODE=gemini PORT=7860
EXPOSE 7860
CMD ["sh", "-c", "uvicorn web.api:app --host 0.0.0.0 --port ${PORT}"]
