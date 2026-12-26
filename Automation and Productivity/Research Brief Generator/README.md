# Research Brief Generator

**Type a topic, get a brief you can check.**

Preparing a research brief means searching, reading, summarising and then formatting it all into a document. This tool does the first draft: it plans several searches, picks sources from different websites, has Gemini write the brief, then checks every citation, figure and quotation against the text of the sources before you see it.

Read the brief in the browser with each source beside the text, ask it follow-up questions, or download it as a PDF, Word document or Markdown file.

![A brief in the browser with a source open beside the text](screenshots/brief-page.png)

| PDF cover and contents | Inside the PDF |
|---|---|
| ![PDF cover page](screenshots/pdf-cover.png) | ![PDF findings page](screenshots/pdf-findings.png) |

The screenshots are a test run written by a small AI model instead of Gemini, using notes taken from real web pages.

## How it works

1. **Plan** (`app/research.py`): Gemini breaks the topic into separate questions and writes a search for each one.
2. **Search** (`app/research.py`): Tavily runs the searches at the same time. The code merges pages found twice, limits each website to two sources and takes the best page for each question in turn, so no question is skipped. A deep brief then searches again for what the first round missed. It then looks for newer news on the dates, rules and plans the first pages mention, in case they have changed. Gemini then judges which pages to leave out, such as a betting site writing about sports research, and which come from companies that sell in the field. The brief shows both. Studies, official data and first-hand reporting are used before general overviews.
3. **Write** (`app/writer.py`): Gemini fills in a fixed structure, citing sources by number. It never writes the list of sources: the code builds that from the pages it really retrieved, so a reference can't be invented.
4. **Check** (`app/checks.py`): plain Python goes through every sentence. Does it cite a source? Does that source exist? Are the figures and quotations really in it? Does a forecast say who made it? Is a date it treats as ahead already past? Gemini then compares the meaning of each cited sentence with its source.
5. **Correct**: sentences that fail are rewritten or removed, then checked again. Anything that still fails is marked in the brief under "Check these yourself".
6. **Save** (`app/pdf.py`, `app/word.py`, `app/markdown.py`): the three formats share one outline, so they always match.

Briefs and searches are kept in a small SQLite file in `data/`, or in PostgreSQL when it runs online. Searches are reused for a week, so running a topic again doesn't pay for them twice.

## What it shows

- Not trusting AI output: code checks what code can check, and the reader sees what couldn't be confirmed
- Structured output from Gemini, validated with Pydantic, with retries and clear messages when a service fails
- A FastAPI backend with background jobs and progress, and a plain JavaScript page that builds text safely, so words from a web page can't run as code
- One password for the online version: signed sessions, a limit on guesses, and a site that stays locked if no password is set
- PDF layout with ReportLab: contents page, bookmarks, linked citations and built-in fonts that can print names like Wanjikũ
- Tests that need no API keys or internet, run in CI on every pull request

## Run it

From the repository root in PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
cd "Automation and Productivity\Research Brief Generator"
pip install -r requirements.txt
python main.py --web
```

The page opens at `http://127.0.0.1:8010`. After the first time, you can double-click `Open Research Briefs.bat` instead of using the terminal. It needs these in the root `.env`:

```env
TAVILY_API_KEY=your_tavily_api_key
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=your_gemini_model
```

It also works from the command line, saving to `output/`:

```powershell
python main.py "Are solar mini-grids working in rural Kenya?"
python main.py "Maize prices in Kenya" --depth deep --period year --format pdf word
python main.py "Unemployment in Kenya" --site knbs.or.ke --site worldbank.org
```

| Depth | Searches | Sources | Tavily credits, at most |
|---|---|---|---|
| Quick | 2, then 1 for newer news | 6 | 6 |
| Standard | 4, then up to 2 for newer news | 12 | 12 |
| Deep | 6, then up to 3 more and 2 for newer news | 20 | 22 |

## Put it online

`render.yaml` describes the service for [Render](https://render.com). You need an empty PostgreSQL database first, for example a free one from [Neon](https://neon.com), because Render's free servers lose their files when they restart.

1. In Render, choose **New**, then **Blueprint**, and pick this repository.
2. Set the Blueprint path to `Automation and Productivity/Research Brief Generator/render.yaml`.
3. Fill in the values it asks for:

| Setting | What to enter |
|---|---|
| `APP_PASSWORD` | The password for the site, at least 10 characters. Without it the site stays locked. |
| `BRIEFS_DATABASE_URL` | The connection string of the empty database |
| `TAVILY_API_KEY`, `GEMINI_API_KEY`, `GEMINI_MODEL` | The same values as in your `.env` |

Anyone with the password can read, write and delete every brief, and each new brief uses your credits.

## Tests

To run the tests: `pip install pytest httpx pypdf`, then `pytest -v`. The PostgreSQL tests are skipped unless `TEST_BRIEFS_DATABASE_URL` points to an empty test database.

## Limits today

- It reads the passages Tavily returns, not whole pages, so it can miss something further down a page.
- The checks confirm that a brief matches its sources. They can't tell whether a source is right.
- A figure worked out from two others, such as a total, is flagged even when the sum is correct.
- There are no separate accounts: everyone who signs in online shares one password and one list of briefs.

## Improvements I'd make next

- Let users add their own PDFs as sources beside the web pages.
- Keep a brief up to date: search again each month and show what changed.
- Score a fixed set of topics after every prompt change, to see whether the briefs really get better.
