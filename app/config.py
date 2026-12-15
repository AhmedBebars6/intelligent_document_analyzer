"""Central configuration. Values come from the .env file in the project root."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

# ---- Folders -------------------------------------------------------------
# Put your PDF / DOCX / TXT files in DOCUMENTS_DIR - the program reads them from there.
DOCUMENTS_DIR = BASE_DIR / "documents"
# Use a fresh collection so old vectors are not mixed with the local hash vectors.
CHROMA_DIR = BASE_DIR / "storage" / "chroma_hash_db"
REPORTS_DIR = BASE_DIR / "reports"

for _folder in (DOCUMENTS_DIR, CHROMA_DIR, REPORTS_DIR):
    _folder.mkdir(parents=True, exist_ok=True)

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt"}

# ---- Models --------------------------------------------------------------
# All language-model requests use Groq.
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
GROQ_MODEL = os.getenv("GROQ_MODEL", "qwen/qwen3.8-27b")

# ---- RAG settings --------------------------------------------------------
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "1000"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "150"))
TOP_K = int(os.getenv("TOP_K", "5"))

# Documents shorter than this many characters are sent to the model whole.
# Longer ones are summarized part by part (map-reduce) or searched (retrieval).
# Kept modest so requests fit Groq's free-tier tokens-per-minute limit.
FULL_TEXT_LIMIT = int(os.getenv("FULL_TEXT_LIMIT", "15000"))
MAP_CHUNK_SIZE = int(os.getenv("MAP_CHUNK_SIZE", "6000"))
