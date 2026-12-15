"""Intelligent Document Analyzer - command line version.

Put your PDF / DOCX / TXT files in the `documents/` folder, then run:

    python main.py                       interactive menu
    python main.py list                  show the documents
    python main.py index                 index new / changed documents
    python main.py ask "question" [-d file]
    python main.py chat [-d file]
    python main.py summarize <file|number> [--detailed]
    python main.py extract <file|number> [-f dates -f amounts ...]
    python main.py compare <file1> <file2>
    python main.py report <file|number>

Add --export txt, --export pdf, or --export both to save generated results.

A document can be given by its number in `list`, its file name, or part of the name.
"""
import argparse
import json
import sys
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):  # keep Arabic text from crashing the Windows console
    try:
        _stream.reconfigure(encoding="utf-8")
    except Exception:
        pass

from app import analysis_service, config  # noqa: E402
from app.document_processor import list_documents, resolve_document  # noqa: E402
from app.export_service import save_result  # noqa: E402
from app.vector_store import index_documents  # noqa: E402


# ---------------------------------------------------------------- helpers
def show_documents() -> list[Path]:
    docs = list_documents()
    if not docs:
        print(f"\nNo documents yet. Copy PDF / DOCX / TXT files into:\n  {config.DOCUMENTS_DIR}\n")
        return docs
    print(f"\nDocuments in {config.DOCUMENTS_DIR}:")
    for number, doc in enumerate(docs, start=1):
        print(f"  {number}. {doc.name}  ({doc.stat().st_size / 1024:.0f} KB)")
    print()
    return docs


def choose_document(label: str = "Document") -> Path:
    show_documents()
    return resolve_document(input(f"{label} (number or name): "))


def report_error(exc: Exception) -> None:
    print(f"\n[!] {type(exc).__name__}: {exc}")
    text = str(exc).lower()
    if "groq_api_key" in text and "missing" in text:
        print(
            "    Put GROQ_API_KEY in the project-root .env file "
            "(not .env.example), then restart the program."
        )
    elif "429" in text or "rate limit" in text:
        print("    Groq rate limit reached. Wait a minute and retry, or lower FULL_TEXT_LIMIT in .env.")
    elif "401" in text or "api key" in text or "invalid_api_key" in text:
        print(
            "    Groq rejected the key. Check GROQ_API_KEY in the project-root .env "
            "file and confirm the key is active."
        )
    elif "connect" in text or "timeout" in text or "network" in text:
        print("    Could not reach Groq. Check your internet connection and GROQ_API_KEY.")
    elif "model" in text and ("not found" in text or "decommissioned" in text):
        print(f"    Check that GROQ_MODEL={config.GROQ_MODEL} is available in your Groq account.")


# ---------------------------------------------------------------- actions
def save_export(text: str, title: str, export_format: str) -> None:
    paths = save_result(text, title, export_format)
    for path in paths:
        print(f"Saved result to: {path}")


def offer_export(text: str, title: str) -> None:
    choice = input("Save this result? [n/txt/pdf/both]: ").strip().lower()
    if choice in {"txt", "pdf", "both"}:
        save_export(text, title, choice)


def ask_once(
    question: str, source: str | None = None, export_format: str | None = None
) -> str:
    answer, sources = analysis_service.answer_question(question, source=source)
    result = answer
    if sources:
        result += "\n\nSources:\n" + "\n".join(f"- {tag}" for tag in sources)
    print("\n" + result + "\n")
    if export_format:
        save_export(result, f"answer_{question}", export_format)
    return result


def do_ask(
    question: str, source: str | None = None, export_format: str | None = None
) -> None:
    index_documents()
    ask_once(question, source, export_format)


def do_chat(
    source: str | None = None,
    export_format: str | None = None,
    prompt_for_export: bool = False,
) -> None:
    index_documents()
    scope = source or "all documents"
    transcript = []
    print(f"\nAsking about: {scope}. Type a question, or press Enter to go back.\n")
    while True:
        question = input("You> ").strip()
        if question.lower() in {"", "exit", "quit", "q"}:
            break
        result = ask_once(question, source)
        transcript.append(f"You: {question}\n\nAssistant: {result}")
    if transcript:
        content = "\n\n".join(transcript)
        selected_format = export_format
        if prompt_for_export and not selected_format:
            selected_format = input("Save this chat transcript? [n/txt/pdf/both]: ").strip().lower()
        if selected_format in {"txt", "pdf", "both"}:
            save_export(content, "chat_transcript", selected_format)


def do_summarize(
    path: Path, detailed: bool = False, export_format: str | None = None
) -> str:
    print(f"\nSummarizing {path.name} ...")
    result = analysis_service.summarize(path, "detailed" if detailed else "short")
    print("\n" + result + "\n")
    if export_format:
        save_export(result, f"summary_{path.stem}", export_format)
    return result


