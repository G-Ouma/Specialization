# Complaint Reply Assistant

**Paste an angry customer's message, get a calm, professional reply to send back.**

**[Try it live](https://complain-reply-assistant.onrender.com/)** (free hosting, so the first visit can take a minute to wake up)

Small businesses often reply to complaints in a rush, and the wrong tone loses customers. This Flask app drafts a reply that acknowledges the problem, apologises without blaming anyone and offers a realistic next step. The prompt forbids promising refunds, discounts, compensation or timelines the business hasn't agreed to.

## What it shows

- A Flask backend with a small HTML, CSS and JavaScript front end and a **Copy Reply** button
- Input validation (required, at most 5,000 characters) and the right status code for each failure: 400 for bad input, 503 when the AI isn't configured, 502 when generation fails
- Server-side logging, and a production deploy on Render with Gunicorn

## Run it locally

From this folder, with the shared environment active (see the [main README](../../README.md)) and `GEMINI_API_KEY` and `GEMINI_MODEL` in the root `.env`:

```powershell
python -m pip install -r requirements.txt
python main.py
```

Open http://127.0.0.1:5000. On Render, set the same two variables in the service's environment.

## API

| Method | Path | Body | Returns |
|---|---|---|---|
| GET | `/` | | The page |
| POST | `/generate` | `{"complaint": "My order has not arrived and nobody has updated me."}` | `{"reply": "..."}` |

## Limits today

The reply is a draft to read before sending. The app doesn't know the business's orders or refund policy, so it can't check that a suggested next step is possible, and it keeps no history.

## Improvements I'd make next

- Let the business set its name, tone and policies (for example "we refund within 7 days") so replies can be specific.
- Offer two or three versions (short, formal, friendly) to pick from.
- Add pytest tests with Flask's test client and a fake Gemini client for each status code.
