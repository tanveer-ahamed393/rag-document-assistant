import os
from dotenv import load_dotenv

load_dotenv()

APP_NAME = "DocuMind — RAG Document Assistant"
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
API_KEY = GEMINI_API_KEY or OPENAI_API_KEY

DEFAULT_BASE_URL = (
    "https://generativelanguage.googleapis.com/v1beta/openai/"
    if (GEMINI_API_KEY or not OPENAI_API_KEY)
    else ""
)
LLM_BASE_URL = (
    os.getenv("LLM_BASE_URL") or os.getenv("OPENAI_BASE_URL") or DEFAULT_BASE_URL
).strip()

CHAT_MODEL = os.getenv("CHAT_MODEL", "gemini-3.5-flash-lite")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "gemini-embedding-001")
DATABASE_PATH = os.getenv("DATABASE_PATH", "data/rag_assistant.db")
MAX_FILE_SIZE_MB = int(os.getenv("MAX_FILE_SIZE_MB", "20"))