def do_extract(
    path: Path, fields: list[str] | None = None, export_format: str | None = None
) -> str:
    index_documents()
    print(f"\nExtracting from {path.name} ...")
    result = analysis_service.extract_info(path, fields)
    content = json.dumps(result, ensure_ascii=False, indent=2)
    print(content + "\n")
    if export_format:
        save_export(content, f"extraction_{path.stem}", export_format)
    return content


def do_compare(
    path_a: Path, path_b: Path, export_format: str | None = None
) -> str:
    print(f"\nComparing {path_a.name} and {path_b.name} ...")
    result = analysis_service.compare_documents(path_a, path_b)
    print("\n" + result + "\n")
    if export_format:
        save_export(result, f"comparison_{path_a.stem}_{path_b.stem}", export_format)
    return result


def do_report(path: Path, export_format: str | None = None) -> str:
    print(f"\nGenerating report for {path.name} ...")
    report, out_file = analysis_service.generate_report(path)
    print("\n" + report)
    print(f"\nSaved to: {out_file}\n")
    if export_format:
        save_export(report, f"report_{path.stem}", export_format)
    return report


# ---------------------------------------------------------------- interactive menu
MENU = """
==== Intelligent Document Analyzer ====
 1) List documents
 2) Index / refresh documents
 3) Ask questions (chat)
 4) Summarize a document
 5) Extract information
 6) Compare two documents
 7) Generate a report
 0) Exit
"""


def interactive() -> None:
    while True:
        print(MENU)
        choice = input("Choose: ").strip()
        try:
            if choice == "1":
                show_documents()
            elif choice == "2":
                index_documents()
            elif choice == "3":
                scope = input("Limit to one document? (number/name, Enter = all): ").strip()
                do_chat(resolve_document(scope).name if scope else None, prompt_for_export=True)
            elif choice == "4":
                path = choose_document()
                result = do_summarize(path, input("Detailed summary? (y/N): ").strip().lower() == "y")
                offer_export(result, f"summary_{path.stem}")
            elif choice == "5":
                path = choose_document()
                raw = input("Fields, comma separated (Enter = dates, people, amounts, ...): ")
                fields = [f.strip() for f in raw.split(",") if f.strip()] or None
                result = do_extract(path, fields)
                offer_export(result, f"extraction_{path.stem}")
            elif choice == "6":
                show_documents()
                path_a = resolve_document(input("First document (number or name): "))
                path_b = resolve_document(input("Second document (number or name): "))
                result = do_compare(path_a, path_b)
                offer_export(result, f"comparison_{path_a.stem}_{path_b.stem}")
            elif choice == "7":
                path = choose_document()
                result = do_report(path)
                offer_export(result, f"report_{path.stem}")
            elif choice == "0":
                return
            else:
                print("Please choose a number from 0 to 7.")
        except (KeyboardInterrupt, EOFError):
            print()
        except Exception as exc:  # keep the menu alive after any error
            report_error(exc)


# ---------------------------------------------------------------- command line
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Intelligent Document Analyzer")
    sub = parser.add_subparsers(dest="command")

    def add_export_option(command_parser: argparse.ArgumentParser) -> None:
        command_parser.add_argument(
            "--export",
            choices=("txt", "pdf", "both"),
            help="save the generated result under reports/ while still printing it",
        )

    sub.add_parser("list", help="show the documents in the documents/ folder")
    sub.add_parser("index", help="index new or changed documents")

    ask = sub.add_parser("ask", help="ask one question")
    ask.add_argument("question")
    ask.add_argument("-d", "--document", help="limit to one document")
    add_export_option(ask)

    chat = sub.add_parser("chat", help="ask many questions")
    chat.add_argument("-d", "--document", help="limit to one document")
    add_export_option(chat)

    summarize = sub.add_parser("summarize", help="summarize a document")
    summarize.add_argument("document")
    summarize.add_argument("--detailed", action="store_true")
    add_export_option(summarize)

    extract = sub.add_parser("extract", help="extract fields as JSON")
    extract.add_argument("document")
    extract.add_argument("-f", "--field", action="append", dest="fields", help="repeat for each field")
    add_export_option(extract)

    compare = sub.add_parser("compare", help="compare two documents")
    compare.add_argument("doc_a")
    compare.add_argument("doc_b")
    add_export_option(compare)

    report = sub.add_parser("report", help="generate a structured report")
    report.add_argument("document")
    add_export_option(report)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        if args.command is None:
            interactive()
        elif args.command == "list":
            show_documents()
        elif args.command == "index":
            index_documents()
        elif args.command == "ask":
            source = resolve_document(args.document).name if args.document else None
            do_ask(args.question, source, args.export)
        elif args.command == "chat":
            do_chat(
                resolve_document(args.document).name if args.document else None,
                args.export,
            )
        elif args.command == "summarize":
            do_summarize(resolve_document(args.document), args.detailed, args.export)
        elif args.command == "extract":
            do_extract(resolve_document(args.document), args.fields, args.export)
        elif args.command == "compare":
            do_compare(resolve_document(args.doc_a), resolve_document(args.doc_b), args.export)
        elif args.command == "report":
            do_report(resolve_document(args.document), args.export)
    except Exception as exc:
        report_error(exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
