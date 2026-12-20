# AI Proposal Assistant

**Paste a client's brief, get a short, priced freelance proposal.**

Writing proposals is slow, and pricing them by gut feel is risky. This app reads a project brief, works out what the client actually needs, and drafts a proposal of under 200 words. Gemini handles the reading and the writing. The price and delivery time are calculated in Python from my own rates, so the model never makes up a number.

## How it works

1. **Analyse the brief.** Gemini returns structured JSON: requirements, deliverables, deadlines, unclear points, risks and an effort estimate in days.
2. **Price it in code.** `pricing.py` turns the estimate into a price and a delivery time using `backend/pricing_profile.json`: KES 3,000 a day, a KES 7,500 minimum, a 1.5× delivery buffer and 50% upfront.
3. **Write the proposal.** Gemini writes six short sections (opening, understanding, approach, deliverables, price and timeline, next step) using the calculated figures. If it runs over 200 words, it gets one retry to shorten it.

If the brief is too vague to estimate, the proposal asks to scope it first instead of quoting a firm price.

## What it shows

- A two-step LLM pipeline with structured output between the steps
- Keeping commercial figures deterministic and testable, separate from AI-written text
- A FastAPI backend with Pydantic validation and clear error codes (400 for bad input, 502 when Gemini fails)
- 25 automated tests that replace Gemini with a fake client, so they run offline and in CI on every pull request

## Run it

From the repository root in PowerShell, with the shared environment set up (see the [main README](../../README.md)) and this in the root `.env`:

```env
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=gemini-3.5-flash-lite
```

**Terminal 1, the API:**

```powershell
.\venv\Scripts\Activate.ps1
cd "AI API Assistant\AI Proposal Assistant"
uvicorn backend.main:app --reload
```

**Terminal 2, the page:**

```powershell
cd "AI API Assistant\AI Proposal Assistant\frontend"
python -m http.server 5500
```

Open http://localhost:5500. The API docs are at http://127.0.0.1:8000/docs.

Change `backend/pricing_profile.json` to your own rates before using it for real.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | Health check |
| POST | `/process` | `{"mode": "generate", "text": "<the brief>"}` returns the analysis and the proposal |

## Tests

```powershell
pip install pytest httpx
pytest
```

The suite covers the pricing maths, parsing Gemini's JSON (including bad or empty replies), the word-limit retry, the no-price-when-unscoped rule and every API status code. The `backend/test_*.py` files are separate manual checks that call the real Gemini API.

## Project layout

```text
AI Proposal Assistant/
├── backend/
│   ├── main.py                # FastAPI app and the /process endpoint
│   ├── brief_analyzer.py      # Step 1: brief -> structured analysis
│   ├── pricing.py             # Step 2: effort -> price and delivery days
│   ├── pricing_profile.json   # Rates, minimum fee, buffer, payment terms
│   ├── proposal_generator.py  # Step 3: analysis + pricing -> proposal
│   └── prompts.py
├── frontend/                  # index.html, script.js, style.css
└── tests/                     # Offline pytest suite
```

## Limits today

- The **Review** button on the page is a placeholder: reviewing an existing proposal isn't built yet.
- The effort estimate is Gemini's judgement of the brief, so it's a starting point to check, not a quote.
- Delivery time uses a fixed buffer and doesn't know about my calendar.
- One pricing profile, and the allowed front-end address is fixed to `localhost:5500`.

## Improvements I'd make next

- Build the review mode: paste a draft proposal and get suggestions against the brief.
- Let the user adjust the effort estimate before pricing, and show how the price was worked out.
- Save proposals to SQLite so past briefs, quotes and outcomes can be compared.
- Serve the page from FastAPI and deploy it, so it runs from one link like the scouting tool.
