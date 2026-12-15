"""Checks Groq chat access and local document-search vector generation.

Run:  python test_connection.py
"""
from app import config
from app.embedding_service import get_embeddings
from app.llm_service import get_llm

print(f"Chat model    : {config.GROQ_MODEL} (Groq)")
print("Document search: local hashing (no separate model or server required)\n")

try:
    reply = get_llm().invoke("Reply with the single word: OK")
    print("Chat model    : OK ->", str(reply.content).strip())
except Exception as exc:
    print("Chat model    : FAILED ->", exc)

try:
    vector = get_embeddings().embed_query("hello / مرحبا")
    print(f"Local search  : OK (vector size {len(vector)})")
except Exception as exc:
    print("Local search  : FAILED ->", exc)
