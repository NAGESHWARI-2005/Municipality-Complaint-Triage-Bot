"""
RAG pipeline: document ingestion, chunking, embedding, and retrieval over
the knowledge base (data/knowledge_base/). Supports FAISS or Chroma as the
vector backend (set VECTORSTORE_BACKEND in .env).

Week 1 scope: load + chunk documents, build the index, basic similarity search.
Week 2 scope: retrieval-augmented answer generation with citations + fallback
handling for when the LLM/embeddings API isn't configured.
"""
import os
import glob
from pathlib import Path
from typing import List, Tuple

from backend.config import settings

try:
    from langchain_community.document_loaders import TextLoader, PyPDFLoader
    from langchain_text_splitters import RecursiveCharacterTextSplitter
    from langchain_openai import OpenAIEmbeddings, ChatOpenAI
    from langchain_community.vectorstores import FAISS, Chroma
    from langchain_core.documents import Document
    from langchain_core.prompts import ChatPromptTemplate
    LANGCHAIN_AVAILABLE = True
except ImportError:
    LANGCHAIN_AVAILABLE = False


def _load_documents() -> List["Document"]:
    """Loads every .txt/.md/.pdf file under data/knowledge_base/."""
    docs = []
    kb_dir = Path(settings.kb_dir)
    kb_dir.mkdir(parents=True, exist_ok=True)

    for path in glob.glob(str(kb_dir / "**" / "*"), recursive=True):
        p = Path(path)
        if p.is_dir():
            continue
        try:
            if p.suffix.lower() in (".txt", ".md"):
                loader = TextLoader(str(p), encoding="utf-8")
                docs.extend(loader.load())
            elif p.suffix.lower() == ".pdf":
                loader = PyPDFLoader(str(p))
                docs.extend(loader.load())
        except Exception as e:
            print(f"[vectorstore] Skipped {p.name}: {e}")
    return docs


def _chunk_documents(docs: List["Document"]) -> List["Document"]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=800,
        chunk_overlap=120,
        separators=["\n## ", "\n### ", "\n\n", "\n", " ", ""],
    )
    return splitter.split_documents(docs)


def build_index() -> dict:
    """
    Loads, chunks, embeds, and persists the knowledge-base index.
    Returns a small status dict for API responses / Streamlit display.
    """
    if not LANGCHAIN_AVAILABLE:
        return {"status": "error", "detail": "LangChain / vectorstore deps not installed."}

    if not settings.llm_enabled:
        return {
            "status": "skipped",
            "detail": "OPENAI_API_KEY not set — embeddings require an API key. "
                      "Document loading/chunking was still verified (see /kb/preview).",
        }

    docs = _load_documents()
    if not docs:
        return {"status": "empty", "detail": "No documents found in data/knowledge_base/."}

    chunks = _chunk_documents(docs)
    embeddings = OpenAIEmbeddings(model=settings.embedding_model, api_key=settings.openai_api_key)

    os.makedirs(settings.vectorstore_dir, exist_ok=True)

    if settings.vectorstore_backend == "chroma":
        store = Chroma.from_documents(chunks, embeddings, persist_directory=settings.vectorstore_dir)
        store.persist()
    else:
        store = FAISS.from_documents(chunks, embeddings)
        store.save_local(settings.vectorstore_dir)

    return {
        "status": "ok",
        "documents": len(docs),
        "chunks": len(chunks),
        "backend": settings.vectorstore_backend,
    }


def preview_chunks(max_chunks: int = 5) -> dict:
    """Week 1 testing helper: verify loading/chunking without needing an API key."""
    docs = _load_documents()
    if not LANGCHAIN_AVAILABLE:
        return {"documents": len(docs), "chunks": [], "note": "LangChain not installed."}
    chunks = _chunk_documents(docs)
    sample = [c.page_content[:200] for c in chunks[:max_chunks]]
    return {"documents": len(docs), "total_chunks": len(chunks), "sample_chunks": sample}


def _load_store():
    if not LANGCHAIN_AVAILABLE or not settings.llm_enabled:
        return None
    embeddings = OpenAIEmbeddings(model=settings.embedding_model, api_key=settings.openai_api_key)
    try:
        if settings.vectorstore_backend == "chroma":
            return Chroma(persist_directory=settings.vectorstore_dir, embedding_function=embeddings)
        return FAISS.load_local(settings.vectorstore_dir, embeddings, allow_dangerous_deserialization=True)
    except Exception:
        return None


ANSWER_PROMPT = """You are the Municipality Complaint Triage assistant.
Answer the citizen/admin question using ONLY the context below. If the
context doesn't contain the answer, say you don't have that information and
suggest contacting the General Grievance Cell.

Context:
{context}

Question: {question}

Give a concise, direct answer (2-4 sentences).
"""


def answer_question(question: str) -> Tuple[str, List[str]]:
    """
    RAG Q&A: retrieves relevant chunks, generates an answer, and returns
    (answer, source_snippets) for citation display. Falls back to a plain
    keyword search over the knowledge base if no LLM/embeddings are configured.
    """
    store = _load_store()

    if store is None:
        # Fallback: naive keyword search over raw docs (no embeddings needed)
        docs = _load_documents()
        q_lower = question.lower()
        hits = [d for d in docs if any(w in d.page_content.lower() for w in q_lower.split() if len(w) > 3)]
        if not hits:
            return (
                "I don't have that information yet (no API key configured for the "
                "full RAG pipeline, and no matching keywords found in the local "
                "knowledge base). Please contact the General Grievance Cell.",
                [],
            )
        snippet = hits[0].page_content[:300]
        return (
            f"Based on the knowledge base (keyword match, LLM not configured): {snippet}...",
            [Path(hits[0].metadata.get("source", "unknown")).name],
        )

    retriever = store.as_retriever(search_kwargs={"k": 4})
    relevant_docs = retriever.invoke(question)

    if not relevant_docs:
        return "I couldn't find anything relevant in the knowledge base for that question.", []

    context = "\n\n".join(d.page_content for d in relevant_docs)
    llm = ChatOpenAI(model=settings.llm_model, api_key=settings.openai_api_key, temperature=0)
    prompt = ChatPromptTemplate.from_template(ANSWER_PROMPT)
    chain = prompt | llm

    response = chain.invoke({"context": context, "question": question})
    sources = list({Path(d.metadata.get("source", "unknown")).name for d in relevant_docs})
    return response.content, sources
