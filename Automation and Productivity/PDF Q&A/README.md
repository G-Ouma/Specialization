# PDF Q&A

**Ask questions about a PDF and get answers that point to the page.**

Finding one answer in a long report or textbook means a lot of scrolling. This command-line app reads a PDF, finds the passages most related to your question with Gemini embeddings, and has Gemini answer from those passages only, with page references so you can check. If the PDF doesn't cover the question, it says so instead of guessing.

> **This grew into [Enterprise RAG](https://github.com/G-Ouma/Enterprise-RAG)**, a web app in its own repository where whole organisations upload documents and ask across all of them. [Try it live](https://enterprise-rag-9pyq.onrender.com). This folder keeps the original command-line version.

![PDF Q&A session with page references](screenshots/pdf-qa-session.png)

*Questioning a brief made by the [Research Brief Generator](../Research%20Brief%20Generator/README.md).*

## How it works

1. **Extract** (`pdf_processor.py`): PyMuPDF reads the text page by page.
2. **Chunk**: the text is split into overlapping chunks of about 1,000 characters on sentence boundaries, each tagged with its page number.
3. **Embed and retrieve** (`retriever.py`): each chunk gets a Gemini embedding (`gemini-embedding-001`). A question is embedded the same way, and the five closest chunks by cosine similarity are picked.
4. **Answer** (`qa_engine.py`): Gemini answers using only those five chunks and cites their pages.

## The part I'm proudest of: the cache

Embedding a long PDF takes many API calls, and free-tier limits interrupt it. So:

- Embeddings are saved in `cache/`, keyed by a SHA-256 hash of the PDF's content plus the model, chunk size, overlap and version. A changed PDF or setting gets a fresh cache; an unchanged one loads instantly.
- Progress is saved after each batch, so an interrupted run resumes where it stopped.
- Rate-limit errors are retried with a wait, and a corrupt cache file is detected and rebuilt.

## Run it

From this folder, with the shared environment active (see the [main README](../../README.md)):

```powershell
pip install -r requirements.txt
python main.py
```

Enter the full path to a PDF, then ask questions. Type `exit` to stop. A file that isn't a readable PDF asks for another path rather than crashing.

It needs these in the root `.env`:

```env
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=gemini-3.5-flash-lite
```

## Limits today

- Scanned PDFs with no text layer can't be read (no OCR).
- One PDF per session, and each question is answered on its own, without memory of earlier ones.
- Needs the internet and is subject to Gemini's quotas.

## Improvements I'd make next

Follow-up questions, searching several files at once and a web page for uploads are built in [Enterprise RAG](https://github.com/G-Ouma/Enterprise-RAG), so I'd keep this version small:

- Add pytest tests for chunking, cache keys and resume, with a fake embedding client.
- OCR for scanned PDFs.
