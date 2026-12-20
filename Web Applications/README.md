# Web Applications

Three Flask apps, each pairing a small HTML and JavaScript front end with a JSON API.

| Project | What it does | Notes |
|---|---|---|
| [Complaint Reply Assistant](Complaint%20Assistant/README.md) | Drafts a professional reply to a customer complaint with Gemini | [Deployed on Render](https://complain-reply-assistant.onrender.com/) with Gunicorn |
| [Poultry Egg Production API](REST%20API/README.md) | Records daily egg counts per shed and shows running totals | Input validation, proper status codes |
| [Credit Tracker](Credit%20Tracker/README.md) | Looks up a customer's credit balance for a hardware shop | Handles not-found and ambiguous searches |

For larger web work, see [Football Scouting Intelligence](../Football%20Scouting%20Intelligence/README.md) (FastAPI and PostgreSQL) and the [AI Proposal Assistant](../AI%20API%20Assistant/AI%20Proposal%20Assistant/README.md) (FastAPI).

## Running them

Each README has its own steps. In short, from the project folder with the shared environment active:

```powershell
python -m pip install -r requirements.txt   # Complaint Assistant and REST API
python main.py                              # or app.py for the Credit Tracker
```

Then open `http://127.0.0.1:5000`.

## Where this could go next

- Give the egg tracker and the credit tracker a real database (SQLite to start) so records survive a restart.
- Add pytest tests with Flask's test client for each endpoint's success and error cases.
- Add sign-in before any of them holds real customer or farm data.
