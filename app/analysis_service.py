"""The features: Q&A, summaries, information extraction, comparison and reports."""
import json
import re
from pathlib import Path

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app import config, prompts
from app.document_processor import load_full_text
from app.llm_service import ask_llm
from app.vector_store import citation, format_context, retrieve

DEFAULT_FIELDS = ["dates", "people", "organizations", "amounts", "deadlines", "locations"]

SUMMARY_STYLES = {
    "short": "short summary (5-8 sentences)",
    "detailed": "detailed, well-organised summary with headings and bullet points",
}


# ------------------------------------------------------------ question answering
def answer_question(question: str, source: str | None = None) -> tuple[str, list[str]]:
    """RAG: find the relevant chunks, then answer from them. Returns (answer, sources)."""
    chunks = retrieve(question, source=source)
    if not chunks:
        return "No indexed documents found. Put files in the documents folder first.", []
    answer = ask_llm(prompts.QA_PROMPT.format(context=format_context(chunks), question=question))
    return answer, sorted({citation(c) for c in chunks})


# ------------------------------------------------------------ summaries
def _merge_groups(partials: list[str]) -> list[str]:
    """Merge neighbouring partial summaries into fewer, shorter ones."""
    merged: list[str] = []
    group: list[str] = []
    size = 0
    for part in partials:
        if group and size + len(part) > config.FULL_TEXT_LIMIT:
            merged.append(ask_llm(prompts.MERGE_PROMPT.format(text="\n\n".join(group))))
            group, size = [], 0
        group.append(part)
        size += len(part)
    if group:
        merged.append(ask_llm(prompts.MERGE_PROMPT.format(text="\n\n".join(group))))
    return merged


def _combine(partials: list[str], style: str) -> str:
    """Reduce step: shrink partial summaries until they fit, then write the final one."""
    for _ in range(5):
        if len("\n\n".join(partials)) <= config.FULL_TEXT_LIMIT or len(partials) == 1:
            break
        partials = _merge_groups(partials)
    return ask_llm(prompts.REDUCE_PROMPT.format(style=style, text="\n\n".join(partials)))


def summarize(path: Path, detail: str = "short", limit: int | None = None) -> str:
    """Short or detailed summary. Long documents are summarized in parts (map-reduce)."""
    if detail not in SUMMARY_STYLES:
        raise ValueError("detail must be 'short' or 'detailed'")
    style = SUMMARY_STYLES[detail]
    text = load_full_text(path)
    if len(text) <= (limit or config.FULL_TEXT_LIMIT):
        return ask_llm(prompts.SUMMARY_PROMPT.format(style=style, text=text))

    splitter = RecursiveCharacterTextSplitter(chunk_size=config.MAP_CHUNK_SIZE, chunk_overlap=200)
    parts = splitter.split_text(text)
    partials = []
    for number, part in enumerate(parts, start=1):
        print(f"  summarizing part {number}/{len(parts)} ...")
        partials.append(ask_llm(prompts.MAP_PROMPT.format(text=part)))
    return _combine(partials, style)


def _overview_text(path: Path, limit: int) -> str:
    """The whole text if it is short enough, otherwise a detailed summary of it."""
    text = load_full_text(path)
    if len(text) <= limit:
        return text
    return summarize(path, "detailed", limit=limit)


# ------------------------------------------------------------ information extraction
def _as_list(value) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    return [str(value).strip()] if str(value).strip() else []


def extract_info(path: Path, fields: list[str] | None = None) -> dict[str, list[str]]:
    """Pull the requested fields (dates, names, amounts, ...) out of a document."""
    fields = fields or DEFAULT_FIELDS
    text = load_full_text(path)
    if len(text) <= config.FULL_TEXT_LIMIT:
        context = text
    else:  # long document: only send the chunks most related to the fields
        context = format_context(retrieve(", ".join(fields), source=path.name, k=12))

    raw = ask_llm(
        prompts.EXTRACT_PROMPT.format(fields=json.dumps(fields, ensure_ascii=False), context=context)
    )
    match = re.search(r"\{.*\}", raw, re.DOTALL)  # tolerate ```json fences or extra words
    try:
        data = json.loads(match.group(0)) if match else None
    except json.JSONDecodeError:
        data = None
    if not isinstance(data, dict):
        raise ValueError(f"The model did not return valid JSON. Raw output:\n{raw}")

    lowered = {str(key).lower(): value for key, value in data.items()}
    return {field: _as_list(lowered.get(field.lower())) for field in fields}


# ------------------------------------------------------------ comparison
def compare_documents(path_a: Path, path_b: Path) -> str:
    """Similarities, differences and conflicts between two documents."""
    half = config.FULL_TEXT_LIMIT // 2
    return ask_llm(
        prompts.COMPARE_PROMPT.format(
            name_a=path_a.name,
            text_a=_overview_text(path_a, half),
            name_b=path_b.name,
            text_b=_overview_text(path_b, half),
        )
    )


# ------------------------------------------------------------ reports
def generate_report(path: Path) -> tuple[str, Path]:
    """Structured Markdown report, saved in the reports folder. Returns (text, file)."""
    text = _overview_text(path, config.FULL_TEXT_LIMIT)
    report = ask_llm(prompts.REPORT_PROMPT.format(name=path.name, text=text))
    out_file = config.REPORTS_DIR / f"{path.stem}_{path.suffix[1:]}_report.md"
    out_file.write_text(report, encoding="utf-8")
    return report, out_file
