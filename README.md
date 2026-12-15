# Intelligent Document Analyzer

A plain Python program (no web server). Put PDF, DOCX or TXT files in the `documents/` folder, run `python main.py`, and it reads them from there.

Features: ask questions with source citations, short/detailed summaries, information extraction (dates, names, amounts, deadlines, your own fields), comparing two documents, and structured reports.

## Model and document search

| Job | Where it runs | Why |
|---|---|---|
| Answers, summaries, reports, and chat | **Groq** using `qwen/qwen3.8-27b` | Set with `GROQ_MODEL` in `.env` |
| Document search index | Local word and adjacent-word hashing | No embedding model or local model server is required |

Qwen handles all generated text. Search uses local lexical matching because Groq does not provide an embeddings endpoint for Qwen. This avoids Ollama; lexical search can be less semantically precise than neural embeddings. Questions and matched document excerpts are sent to Groq.

## Setup (Windows PowerShell)

```powershell
cd intelligent_document_analyzer
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1          # if blocked: Set-ExecutionPolicy -Scope Process Bypass
python -m pip install -r requirements.txt
copy .env.example .env
```

1. Create a Groq API key at https://console.groq.com/keys and paste it into `.env` as `GROQ_API_KEY`.
2. Check the connection and local search-vector setup:
   ```powershell
   python test_connection.py
   ```

## Use it

Copy your files into `documents/` (a sample file is already there), then:

```powershell
python main.py                                  # interactive menu
python main.py list
python main.py ask "What are the payment dates?"
python main.py ask "Who signs?" -d sample_agreement.txt
python main.py chat
python main.py summarize 1 --detailed
python main.py extract 1 -f dates -f amounts -f "penalty terms"
python main.py compare contract_v1.pdf contract_v2.pdf
python main.py report 1                         # saved in reports/
python main.py ask "What are the payment dates?" --export both  # also save TXT and PDF
```

Generated answers, summaries, extractions, comparisons, reports, and chat transcripts can be saved with `--export txt`, `--export pdf`, or `--export both`. Files are written under `reports/` and results still appear in the console. In the interactive menu, choose an export format after the result is shown. PDF export uses ReportLab, installed with `requirements.txt`.

A document can be given by its number (from `list`), its file name, or part of the name.

## Notes

- **Indexing is automatic and incremental.** New or changed files receive local search vectors the first time you ask a question; unchanged files are skipped; deleted files are removed from the index.
- The app stores the new local-search index under `storage/chroma_hash_db/`; any previous Ollama index under `storage/chroma_db/` is left untouched.
- **Scanned PDFs** have no text layer and are skipped with a message; run OCR on them first.
- **Groq free tier** has per-minute token limits. Long documents are summarized in parts, so you may see the program pause while it retries. If you hit limits often, lower `FULL_TEXT_LIMIT` in `.env`.
- Groq model names change over time. If `GROQ_MODEL` stops working, pick a current one from https://console.groq.com/docs/models.

## Project layout

```
main.py                  menu + command line
test_connection.py       checks Groq and local search vectors
app/config.py            settings from .env
app/document_processor.py  find / read / chunk files
app/embedding_service.py   local hash vectors for lexical search
app/llm_service.py         Groq Qwen chat model
app/vector_store.py        ChromaDB indexing + retrieval
app/analysis_service.py    Q&A, summary, extraction, compare, report
app/prompts.py             prompt templates
documents/               put your files here
reports/                 generated reports
storage/chroma_hash_db/  local-search index (created automatically)
```
