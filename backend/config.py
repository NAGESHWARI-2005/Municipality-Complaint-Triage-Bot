"""
Central configuration for the Complaint Triage Bot.
Loads environment variables (.env) and exposes a single `settings` object.
"""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
KB_DIR = DATA_DIR / "knowledge_base"


class Settings:
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    llm_model: str = os.getenv("LLM_MODEL", "gpt-4o-mini")
    embedding_model: str = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")
    vectorstore_backend: str = os.getenv("VECTORSTORE_BACKEND", "faiss")
    vectorstore_dir: str = os.getenv("VECTORSTORE_DIR", str(DATA_DIR / "vectorstore"))
    database_url: str = os.getenv("DATABASE_URL", f"sqlite:///{DATA_DIR / 'complaints.db'}")
    admin_token: str = os.getenv("ADMIN_TOKEN", "change-me-admin-token")

    categories_path: Path = DATA_DIR / "categories.json"
    priority_rules_path: Path = DATA_DIR / "priority_rules.json"
    routing_table_path: Path = DATA_DIR / "routing_table.json"
    kb_dir: Path = KB_DIR

    @property
    def llm_enabled(self) -> bool:
        """True if we have an API key and can call a real LLM.
        Falls back to rule-based logic otherwise (useful for Week 1 offline dev)."""
        return bool(self.openai_api_key)


settings = Settings()
