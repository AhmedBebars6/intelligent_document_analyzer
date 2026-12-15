"""Find, read and split PDF, DOCX and TXT files from the documents folder."""
import hashlib
from pathlib import Path

from docx import Document as DocxDocument
from docx.table import Table
from docx.text.paragraph import Paragraph
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader

from app import config


# ---------------------------------------------------------------- finding files
def list_documents() -> list[Path]:
    """All supported files inside the documents folder, sorted by name."""
    return sorted(
        p
        for p in config.DOCUMENTS_DIR.iterdir()
        if p.is_file()
        and p.suffix.lower() in config.SUPPORTED_EXTENSIONS
        and not p.name.startswith(("~$", "."))  # skip Word temp files / hidden files
    )


def resolve_document(ref: str) -> Path:
    """Find a document by its list number, exact file name, or part of the name."""
    docs = list_documents()
    if not docs:
        raise FileNotFoundError(
            f"No documents found. Put PDF/DOCX/TXT files in: {config.DOCUMENTS_DIR}"
        )
    ref = ref.strip().strip('"')
    if ref.isdigit() and 1 <= int(ref) <= len(docs):
        return docs[int(ref) - 1]
    for doc in docs:
        if doc.name.lower() == ref.lower():
            return doc
    matches = [d for d in docs if ref.lower() in d.name.lower()]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        raise ValueError("More than one document matches: " + ", ".join(m.name for m in matches))
    raise FileNotFoundError(f"No document matches '{ref}'.")


def file_hash(path: Path) -> str:
    """Fingerprint of the file content, used to detect changed files."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


# ---------------------------------------------------------------- reading files
def _read_pdf(path: Path) -> list[Document]:
    reader = PdfReader(str(path))
    if reader.is_encrypted and not reader.decrypt(""):
        raise ValueError(f"{path.name} is password protected.")
    pages = []
    for number, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if text:
            pages.append(Document(page_content=text, metadata={"source": path.name, "page": number}))
    return pages


def _read_docx(path: Path) -> list[Document]:
    doc = DocxDocument(str(path))
    parts: list[str] = []
    # Walk the body in order so tables stay where they are in the document.
    for child in doc.element.body.iterchildren():
        if child.tag.endswith("}p"):
            text = Paragraph(child, doc).text.strip()
            if text:
                parts.append(text)
        elif child.tag.endswith("}tbl"):
            for row in Table(child, doc).rows:
                cells: list[str] = []
                for cell in row.cells:
                    value = cell.text.strip()
                    if value and (not cells or cells[-1] != value):  # merged cells repeat
                        cells.append(value)
                if cells:
                    parts.append(" | ".join(cells))
    text = "\n".join(parts).strip()
    return [Document(page_content=text, metadata={"source": path.name})] if text else []


def _read_txt(path: Path) -> list[Document]:
    raw = path.read_bytes()
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        text = raw.decode("utf-16")
    else:
        # UTF-8 first, then Windows Arabic, then anything (latin-1 never fails).
        for encoding in ("utf-8-sig", "cp1256", "latin-1"):
            try:
                text = raw.decode(encoding)
                break
            except UnicodeDecodeError:
                continue
    text = text.strip()
    return [Document(page_content=text, metadata={"source": path.name})] if text else []


def load_document(path: Path) -> list[Document]:
    """Read a file and return it as page-level Document objects."""
    extension = path.suffix.lower()
    if extension == ".pdf":
        pages = _read_pdf(path)
    elif extension == ".docx":
        pages = _read_docx(path)
    elif extension == ".txt":
        pages = _read_txt(path)
    else:
        raise ValueError(f"Unsupported file type: {extension}")
    if not pages:
        raise ValueError(
            f"No readable text found in {path.name} (scanned PDFs need OCR first)."
        )
    return pages


def load_full_text(path: Path) -> str:
    """The whole document as one string."""
    return "\n\n".join(page.page_content for page in load_document(path))


# ---------------------------------------------------------------- chunking
def split_documents(pages: list[Document]) -> list[Document]:
    """Cut pages into overlapping chunks for embedding."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=config.CHUNK_SIZE,
        chunk_overlap=config.CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", "؟ ", " ", ""],
    )
    chunks = splitter.split_documents(pages)
    for number, chunk in enumerate(chunks):
        chunk.metadata["chunk"] = number
    return chunks
