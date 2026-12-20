---
title: Sehaty
emoji: 🩺
colorFrom: green
colorTo: blue
sdk: docker
app_port: 7860
pinned: false
---

# Sehaty (صحتي) – a multi-agent medical assistant for Egypt

Sehaty is a board of AI agents that answers health questions in Egyptian Arabic or English.
A **chair (supervisor)** reads the message, sends the work to **specialist agents**, writes one reply from their
reports, and a **reviewer** checks every quote and makes the final decision (risk level, needs human review).

Built for Echo Inc training – Milestone #2, production project #2. It rebuilds my graduation project
(a single RAG pipeline) as a clean, tested, deployable multi-agent system.

> Information only, not a diagnosis. In an emergency call 123.

## The board

| Agent | Job | How |
|---|---|---|
| **Triage** | Runs first on every message. A clear danger sign stops everything and replies "call 123" | Fixed rules in code (works even when the LLM is down) + the chair's LLM check |
| **Chair (supervisor)** | Plans which specialists work, then writes the reply only from their reports | LLM, JSON checked by Pydantic |
| **Knowledge** | Finds the answer in 5,185 MedlinePlus chunks, with links | Embedded Qdrant (bge-base) + BM25, RRF join, MiniLM cross-encoder rerank, cut-off -3.0 |
| **Medicine safety** | Egyptian brand names → active ingredients; interactions, allergies, diseases, pregnancy, foods, substitutes | Medicine engine (data, not the LLM) |
| **Lab** | Puts A1C, sugar and cholesterol numbers in their MedlinePlus range | Code compares the numbers |
| **Care** | Turns "remind me" into a schedule | Saved in the user's browser only |
| **Reviewer** | Checks every English quote word-for-word against its source; applies the business rules | Code (core/rules.py) |

```mermaid
flowchart TD
    U[User message + profile] --> T[Triage rules]
    T -- clear emergency --> E[Fixed reply: call 123]
    T -- otherwise --> C[Chair: plan]
    C -- off topic --> O[Polite reply]
    C --> K[Knowledge RAG]
    C --> M[Medicine safety]
    C --> L[Lab]
    C --> R[Care / reminders]
    K & M & L & R --> A[Chair: answer from reports]
    A --> V[Reviewer: quotes + rules]
    E --> V
    O --> V
    V --> F[BoardResult: answer, citations, FinalDecision, traces]
```

The specialists chosen by the chair run **in parallel** (LangGraph fan-out).

## Clean architecture

```
core/      data contracts (Pydantic) and business rules – no framework, no network
  models.py   PatientInput, Plan, AgentReport, FinalDecision, StepTrace, BoardResult
  rules.py    emergency rules, risk level, needs_human_review
agents/    the agents and the LangGraph board (board.py), prompts in agents/prompts
infra/     outside world: LLM providers, the medical library, the medicine engine, lab ranges, settings
web/       FastAPI (POST /api/ask, docs at /docs) and one HTML page
tests/     pytest: contracts, rules, the whole board with a fake LLM, the library search
eval/      run_eval.py on the 100 test messages of the graduation project
```

Switching the LLM provider is one setting: `LLM_PROVIDER=gemini | openrouter | fake`. No agent changes.

## Better than the first version

| | Graduation version | Sehaty (this project) |
|---|---|---|
| Design | one pipeline | supervisor + 6 agents, parallel specialists |
| Data contracts | dictionaries | Pydantic schemas with `Literal` and `Field` checks |
| Emergency | LLM only | rules first (no LLM, no delay) + LLM second |
| Final decision | free text | `FinalDecision`: decision, risk level, needs human review, reasons |
| Transparency | – | `traces`: every step, who did it, how long |
| Patient data | stored on the server | kept in the user's browser only |
| Deployment | local | Docker + Hugging Face Space |
| Provider | OpenRouter only | Gemini (free), OpenRouter (paid, hard $ limit), fake (tests) |

## Run it

```powershell
python -m venv .venv
.venv\Scripts\pip install torch==2.16.0 --index-url https://download.pytorch.org/whl/cpu
.venv\Scripts\pip install -r requirements.txt
$env:GEMINI_API_KEY = "your key"          # never commit it
.venv\Scripts\python -m uvicorn web.api:app --port 7860
```

Open http://localhost:7860 (API docs: http://localhost:7860/docs).

Docker:

```powershell
docker build -t sehaty .
docker run -p 7860:7860 -e GEMINI_API_KEY=your_key sehaty
```

Tests:

```powershell
.venv\Scripts\python -m pytest -q
```

## Results

See [eval/results.json](eval/results.json) and [RESULTS.md](RESULTS.md).

## Data sources

- Medical library: [MedlinePlus](https://medlineplus.gov) (U.S. National Library of Medicine), 5,185 chunks.
- Lab ranges: copied from MedlinePlus pages; the link is kept for each row.
- Medicine engine: an Egyptian medicine list linked to PharMeBiNet (which includes DrugBank content), DrugCentral,
  openFDA and LactMed. **Its data is not in this repository or in the Docker image**: DrugBank-derived data needs a
  licence to be shared, and the Egyptian catalogue has no recorded licence. The engine code is here; with the data
  folder (`infra/drug_engine/data/`) the medicine agent works fully, without it the agent says the check is not
  available and asks the user to see a pharmacist.

## Room for the next requirements

Functional and non-functional requirements from the next sessions go here: new agents plug into `agents/board.py`,
new rules into `core/rules.py`, new providers into `infra/llm.py`.
