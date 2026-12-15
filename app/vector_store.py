"""ChromaDB storage and retrieval (the "R" in RAG)."""
from functools import lru_cache

from langchain_chroma import Chroma
from langchain_core.documents import Document

from app import config
from app.document_processor import file_hash, list_documents, load_document, split_documents
from app.embedding_service import get_embeddings

BATCH_SIZE = 32


@lru_cache(maxsize=1)
def get_store() -> Chroma:
    return Chroma(
        collection_name="documents",
        embedding_function=get_embeddings(),
        persist_directory=str(config.CHROMA_DIR),
    )


def _indexed_hashes(store: Chroma) -> dict[str, str]:
    """{file name: file hash} for everything already in the database."""
    data = store.get(include=["metadatas"])
    known: dict[str, str] = {}
    for meta in data["metadatas"] or []:
        if meta and "source" in meta:
            known[meta["source"]] = meta.get("file_hash", "")
    return known


def _delete_source(store: Chroma, name: str) -> None:
    ids = store.get(where={"source": name}, include=[])["ids"]
    if ids:
        store.delete(ids=ids)


def index_documents() -> None:
    """Make the database match the documents folder.

    New files are added, changed files are re-indexed, deleted files are removed.
    Unchanged files are skipped, so calling this often is cheap.
    """
    store = get_store()
    paths = list_documents()
    known = _indexed_hashes(store)

    for stale in set(known) - {p.name for p in paths}:
        _delete_source(store, stale)
        print(f"Removed from index (file deleted): {stale}")

    for path in paths:
        digest = file_hash(path)
        if known.get(path.name) == digest:
            continue  # already indexed and unchanged

        _delete_source(store, path.name)  # file changed: drop its old chunks
        print(f"Indexing {path.name} ...")
        try:
            chunks = split_documents(load_document(path))
        except ValueError as exc:  # e.g. scanned PDF, password protected
            print(f"  Skipped: {exc}")
            continue

        for chunk in chunks:
            chunk.metadata["file_hash"] = digest
        ids = [f"{path.name}:{digest[:8]}:{i}" for i in range(len(chunks))]
        try:
            for start in range(0, len(chunks), BATCH_SIZE):
                store.add_documents(
                    chunks[start : start + BATCH_SIZE], ids=ids[start : start + BATCH_SIZE]
                )
        except Exception:
            _delete_source(store, path.name)  # never leave a half-indexed file behind
            raise
        print(f"  {len(chunks)} chunks stored.")


def retrieve(question: str, source: str | None = None, k: int | None = None) -> list[Document]:
    """The chunks most similar to the question, optionally limited to one file."""
    kwargs = {"k": k or config.TOP_K}
    if source:
        kwargs["filter"] = {"source": source}
    return get_store().similarity_search(question, **kwargs)


def citation(chunk: Document) -> str:
    """Human-readable source tag, e.g. 'report.pdf, p.3'."""
    meta = chunk.metadata
    if "page" in meta:
        return f"{meta['source']}, p.{meta['page']}"
    return f"{meta['source']}, part {meta.get('chunk', 0) + 1}"


def format_context(chunks: list[Document]) -> str:
    """Join chunks into one prompt block, each labelled with its source tag."""
    return "\n\n---\n\n".join(f"[{citation(c)}]\n{c.page_content}" for c in chunks)
