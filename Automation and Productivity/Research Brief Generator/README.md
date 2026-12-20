# Research Brief Generator

**Type a research topic, get a referenced PDF brief.**

Preparing a research brief means searching, reading, summarising and then formatting it all into a document. This command-line tool does the first draft of that work: it searches the web with Tavily, has Gemini write a structured analysis from the sources, and lays it out as a clean A4 PDF with a cover page, clickable contents and references.

| Cover page | Inside |
|---|---|
| ![Research brief cover page](screenshots/research-brief-cover.png) | ![Research brief executive summary](screenshots/research-brief-content.png) |

## How it works

1. **Research** (`researcher.py`): an advanced Tavily search collects the top five sources for the topic.
2. **Analyse** (`ai_summarizer.py`): Gemini writes seven sections: executive summary, background, key findings, analysis and implications, limitations and gaps, recommendations, and references. The prompt tells it not to invent facts, figures or sources, and to point out where the evidence conflicts or is thin.
3. **Format** (`brief_generator.py`): ReportLab builds the PDF with a cover page, a clickable table of contents, page numbers, linked sources and a references section.

Search results and the analysis are cached in `cache/`, so re-running a topic doesn't pay for the same API calls twice.

## What it shows

- A three-stage pipeline with each stage in its own module and its own cache
- Programmatic document layout with ReportLab (bookmarks, internal links, headers)
- Prompting for honesty: the model is asked to flag weak evidence rather than smooth it over
- Tests for PDF generation and input checks, run in CI on every pull request

## Run it

From the repository root in PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
cd "Automation and Productivity\Research Brief Generator"
pip install -r requirements.txt
python main.py
```

Enter a topic, for example *The impact of artificial intelligence on structural engineering*. The brief is saved to `output/research_brief.pdf`.

It needs these in the root `.env`:

```env
TAVILY_API_KEY=your_tavily_api_key
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=your_gemini_model
```

To run the tests: `pytest -v`.

Want to question the brief afterwards? Load it into [PDF Q&A](../PDF%20Q&A/README.md).

## Limits today

- Command line only, and five sources per topic.
- References use whatever details the sources provide, so they aren't full APA style.
- Every brief is saved to the same file name, replacing the last one.
- The analysis is a draft: check the findings against the sources before relying on it.

## Improvements I'd make next

- Name each PDF after its topic and date instead of overwriting `research_brief.pdf`.
- Let the user choose the number of sources and a brief length, and add a `--refresh` flag to skip the cache.
- Check that every reference in the analysis matches a source that was actually retrieved.
- Add a small web page so non-technical users can request a brief.
