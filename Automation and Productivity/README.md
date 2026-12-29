# Automation and Productivity

Python tools that take repetitive work off people's hands: daily sales sums, research write-ups, searching long documents and tidying folders.

## Projects

| Project | What it does | Status |
|---|---|---|
| [Daily Sales Reporter](Sales%20Reporter/README.md) | Windows app that emails a shop owner the day's sales and low-stock alerts every morning, from the Excel or CSV file they already keep | Finished product: installer, trial, licence keys, 300+ tests |
| [Research Brief Generator](Research%20Brief%20Generator/README.md) | Researches a topic on the web, writes a brief with Gemini and checks its citations and figures against the sources | Working web page and CLI, tested in CI |
| [PDF Q&A](PDF%20Q&A/README.md) | Answers questions about a PDF with page references, using Gemini embeddings | Working CLI, continued as [Enterprise RAG](https://github.com/G-Ouma/Enterprise-RAG) |
| [Legal Client File Sorter](File%20Automation/README.md) | Sorts a folder of client documents into Contracts, Evidence, Filings and Correspondence, with a log | Working script, standard library only |
| [Web Scraping practice](Web%20Scraping/Jobs%20Monitor/README.md) | Scrapes all pages of a practice site to CSV; groundwork for a jobs monitor | Learning exercise |

The Research Brief Generator and PDF Q&A work well together: generate a brief, then ask questions about it.

## Setup

Each project's README has its own steps. Most use the shared virtual environment at the repository root (see the [main README](../README.md)) and keys in the root `.env`. The Sales Reporter has its own `requirements.txt` and also installs as a normal Windows app.

## Where this could go next

- Let the Research Brief Generator use a PDF as a source, with the page search from PDF Q&A.
- Add a dry run and an undo-from-log option to the File Sorter before anyone uses it on real client files.
- Turn the scraping practice into a real jobs monitor on a site that allows it, storing listings in SQLite to track changes over time.
