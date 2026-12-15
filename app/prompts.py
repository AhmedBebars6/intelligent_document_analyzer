"""All prompt templates in one place. Placeholders use {name} (str.format)."""

QA_PROMPT = """You are a careful document analyst.
Answer the question using ONLY the context below. If the context does not contain the answer, say so clearly - do not guess.
After each fact, cite its source tag in square brackets, for example [contract.pdf, p.3].
Reply in the same language as the question.

Context:
{context}

Question: {question}

Answer:"""

SUMMARY_PROMPT = """Write a {style} of the document below.
Use only information found in the document. Reply in the same language as the document.

Document:
{text}

Summary:"""

MAP_PROMPT = """Summarize this part of a longer document.
Keep every important fact, name, date, amount and decision. Reply in the same language as the text.

Part:
{text}

Summary of this part:"""

MERGE_PROMPT = """Merge these summaries of consecutive parts of one document into a single shorter summary.
Keep every important fact, name, date, amount and decision.

{text}

Merged summary:"""

REDUCE_PROMPT = """Below are summaries of consecutive parts of one document.
Combine them into one {style} of the whole document, without repeating yourself.
Reply in the same language as the summaries.

{text}

Final summary:"""

EXTRACT_PROMPT = """Extract information from the document text below.
Return ONLY a valid JSON object with exactly these keys: {fields}
Each value must be a list of strings: every matching item found, written as it appears in the document.
Use an empty list when nothing is found. Never invent values. No explanation, no markdown - JSON only.

Document text:
{context}"""

COMPARE_PROMPT = """Compare Document A and Document B below. Use only the information given.
Reply in the same language as the documents, in Markdown, with these sections:
## Overview (1-2 sentences about each document)
## Similarities
## Differences (a table or bullet list)
## Conflicting points
## Conclusion

=== Document A: {name_a} ===
{text_a}

=== Document B: {name_b} ===
{text_b}"""

REPORT_PROMPT = """Write a structured report about the document below, in Markdown, in the same language as the document.
Use exactly these sections:

# Report: {name}
## 1. Overview
## 2. Key Points
## 3. Important Details
(people, organizations, dates, amounts, places - use a table where it helps)
## 4. Deadlines and Action Items
## 5. Risks, Gaps or Open Questions
## 6. Conclusion

Use only information found in the document. If a section has nothing to report, write "None found".

Document:
{text}"""
