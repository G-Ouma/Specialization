# Gerald Ouma · Python, backend and applied AI

[![Tests](https://github.com/G-Ouma/Specialization/actions/workflows/tests.yml/badge.svg)](https://github.com/G-Ouma/Specialization/actions/workflows/tests.yml)

I build practical software for real problems in Kenya and East Africa: tools for football scouts, small shop owners and freelancers. This repository holds everything I've built while learning, from first API calls to finished products you can try today.

The three projects at the top are the best place to start.

## Top projects

### [Football Scouting Intelligence](Football%20Scouting%20Intelligence/README.md)

**A scouting tool that finds the player a squad is missing.** A team manager picks what the team needs (more goals, a better goalkeeper) and gets the best fits from five competitions, each with a plain-words scout report, similar players in other leagues and a printable shortlist. An AI scout assistant searches and compares players on request.

**[Try it live](https://scouting-tool-13ok.onrender.com)** · FastAPI · PostgreSQL · SQLAlchemy and Alembic · pandas · scikit-learn · AI tool calling · deployed on Render with a Neon database

- Data pipeline that turns about 1,500 matches of StatsBomb event data into per-player season stats for 2,633 players
- Fit scores and percentiles within position, league and season, playing styles from k-means clustering, and "hidden gems" found with a ridge regression that separates a player from their team
- The assistant can run on a self-hosted open model, so club data never goes to an outside AI service, and code blocks any name or number in its answer that our data didn't supply
- 200+ tests against a real PostgreSQL test database, with migration checks in CI

[![Find a player results with the scout assistant open](Football%20Scouting%20Intelligence/docs/screenshots/find-a-player-assistant.png)](Football%20Scouting%20Intelligence/README.md)

### [Enterprise RAG](https://github.com/G-Ouma/Enterprise-RAG) (its own repository)

**Organisations upload their documents, ask questions and get answers where every claim links to its source.** When the documents don't hold the answer, it says so. It grew out of [PDF Q&A](Automation%20and%20Productivity/PDF%20Q%26A/README.md) below.

**[Try it live](https://enterprise-rag-9pyq.onrender.com)** · FastAPI · PostgreSQL with pgvector · Gemini · Docker · S3-compatible storage

- Organisations are kept apart by PostgreSQL row-level security, not just by filters in the code, with tests that try to break it
- Every answer is checked against its sources, and the check itself is tested on 25 pairs of right and wrong answers (23 of 25 wrong ones caught)
- Scored on a fixed set of 100 questions: Recall@5 of 0.97, and 18 of 20 unanswerable questions refused. Keyword search and four rerankers were tried and left out because they made it worse
- Roles and invitations, rate limits and a daily spending cap, a status page with an alarm, tested backups and a 10-user load test

[![Asking about a set of company documents: a cited answer, the passage behind it, a follow-up question, and a question the documents don't answer](https://github.com/G-Ouma/Enterprise-RAG/raw/main/docs/demo.gif)](https://github.com/G-Ouma/Enterprise-RAG)

### [Daily Sales Reporter](Automation%20and%20Productivity/Sales%20Reporter/README.md)

**A Windows app that emails a shop owner yesterday's sales every morning.** It reads the Excel or CSV file the shop already keeps, adds up revenue and best sellers, flags low stock and sends the report on a schedule from the system tray.

**[Website](https://g-ouma.github.io/Specialization/)** · **[Download for Windows](https://github.com/G-Ouma/Specialization/releases/latest)** · PySide6 (Qt) · pandas · SQLite · PyInstaller and Inno Setup

- A complete desktop product: setup wizard, dashboard with charts, report history, PDF export, light and dark themes
- Ships as a Windows installer built and released by GitHub Actions, with a 14-day trial and offline Ed25519 licence keys
- 300+ tests, including headless GUI tests that run in CI on every pull request

[![Daily Sales Reporter dashboard](Automation%20and%20Productivity/Sales%20Reporter/screenshots/dashboard-charts-light.png)](Automation%20and%20Productivity/Sales%20Reporter/README.md)

## More projects

| Project | What it does | Built with |
|---|---|---|
| [Duplicate Player Finder](Duplicate%20Player%20Finder/README.md) | Finds players who were entered twice, merges the two records without losing a match or goal, and can undo a wrong merge. [Live on Render](https://duplicate-player-finder.onrender.com). | FastAPI, PostgreSQL, SQLAlchemy, JavaScript |
| [AI Proposal Assistant](AI%20API%20Assistant/AI%20Proposal%20Assistant/README.md) | Reads a client's brief and writes a short freelance proposal. Gemini writes the words; Python works out the price, so the model never invents one. | FastAPI, Gemini, pytest |
| [Research Brief Generator](Automation%20and%20Productivity/Research%20Brief%20Generator/README.md) | Researches a topic on the web and writes a brief, then checks every citation and figure against the sources. Browser page, PDF, Word and Markdown. | FastAPI, Tavily, Gemini, ReportLab |
| [PDF Q&A](Automation%20and%20Productivity/PDF%20Q%26A/README.md) | Ask questions about any PDF and get answers with page references. Embeddings are cached and resume after an interruption. | Gemini embeddings, PyMuPDF, NumPy |
| [Complaint Reply Assistant](Web%20Applications/Complaint%20Assistant/README.md) | Drafts a calm, professional reply to a customer complaint. [Live on Render](https://complain-reply-assistant.onrender.com/). | Flask, Gemini |
| [Property Inquiry Extractor](AI%20API%20Assistant/2%20-%20Property%20Inquiry/README.md) | Pulls property type, bedrooms, area and budget out of a tenant's message and logs it to Google Sheets. | Gemini structured output, Google Sheets API |
| [Tea Harvest Assistant](AI%20API%20Assistant/4%20-%20Tea%20Harvest%20Assistant/README.md) | Answers "can we pick tea today?" for a Kericho estate using live weather through function calling. | Gemini function calling, OpenWeather, Open-Meteo |

## Learning exercises

Smaller projects from earlier in my learning. Each README says what it covers and what I'd add next.

| Area | Projects |
|---|---|
| [AI assistants](AI%20API%20Assistant/README.md) | Matatu SACCO Assistant, Pharmacy Chatbot |
| [Automation](Automation%20and%20Productivity/README.md) | Legal Client File Sorter, Web Scraping practice |
| [Web applications](Web%20Applications/README.md) | Credit Tracker, Poultry Egg Production API |
| [APIs](APIs/README.md) | API Basics, Weather API, Travel Information API, Browser Country Lookup |

## Skills, and where to see them

| Skill | Best example |
|---|---|
| Backend APIs (FastAPI, Flask) | [Football Scouting](Football%20Scouting%20Intelligence/README.md), [Duplicate Player Finder](Duplicate%20Player%20Finder/README.md), [AI Proposal Assistant](AI%20API%20Assistant/AI%20Proposal%20Assistant/README.md) |
| Databases (PostgreSQL, SQLAlchemy, Alembic, SQLite) | [Football Scouting](Football%20Scouting%20Intelligence/README.md), [Duplicate Player Finder](Duplicate%20Player%20Finder/README.md) (transactions, locks and an undo log), [Sales Reporter](Automation%20and%20Productivity/Sales%20Reporter/README.md) |
| Data pipelines and analysis (pandas, NumPy) | [Football Scouting](Football%20Scouting%20Intelligence/README.md), [Sales Reporter](Automation%20and%20Productivity/Sales%20Reporter/README.md) |
| Machine learning (scikit-learn) | [Football Scouting](Football%20Scouting%20Intelligence/README.md): playing styles (k-means clustering), hidden gems (ridge regression, tested on clubs it was not trained on) |
| Evaluating AI systems | [Enterprise RAG](https://github.com/G-Ouma/Enterprise-RAG) (100-question test set, Ragas, hand-checked judgements), [Research Brief Generator](Automation%20and%20Productivity/Research%20Brief%20Generator/README.md) (every citation checked in code) |
| Applied AI (tool calling, structured output, retrieval) | [Enterprise RAG](https://github.com/G-Ouma/Enterprise-RAG) (cited answers, scored on 100 test questions), [Scout assistant](Football%20Scouting%20Intelligence/README.md), [PDF Q&A](Automation%20and%20Productivity/PDF%20Q%26A/README.md), [Property Inquiry](AI%20API%20Assistant/2%20-%20Property%20Inquiry/README.md) |
| Desktop apps (PySide6 / Qt) | [Sales Reporter](Automation%20and%20Productivity/Sales%20Reporter/README.md) |
| Testing and CI (pytest, GitHub Actions) | Five projects tested on every pull request: [workflow](.github/workflows/tests.yml) |
| Deployment and packaging | Render and Neon (Scouting, Enterprise RAG, Duplicate Player Finder, Research Brief Generator), Docker (Enterprise RAG), PyInstaller, Inno Setup and GitHub Releases (Sales Reporter) |
| Documents (ReportLab, PyMuPDF, Qt PDF) | [Research Brief Generator](Automation%20and%20Productivity/Research%20Brief%20Generator/README.md), [PDF Q&A](Automation%20and%20Productivity/PDF%20Q%26A/README.md) |

## How I work

- Every change goes through a pull request, and CI runs over 900 tests across five projects before it merges.
- Secrets stay in a local `.env` (never committed). The Sales Reporter keeps passwords in Windows Credential Manager.
- AI does the language work; plain Python does the maths. Prices, fit scores and report figures are calculated in code, never generated.
- Each README is honest about limits: what works today, what doesn't yet, and what I'd build next.

## Running the projects

Most projects share one virtual environment at the repository root. In PowerShell, from the repository root:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Copy `.env.example` to `.env` and add the keys the project needs (each README lists them). The Sales Reporter, Football Scouting, Duplicate Player Finder and some web apps have their own `requirements.txt`; their READMEs explain the extra steps.

## Contact

Gerald Ouma

- Email: [geraldeouma@gmail.com](mailto:geraldeouma@gmail.com)
- Phone and WhatsApp: +254 111 577 163
- GitHub: [github.com/G-Ouma](https://github.com/G-Ouma)
