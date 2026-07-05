# Week-by-Week Plan — PRJ-043 Municipality Complaint Triage Bot

Total: 45 marks (Implementation 30 + Testing 15) across 3 weeks.

---

## Week 1 — Knowledge Base + Basic Chat (Implementation: 10, Testing: 5)

**Implementation checklist**
- [x] Define categories, priority rules, routing table as config (`data/*.json`)
- [x] Build document loader for `.txt` / `.md` / `.pdf` (`backend/vectorstore.py::_load_documents`)
- [x] Chunk documents with `RecursiveCharacterTextSplitter`
- [x] Rule-based (keyword) classifier as an offline baseline (`backend/classifier.py::rule_based_classify`)
- [x] Basic Streamlit chat interface (`frontend/app.py`, "Ask a Question" tab)
- [x] Basic complaint submission form + ticket creation

**Testing checklist**
- [x] Verify document loading & chunk counts via `GET /kb/preview` (no API key required)
- [x] Run `tests/test_classifier.py` against `data/sample_complaints.csv` — target ≥70% baseline accuracy
- [x] Manually test 5-10 sample queries in the chat tab and confirm sensible fallback answers when no LLM key is set

**How to demo Week 1:**
```bash
uvicorn backend.main:app --reload
# in another terminal
streamlit run frontend/app.py
```
Submit 2-3 sample complaints from `data/sample_complaints.csv`, check the
predicted category/priority/department, then open `GET /kb/preview` in the
browser to show chunking working end-to-end.

---

## Week 2 — Retrieval, Prompt Tuning, Citations, Admin Refresh (Implementation: 10, Testing: 5)

**Implementation checklist**
- [x] Wire `OPENAI_API_KEY` -> `llm_classify()` LLM-based classification with structured JSON output
- [x] Add few-shot injection from admin corrections (`backend/feedback.py::build_few_shot_examples`)
- [x] Build FAISS/Chroma index (`POST /kb/refresh`) and retrieval-augmented `answer_question()`
- [x] Return source filenames alongside chat answers (citations)
- [x] Admin "Refresh Knowledge Base" button in Streamlit
- [x] Fallback path when API key/embeddings are unavailable (keyword search fallback)

**Testing checklist**
- [ ] Answer relevance: for each doc in `data/knowledge_base/`, ask a question whose answer is
      only in that doc, and confirm the returned `sources` include it
- [ ] Citation correctness: confirm no hallucinated source filenames appear
- [ ] Edge queries: ask something not covered by any document (e.g. "what's
      the mayor's phone number?") and confirm the graceful fallback message
- [ ] Fallback handling: temporarily unset `OPENAI_API_KEY` and confirm
      `/chat` and `/complaints/triage` still respond (rule-based/keyword mode)
      instead of erroring out

**Suggested prompt-tuning notes:**
The `CLASSIFY_PROMPT` and `ANSWER_PROMPT` templates in `backend/classifier.py`
and `backend/vectorstore.py` are the two places to iterate on wording,
few-shot examples, and output format if classification/answer quality is weak.

---

## Week 3 — Chat UX, History/Logging, Access Control, Docs (Implementation: 10, Testing: 5)

**Implementation checklist**
- [x] Chat history persisted per session (`ChatLog` table + `GET /chat/history/{session_id}`)
- [x] Streamlit session-based chat UI with message bubbles
- [x] Admin-only endpoints protected via `x-admin-token` header (`require_admin` dependency)
- [x] Ticket status workflow: Open -> In Progress -> Escalated -> Closed
- [x] README + this week plan as final documentation

**Testing checklist**
- [ ] Run the full pytest suite: `pytest tests/ -v`
- [ ] End-to-end manual run: submit complaint -> admin corrects category ->
      confirm correction appears in `GET /feedback` and influences the next
      LLM classification's few-shot examples
- [ ] Access control: confirm all `/tickets/*/correct`, `/tickets/*/status`,
      and `/kb/refresh` calls fail without a valid `ADMIN_TOKEN`
- [ ] Rehearse final demo script (below)

**Final demo script (≈5 minutes)**
1. Show `data/*.json` config -> explain categories/priority/routing are data-driven.
2. Submit 2 complaints (one Critical e.g. sewage overflow, one Medium e.g. garbage) -> show triage result.
3. Go to Admin Dashboard -> correct one prediction -> show it logged under `/feedback`.
4. Ask a question in the chat tab -> show the answer + cited source document.
5. Show `/docs` (FastAPI Swagger UI) for the full API surface.
6. Briefly show `pytest tests/ -v` passing.
