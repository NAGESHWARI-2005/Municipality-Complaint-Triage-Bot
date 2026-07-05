# PRJ-043 — Municipality Complaint Triage Bot

**Category:** Complaint Triage Assistants
**Domain:** Public Service / GenAI
**Stack:** FastAPI + LangChain + Streamlit + FAISS/Chroma

Routes citizen complaints (garbage, streetlight, road damage, water leakage,
sewage, stray animals, etc.) to the correct municipal department. The bot:

1. **Classifies** the complaint into a category.
2. **Tags priority** (Low / Medium / High / Critical) using rule + LLM signals.
3. **Suggests routing** (department + SLA) from a routing table.
4. **Creates a ticket** in a local SQLite database.
5. **Learns from admin corrections** — every time an admin overrides a
   category/priority/routing, that correction is logged and fed back into
   the knowledge base / few-shot examples so future predictions improve.
6. Answers citizen/admin questions about complaint-handling policy using a
   RAG pipeline over uploaded documents (SOPs, department contact sheets,
   escalation policy) stored in FAISS or Chroma.

---

## Folder structure

```
PRJ-043-Complaint-Triage-Bot/
├── README.md
├── requirements.txt
├── .env.example
├── backend/
│   ├── __init__.py
│   ├── main.py            # FastAPI app & routes
│   ├── config.py          # settings, env loading
│   ├── models.py          # Pydantic + SQLAlchemy models
│   ├── database.py         # SQLite engine/session, ticket + feedback tables
│   ├── classifier.py       # LangChain classification + priority chain
│   ├── priority.py          # rule-based priority engine
│   ├── routing.py           # routing table lookup
│   ├── vectorstore.py       # document ingestion + FAISS/Chroma retrieval (RAG)
│   └── feedback.py          # admin correction feedback loop
├── data/
│   ├── categories.json
│   ├── priority_rules.json
│   ├── routing_table.json
│   ├── sample_complaints.csv
│   └── knowledge_base/      # drop SOP / policy docs here (.txt/.md/.pdf)
├── frontend/
│   └── app.py               # Streamlit chat + admin dashboard
├── tests/
│   ├── test_classifier.py
│   ├── test_routing.py
│   └── test_api.py
└── docs/
    └── week_plan.md          # week 1/2/3 implementation + testing checklist
```

---

## Setup

```bash
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # add your OPENAI_API_KEY
```

`OPENAI_API_KEY` is optional for Week 1: if it's missing, the classifier
automatically falls back to a keyword/rule-based mode so you can build and
test the pipeline offline before wiring in the LLM.

### Run the backend

```bash
uvicorn backend.main:app --reload --port 8000
```

Docs: http://localhost:8000/docs

### Run the Streamlit UI

```bash
streamlit run frontend/app.py
```

### Build/refresh the knowledge base (RAG index)

Drop `.txt` / `.md` files into `data/knowledge_base/` then either:
- call `POST /kb/refresh` from the API, or
- click "Refresh Knowledge Base" in the Streamlit admin panel.

---

## 3-Week Scope (as assigned)

See `docs/week_plan.md` for the full checklist. Summary:

| Week | Implementation | Testing | Marks |
|------|----------------|---------|-------|
| 1 | Knowledge base + doc parsing + basic chat interface | Doc loading, chunking, baseline Q&A on sample queries | 10 + 5 |
| 2 | Retrieval, prompt tuning, citations, admin refresh workflow | Answer relevance, citation correctness, edge queries, fallback | 10 + 5 |
| 3 | Chat UX, history/logging, access control, docs | End-to-end testing, fix weak answers, demo rehearsal | 10 + 5 |

**Total: 45 marks**

Tip followed: the project starts with a single knowledge-base/source set
and a basic chat/Q&A flow (Week 1) before layering in retrieval tuning,
citations, and feedback loops (Weeks 2-3) — no multi-agent complexity added.
