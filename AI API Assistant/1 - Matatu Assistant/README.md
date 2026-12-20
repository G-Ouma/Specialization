# Matatu SACCO Assistant

**Answers a SACCO member's everyday questions: "What's my balance?", "When is the next meeting?", "How much is the joining fee?"**

Matatu SACCO offices in Kenya field the same questions every day, often by phone. This command-line prototype answers them for a fictional SACCO in Thika. A member types a question in their own words and Gemini replies from facts given in the system prompt.

## What it shows

- Grounding answers in a fixed set of facts through the system prompt
- Error handling for every way the API can fail: missing key, bad key, rate limit, service down, no internet. Each gets a plain message, and the details go to `assistant_errors.log`.
- A live check script that asks the same question several ways to see if the answers stay consistent

## The sample facts

The prompt holds made-up demo data: member THK-014 owes KSh 3,500 (as at 3 November 2026), the next general meeting is Friday 13 November 2026 at 10:00 a.m., and fees are KSh 500 registration, KSh 2,000 joining and KSh 1,000 a month. None of this is a real SACCO's records.

## Run it

With the shared environment active (see the [main README](../../README.md)) and `GEMINI_API_KEY` in the root `.env`:

```powershell
python main.py            # ask questions; type exit or quit to stop
python test_assistant.py  # live check with differently worded questions (uses the API)
python test_gemini.py     # quick connection check
```

The model is set in `main.py` (`gemini-3.5-flash-lite`).

## Limits today

The facts are written into the prompt, so every member sees the same balance, and there's no sign-in.

## Improvements I'd make next

- Read balances and meeting dates from a database or spreadsheet, and ask for a member number and PIN before showing a balance.
- Hand off to a SACCO officer when the question is outside what the assistant knows.
- Run it over WhatsApp or SMS, which is how members would really ask.
